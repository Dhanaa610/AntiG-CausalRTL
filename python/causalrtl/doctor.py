"""Environment and toolchain verification for CausalRTL (`causalrtl doctor`)."""

from __future__ import annotations

import importlib.metadata
import shutil
import sys
from dataclasses import dataclass, field

from causalrtl.result import Err
from causalrtl.sandbox import SandboxConfig, run_sandboxed


@dataclass(frozen=True)
class ToolCheck:
    """Result of probing a single external tool or Python package."""

    name: str
    kind: str  # "cli" | "python"
    found: bool
    version: str | None
    capabilities: tuple[str, ...] = ()
    path: str | None = None
    remediation: str = ""


@dataclass(frozen=True)
class DoctorReport:
    """Aggregated toolchain health report."""

    python_version: str
    python_ok: bool
    checks: tuple[ToolCheck, ...] = field(default_factory=tuple)

    @property
    def all_ok(self) -> bool:
        return self.python_ok and all(c.found for c in self.checks)


_CLI_SPECS: tuple[tuple[str, tuple[str, ...], tuple[str, ...], str], ...] = (
    (
        "iverilog",
        ("-V",),
        ("four_state", "force_release", "vcd_output"),
        "Install Icarus Verilog (e.g., apt install iverilog or build pinned v12).",
    ),
    (
        "verilator",
        ("--version",),
        ("two_state", "fst_output", "fast_regression"),
        "Install Verilator (e.g., apt install verilator or build pinned v5).",
    ),
    (
        "yosys",
        ("-V",),
        ("synthesis", "miter_equivalence", "smt2_export"),
        "Install Yosys (e.g., oss-cad-suite or apt install yosys).",
    ),
    (
        "sby",
        ("--version",),
        ("bounded_model_check", "formal_verification"),
        "Install SymbiYosys (sby) alongside Yosys.",
    ),
    (
        "z3",
        ("--version",),
        ("smt_solver",),
        "Install Z3 solver (e.g., apt install z3 or pip install z3-solver).",
    ),
    (
        "rustc",
        ("--version",),
        ("rust_toolchain",),
        "Install Rust toolchain via rustup (https://rustup.rs).",
    ),
    (
        "cargo",
        ("--version",),
        ("rust_build",),
        "Install Cargo via rustup (https://rustup.rs).",
    ),
    (
        "node",
        ("--version",),
        ("web_ui",),
        "Install Node.js 20+ (https://nodejs.org).",
    ),
)

_PYTHON_SPECS: tuple[tuple[str, tuple[str, ...], str], ...] = (
    (
        "pyslang",
        ("sv_elaboration", "ast_diagnostics"),
        "Install pyslang: pip install pyslang (or uv pip install pyslang).",
    ),
    (
        "cocotb",
        ("python_testbench_driver",),
        "Install cocotb: pip install cocotb (or uv pip install cocotb).",
    ),
)


def _probe_cli(
    name: str,
    version_args: tuple[str, ...],
    capabilities: tuple[str, ...],
    remediation: str,
) -> ToolCheck:
    exe = shutil.which(name)
    if exe is None:
        return ToolCheck(
            name=name,
            kind="cli",
            found=False,
            version=None,
            capabilities=capabilities,
            path=None,
            remediation=remediation,
        )

    res = run_sandboxed(
        [exe, *version_args],
        SandboxConfig(timeout_seconds=10.0, memory_limit_mb=None, isolate_env=False),
    )
    if isinstance(res, Err):
        return ToolCheck(
            name=name,
            kind="cli",
            found=False,
            version=None,
            capabilities=capabilities,
            path=exe,
            remediation=f"{remediation} (probe failed: {res.error.message})",
        )

    out = res.value
    combined = (out.stdout or out.stderr).strip()
    first_line = combined.splitlines()[0].strip() if combined else "unknown"
    return ToolCheck(
        name=name,
        kind="cli",
        found=out.returncode == 0,
        version=first_line,
        capabilities=capabilities,
        path=exe,
        remediation="" if out.returncode == 0 else remediation,
    )


def _probe_python_pkg(
    name: str,
    capabilities: tuple[str, ...],
    remediation: str,
) -> ToolCheck:
    try:
        version = importlib.metadata.version(name)
        return ToolCheck(
            name=name,
            kind="python",
            found=True,
            version=version,
            capabilities=capabilities,
        )
    except importlib.metadata.PackageNotFoundError:
        return ToolCheck(
            name=name,
            kind="python",
            found=False,
            version=None,
            capabilities=capabilities,
            remediation=remediation,
        )


def run_doctor() -> DoctorReport:
    """Probe Python version, external EDA/build tools, and required Python packages."""
    py_ver = f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"
    py_ok = (sys.version_info.major, sys.version_info.minor) >= (3, 11)

    checks: list[ToolCheck] = []
    for name, args, caps, rem in _CLI_SPECS:
        checks.append(_probe_cli(name, args, caps, rem))
    for name, caps, rem in _PYTHON_SPECS:
        checks.append(_probe_python_pkg(name, caps, rem))

    return DoctorReport(
        python_version=py_ver,
        python_ok=py_ok,
        checks=tuple(checks),
    )


def format_doctor_report(report: DoctorReport) -> str:
    """Format a DoctorReport for terminal output."""
    lines: list[str] = []
    py_status = "OK" if report.python_ok else "FAIL (requires >=3.11)"
    lines.append(f"Python: {report.python_version} [{py_status}]")
    lines.append("-" * 72)
    for chk in report.checks:
        status = "OK" if chk.found else "MISSING"
        ver = chk.version or "not found"
        caps = ", ".join(chk.capabilities)
        lines.append(f"[{status:<7}] {chk.name:<12} {ver}")
        if caps:
            lines.append(f"          capabilities: {caps}")
        if not chk.found and chk.remediation:
            lines.append(f"          fix: {chk.remediation}")
    lines.append("-" * 72)
    status_msg = (
        "Overall: READY"
        if report.all_ok
        else "Overall: INCOMPLETE (see missing tools above)"
    )
    lines.append(status_msg)
    return "\n".join(lines)
