"""Sandboxed subprocess execution with timeout, memory limit, and cwd isolation."""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from causalrtl.logging import get_logger
from causalrtl.result import CausalError, Err, ErrorCode, Ok, Result

_LOG = get_logger("sandbox")


@dataclass(frozen=True)
class SandboxConfig:
    """Execution limits and isolation settings for a subprocess."""

    timeout_seconds: float = 30.0
    memory_limit_mb: int | None = 1024
    cwd: Path | None = None
    env: Mapping[str, str] | None = None
    isolate_env: bool = True


@dataclass(frozen=True)
class SandboxResult:
    """Captured output and metadata from a completed sandboxed subprocess."""

    command: tuple[str, ...]
    returncode: int
    stdout: str
    stderr: str
    duration_seconds: float
    cwd: Path


def _build_env(config: SandboxConfig) -> dict[str, str]:
    if config.isolate_env:
        base: dict[str, str] = {}
        for key in ("PATH", "PATHEXT", "SYSTEMROOT", "TEMP", "TMP", "HOME", "USER"):
            if key in os.environ:
                base[key] = os.environ[key]
    else:
        base = dict(os.environ)

    if config.env:
        base.update(config.env)
    return base


def _posix_rlimit_preexec(memory_limit_mb: int) -> Callable[[], None]:
    import resource

    limit_bytes = memory_limit_mb * 1024 * 1024

    def _apply() -> None:
        resource.setrlimit(resource.RLIMIT_AS, (limit_bytes, limit_bytes))

    return _apply


class _WindowsJobObject:
    """Minimal ctypes wrapper around a Windows Job Object for memory & process-tree limits."""

    def __init__(self, memory_limit_mb: int | None) -> None:
        if sys.platform != "win32":
            raise OSError("_WindowsJobObject is only supported on Windows")

        import ctypes
        from ctypes import wintypes

        self._kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        self._handle: int | None = self._kernel32.CreateJobObjectW(None, None)
        if not self._handle:
            raise OSError(f"CreateJobObjectW failed: {ctypes.get_last_error()}")

        class IO_COUNTERS(ctypes.Structure):
            _fields_ = [
                ("ReadOperationCount", ctypes.c_uint64),
                ("WriteOperationCount", ctypes.c_uint64),
                ("OtherOperationCount", ctypes.c_uint64),
                ("ReadTransferCount", ctypes.c_uint64),
                ("WriteTransferCount", ctypes.c_uint64),
                ("OtherTransferCount", ctypes.c_uint64),
            ]

        class JOBOBJECT_BASIC_LIMIT_INFORMATION(ctypes.Structure):
            _fields_ = [
                ("PerProcessUserTimeLimit", ctypes.c_int64),
                ("PerJobUserTimeLimit", ctypes.c_int64),
                ("LimitFlags", wintypes.DWORD),
                ("MinimumWorkingSetSize", ctypes.c_size_t),
                ("MaximumWorkingSetSize", ctypes.c_size_t),
                ("ActiveProcessLimit", wintypes.DWORD),
                ("Affinity", ctypes.c_size_t),
                ("PriorityClass", wintypes.DWORD),
                ("SchedulingClass", wintypes.DWORD),
            ]

        class JOBOBJECT_EXTENDED_LIMIT_INFORMATION(ctypes.Structure):
            _fields_ = [
                ("BasicLimitInformation", JOBOBJECT_BASIC_LIMIT_INFORMATION),
                ("IoInfo", IO_COUNTERS),
                ("ProcessMemoryLimit", ctypes.c_size_t),
                ("JobMemoryLimit", ctypes.c_size_t),
                ("PeakProcessMemoryUsed", ctypes.c_size_t),
                ("PeakJobMemoryUsed", ctypes.c_size_t),
            ]

        job_object_extended_limit_info = 9
        limit_kill_on_job_close = 0x00002000
        limit_process_memory = 0x00000100

        info = JOBOBJECT_EXTENDED_LIMIT_INFORMATION()
        flags = limit_kill_on_job_close
        if memory_limit_mb is not None:
            flags |= limit_process_memory
            info.ProcessMemoryLimit = memory_limit_mb * 1024 * 1024
        info.BasicLimitInformation.LimitFlags = flags

        ok = self._kernel32.SetInformationJobObject(
            self._handle,
            job_object_extended_limit_info,
            ctypes.byref(info),
            ctypes.sizeof(info),
        )
        if not ok:
            err = ctypes.get_last_error()
            self.close()
            raise OSError(f"SetInformationJobObject failed: {err}")

    def assign(self, process_handle: int) -> None:
        import ctypes

        if not self._handle:
            return
        ok = self._kernel32.AssignProcessToJobObject(self._handle, process_handle)
        if not ok:
            raise OSError(f"AssignProcessToJobObject failed: {ctypes.get_last_error()}")

    def terminate(self, exit_code: int = 1) -> None:
        if self._handle:
            self._kernel32.TerminateJobObject(self._handle, exit_code)

    def close(self) -> None:
        if self._handle:
            self._kernel32.CloseHandle(self._handle)
            self._handle = None


def run_sandboxed(
    command: Sequence[str],
    config: SandboxConfig | None = None,
) -> Result[SandboxResult]:
    """Run an external command in a sandboxed subprocess (never shell=True)."""
    if isinstance(command, str) or not command:
        return Err(
            CausalError(
                code=ErrorCode.INVALID_INPUT,
                message="command must be a non-empty sequence of strings, never a shell string",
            )
        )

    cfg = config or SandboxConfig()
    if cfg.timeout_seconds <= 0:
        return Err(
            CausalError(
                code=ErrorCode.INVALID_INPUT,
                message=f"timeout_seconds must be positive, got {cfg.timeout_seconds}",
            )
        )
    if cfg.memory_limit_mb is not None and cfg.memory_limit_mb <= 0:
        return Err(
            CausalError(
                code=ErrorCode.INVALID_INPUT,
                message=f"memory_limit_mb must be positive, got {cfg.memory_limit_mb}",
            )
        )

    temp_dir: tempfile.TemporaryDirectory[str] | None = None
    if cfg.cwd is None:
        temp_dir = tempfile.TemporaryDirectory(prefix="causalrtl_sandbox_")
        work_dir = Path(temp_dir.name)
    else:
        work_dir = cfg.cwd
        if not work_dir.exists() or not work_dir.is_dir():
            return Err(
                CausalError(
                    code=ErrorCode.INVALID_INPUT,
                    message=f"working directory does not exist: {work_dir}",
                )
            )

    cmd_tuple = tuple(str(arg) for arg in command)
    env = _build_env(cfg)
    start = time.monotonic()

    win_job: _WindowsJobObject | None = None
    try:
        preexec_fn: Callable[[], Any] | None = None
        if os.name == "posix" and cfg.memory_limit_mb is not None:
            preexec_fn = _posix_rlimit_preexec(cfg.memory_limit_mb)

        if sys.platform == "win32":
            win_job = _WindowsJobObject(cfg.memory_limit_mb)

        proc = subprocess.Popen(
            list(cmd_tuple),
            cwd=str(work_dir),
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            shell=False,
            preexec_fn=preexec_fn,
        )
        if win_job is not None:
            try:
                win_job.assign(int(proc._handle))  # type: ignore[attr-defined]
            except OSError as exc:
                _LOG.warning("Could not assign process to Windows Job Object: %s", exc)

        try:
            stdout, stderr = proc.communicate(timeout=cfg.timeout_seconds)
        except subprocess.TimeoutExpired:
            if win_job is not None:
                win_job.terminate(137)
            proc.kill()
            stdout, stderr = proc.communicate()
            duration = time.monotonic() - start
            return Err(
                CausalError(
                    code=ErrorCode.TIMEOUT,
                    message=f"Subprocess timed out after {cfg.timeout_seconds:.2f}s",
                    context={
                        "command": cmd_tuple,
                        "duration_seconds": duration,
                        "stdout": stdout,
                        "stderr": stderr,
                    },
                )
            )

        duration = time.monotonic() - start
        returncode = proc.returncode if proc.returncode is not None else -1

        # Detect memory limit failures across platforms
        memory_hit = False
        if cfg.memory_limit_mb is not None:
            lower_err = stderr.lower()
            if (
                "memoryerror" in lower_err
                or "cannot allocate memory" in lower_err
                or "out of memory" in lower_err
                or (
                    os.name == "posix"
                    and returncode in (-9, 137, -11, 139)
                    and "memory" in lower_err
                )
                or (os.name == "nt" and returncode == 0xC0000017)
            ):
                memory_hit = True

        if memory_hit:
            return Err(
                CausalError(
                    code=ErrorCode.MEMORY_LIMIT,
                    message=f"Subprocess exceeded memory limit of {cfg.memory_limit_mb} MB",
                    context={
                        "command": cmd_tuple,
                        "returncode": returncode,
                        "duration_seconds": duration,
                        "stdout": stdout,
                        "stderr": stderr,
                    },
                )
            )

        return Ok(
            SandboxResult(
                command=cmd_tuple,
                returncode=returncode,
                stdout=stdout,
                stderr=stderr,
                duration_seconds=duration,
                cwd=work_dir,
            )
        )
    except FileNotFoundError as exc:
        return Err(
            CausalError(
                code=ErrorCode.TOOL_MISSING,
                message=f"Executable not found: {cmd_tuple[0]}",
                context={"command": cmd_tuple, "error": str(exc)},
            )
        )
    except OSError as exc:
        return Err(
            CausalError(
                code=ErrorCode.SUBPROCESS_FAILED,
                message=f"Failed to execute subprocess: {exc}",
                context={"command": cmd_tuple},
            )
        )
    finally:
        if win_job is not None:
            win_job.close()
        if temp_dir is not None:
            temp_dir.cleanup()
