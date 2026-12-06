"""Plain data models shared across the package."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class Citation:
    """A cited URL. ``source`` is ``"api"`` (from the API payload) or ``"text"``."""

    url: str
    source: str = "api"

    def to_dict(self) -> dict[str, str]:
        return {"url": self.url, "source": self.source}


@dataclass
class EngineAnswer:
    """Raw, parsed answer from one engine call."""

    text: str
    model: str
    citations: list[Citation] = field(default_factory=list)


@dataclass
class QueryResult:
    """Analysis of one engine's answer to one query."""

    query: str
    engine: str
    mentioned: bool = False
    position: int | None = None
    competitors: list[str] = field(default_factory=list)
    citations: list[Citation] = field(default_factory=list)
    excerpt: str = ""
    error: str | None = None
    model: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "query": self.query,
            "engine": self.engine,
            "mentioned": self.mentioned,
            "position": self.position,
            "competitors": list(self.competitors),
            "citations": [c.to_dict() for c in self.citations],
            "excerpt": self.excerpt,
            "error": self.error,
            "model": self.model,
        }
