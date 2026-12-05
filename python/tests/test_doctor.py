"""Unit tests for causalrtl.doctor and CLI."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import unittest
from pathlib import Path

from causalrtl.doctor import format_doctor_report, run_doctor


class TestDoctor(unittest.TestCase):
    def test_doctor_report_structure(self) -> None:
        report = run_doctor()
        self.assertTrue(len(report.checks) >= 8)
        text = format_doctor_report(report)
        self.assertIn("Python:", text)
        self.assertIn("iverilog", text)
        self.assertIn("verilator", text)
        self.assertIn("yosys", text)
        self.assertIn("pyslang", text)

    def test_cli_doctor_json(self) -> None:
        python_root = str(Path(__file__).resolve().parents[1])
        env = dict(os.environ)
        env["PYTHONPATH"] = python_root
        proc = subprocess.run(
            [sys.executable, "-m", "causalrtl.cli.main", "doctor", "--json"],
            capture_output=True,
            text=True,
            env=env,
        )
        # Exit code is 0 if all tools present, 1 if some missing; both must emit valid JSON
        self.assertIn(proc.returncode, (0, 1))
        data = json.loads(proc.stdout)
        self.assertIn("python_version", data)
        self.assertIn("checks", data)


if __name__ == "__main__":
    unittest.main()
