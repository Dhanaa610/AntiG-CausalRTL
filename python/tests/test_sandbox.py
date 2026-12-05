"""Unit tests for causalrtl.sandbox (timeout, memory limit, cwd isolation, no shell)."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

from causalrtl.result import ErrorCode
from causalrtl.sandbox import SandboxConfig, run_sandboxed


class TestSandbox(unittest.TestCase):
    def test_basic_stdout_capture(self) -> None:
        res = run_sandboxed(
            [sys.executable, "-c", "print('hello causalrtl')"],
            SandboxConfig(timeout_seconds=5.0, memory_limit_mb=512),
        )
        self.assertTrue(res.is_ok(), msg=str(res))
        out = res.unwrap()
        self.assertEqual(out.returncode, 0)
        self.assertIn("hello causalrtl", out.stdout)

    def test_rejects_shell_string(self) -> None:
        res = run_sandboxed("echo unsafe")  # type: ignore[arg-type]
        self.assertTrue(res.is_err())
        assert res.is_err()
        self.assertEqual(res.error.code, ErrorCode.INVALID_INPUT)

    def test_timeout_enforcement(self) -> None:
        res = run_sandboxed(
            [sys.executable, "-c", "import time; time.sleep(10)"],
            SandboxConfig(timeout_seconds=0.3, memory_limit_mb=512),
        )
        self.assertTrue(res.is_err())
        assert res.is_err()
        self.assertEqual(res.error.code, ErrorCode.TIMEOUT)

    def test_memory_limit_enforcement(self) -> None:
        # Allocate 256 MB in a subprocess capped at 32 MB
        alloc_script = "a = bytearray(256 * 1024 * 1024); print(len(a))"
        res = run_sandboxed(
            [sys.executable, "-c", alloc_script],
            SandboxConfig(timeout_seconds=10.0, memory_limit_mb=32),
        )
        self.assertTrue(res.is_err(), msg=f"Expected memory limit error, got {res}")
        assert res.is_err()
        self.assertIn(res.error.code, (ErrorCode.MEMORY_LIMIT, ErrorCode.SUBPROCESS_FAILED))

    def test_cwd_isolation_and_temp_cleanup(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            target = Path(td).resolve()
            res = run_sandboxed(
                [sys.executable, "-c", "import os; print(os.getcwd())"],
                SandboxConfig(timeout_seconds=5.0, memory_limit_mb=512, cwd=target),
            )
            self.assertTrue(res.is_ok(), msg=str(res))
            out = res.unwrap()
            self.assertEqual(Path(out.stdout.strip()).resolve(), target)

        # When cwd is omitted, sandbox creates a temp dir and cleans it up afterwards
        auto_res = run_sandboxed(
            [sys.executable, "-c", "import os; print(os.getcwd())"],
            SandboxConfig(timeout_seconds=5.0, memory_limit_mb=512),
        )
        self.assertTrue(auto_res.is_ok(), msg=str(auto_res))
        auto_out = auto_res.unwrap()
        self.assertFalse(auto_out.cwd.exists(), msg=f"Temp dir was not cleaned up: {auto_out.cwd}")


if __name__ == "__main__":
    unittest.main()
