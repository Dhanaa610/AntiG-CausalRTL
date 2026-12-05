"""Unit tests for causalrtl.result."""

from __future__ import annotations

import unittest

from causalrtl.result import CausalError, Err, ErrorCode, Ok


class TestResult(unittest.TestCase):
    def test_ok_unwrap_and_map(self) -> None:
        res = Ok(21).map(lambda x: x * 2)
        self.assertTrue(res.is_ok())
        self.assertFalse(res.is_err())
        self.assertEqual(res.unwrap(), 42)
        self.assertEqual(res.unwrap_or(0), 42)

    def test_err_unwrap_raises_and_format(self) -> None:
        err = Err(
            CausalError(
                code=ErrorCode.UNSUPPORTED,
                message="UVM class",
                location="tb.sv:14",
            )
        )
        self.assertTrue(err.is_err())
        self.assertFalse(err.is_ok())
        self.assertEqual(err.unwrap_or(99), 99)
        self.assertEqual(str(err.error), "UNSUPPORTED: UVM class, tb.sv:14")
        with self.assertRaises(RuntimeError):
            err.unwrap()


if __name__ == "__main__":
    unittest.main()
