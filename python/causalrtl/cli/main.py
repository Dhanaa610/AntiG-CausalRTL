"""Command-line interface for CausalRTL."""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict

from causalrtl import __version__
from causalrtl.doctor import format_doctor_report, run_doctor


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="causalrtl",
        description="CausalRTL: Counterfactual debugging and verification-gated repair for RTL.",
    )
    parser.add_argument("--version", action="version", version=f"causalrtl {__version__}")
    sub = parser.add_subparsers(dest="command")

    doc_p = sub.add_parser(
        "doctor",
        help="Check external EDA tools, solvers, and Python dependencies.",
    )
    doc_p.add_argument("--json", action="store_true", dest="as_json", help="Emit JSON output.")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    if args.command == "doctor":
        report = run_doctor()
        if args.as_json:
            payload = {
                "python_version": report.python_version,
                "python_ok": report.python_ok,
                "all_ok": report.all_ok,
                "checks": [asdict(c) for c in report.checks],
            }
            print(json.dumps(payload, indent=2))
        else:
            print(format_doctor_report(report))
        return 0 if report.all_ok else 1

    parser.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
