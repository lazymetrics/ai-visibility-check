"""Engine registry."""

from __future__ import annotations

from .anthropic import AnthropicEngine
from .base import Engine
from .grok import GrokEngine
from .openai import OpenAIEngine
from .perplexity import PerplexityEngine

ENGINES: dict[str, type[Engine]] = {
    "openai": OpenAIEngine,
    "anthropic": AnthropicEngine,
    "perplexity": PerplexityEngine,
    "grok": GrokEngine,
}

ALIASES: dict[str, str] = {"chatgpt": "openai", "claude": "anthropic", "xai": "grok"}


def normalize_engine_id(name: str) -> str:
    """Map a user-supplied engine name or alias to a canonical id (ValueError if unknown)."""
    key = name.strip().lower()
    key = ALIASES.get(key, key)
    if key not in ENGINES:
        valid = ", ".join([*ENGINES, *ALIASES])
        raise ValueError(f"unknown engine {name!r} (valid: {valid})")
    return key


__all__ = [
    "ALIASES",
    "ENGINES",
    "AnthropicEngine",
    "Engine",
    "GrokEngine",
    "OpenAIEngine",
    "PerplexityEngine",
    "normalize_engine_id",
]
