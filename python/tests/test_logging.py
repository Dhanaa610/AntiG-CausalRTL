"""Unit tests for causalrtl.logging."""

from __future__ import annotations

import io
import json
import logging
import unittest

from causalrtl.logging import StructuredFormatter, get_logger


class TestLogging(unittest.TestCase):
    def test_structured_formatter_emits_valid_json(self) -> None:
        stream = io.StringIO()
        handler = logging.StreamHandler(stream)
        handler.setFormatter(StructuredFormatter())
        logger = get_logger("test_structured")
        logger.handlers.clear()
        logger.addHandler(handler)
        logger.setLevel(logging.INFO)
        logger.propagate = False

        logger.info("hello", extra={"structured": {"seed": 42}})
        payload = json.loads(stream.getvalue().strip())
        self.assertEqual(payload["message"], "hello")
        self.assertEqual(payload["data"]["seed"], 42)


if __name__ == "__main__":
    unittest.main()
