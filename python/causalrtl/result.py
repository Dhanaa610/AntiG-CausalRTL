"""Explicit Result and structured Error types used across CausalRTL."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Generic, NoReturn, TypeVar, Union

T = TypeVar("T")
U = TypeVar("U")


class ErrorCode(str, Enum):
    """Canonical error codes for deterministic diagnostics."""

    UNSUPPORTED = "UNSUPPORTED"
    TIMEOUT = "TIMEOUT"
    MEMORY_LIMIT = "MEMORY_LIMIT"
    SUBPROCESS_FAILED = "SUBPROCESS_FAILED"
    TOOL_MISSING = "TOOL_MISSING"
    INVALID_INPUT = "INVALID_INPUT"
    INTERNAL_ERROR = "INTERNAL_ERROR"


@dataclass(frozen=True)
class CausalError:
    """Structured error carrying machine-readable code, message, and optional location."""

    code: ErrorCode
    message: str
    location: str | None = None
    context: dict[str, Any] = field(default_factory=dict)

    def format(self) -> str:
        """Render a human-readable diagnostic string."""
        if self.code == ErrorCode.UNSUPPORTED and self.location:
            return f"UNSUPPORTED: {self.message}, {self.location}"
        if self.location:
            return f"[{self.code.value}] {self.location}: {self.message}"
        return f"[{self.code.value}] {self.message}"

    def __str__(self) -> str:
        return self.format()


@dataclass(frozen=True)
class Ok(Generic[T]):
    """Success variant of Result."""

    value: T

    def is_ok(self) -> bool:
        return True

    def is_err(self) -> bool:
        return False

    def unwrap(self) -> T:
        return self.value

    def unwrap_or(self, default: T) -> T:
        return self.value

    def map(self, fn: Callable[[T], U]) -> Result[U]:
        return Ok(fn(self.value))


@dataclass(frozen=True)
class Err:
    """Failure variant of Result."""

    error: CausalError

    def is_ok(self) -> bool:
        return False

    def is_err(self) -> bool:
        return True

    def unwrap(self) -> NoReturn:
        raise RuntimeError(f"Called unwrap() on Err: {self.error}")

    def unwrap_or(self, default: T) -> T:
        return default

    def map(self, fn: Callable[[Any], U]) -> Err:
        return self


Result = Union[Ok[T], Err]  # noqa: UP007
