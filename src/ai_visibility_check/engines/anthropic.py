"""Claude via the Anthropic Messages API. Any current Anthropic model id works."""

from __future__ import annotations

from typing import Any

from ..models import EngineAnswer
from .base import SYSTEM_PROMPT, Engine


class AnthropicEngine(Engine):
    id = "anthropic"
    label = "Claude (Anthropic)"
    env_var = "ANTHROPIC_API_KEY"
    endpoint = "https://api.anthropic.com/v1/messages"
    default_model = "claude-sonnet-4-5"

    def headers(self) -> dict[str, str]:
        return {
            "x-api-key": self._api_key,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json",
        }

    def build_payload(self, query: str) -> dict[str, Any]:
        return {
            "model": self.model,
            "system": SYSTEM_PROMPT,
            "messages": [{"role": "user", "content": query}],
            "temperature": self.temperature,
            "max_tokens": self.max_tokens,
        }

    def parse_response(self, data: dict[str, Any]) -> EngineAnswer:
        blocks = data["content"]
        text = "\n".join(b.get("text", "") for b in blocks if b.get("type") == "text")
        return EngineAnswer(text=text, model=data.get("model") or self.model)
