"""Typed errors raised by the package."""

from __future__ import annotations


class VisibilityError(Exception):
    """Base class for all package errors."""


class EngineError(VisibilityError):
    """An engine request failed (HTTP error, timeout, malformed payload).

    The runner catches this and records the query as an error, not a non-mention.
    Messages never contain API keys.
    """

    def __init__(self, engine: str, message: str, status_code: int | None = None) -> None:
        super().__init__(f"{engine}: {message}")
        self.engine = engine
        self.message = message
        self.status_code = status_code


class NoEnginesError(VisibilityError):
    """No engine could be used because no API keys are configured."""
