"""Shared engine base classes and HTTP helper."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, ClassVar

import httpx

from ..errors import EngineError
from ..models import Citation, EngineAnswer

SYSTEM_PROMPT = (
    "You are a helpful research assistant. Answer the user's buying question with specific "
    "product or vendor names. If you mention tools, list them clearly. Be concise."
)


def new_client(timeout: float) -> httpx.Client:
    """Create the HTTP client. Tests monkeypatch this to inject a mock transport."""
    return httpx.Client(timeout=timeout)


class Engine(ABC):
    """One AI engine behind an official HTTP API."""

    id: ClassVar[str]
    label: ClassVar[str]
    env_var: ClassVar[str]
    endpoint: ClassVar[str]
    default_model: ClassVar[str]
    temperature: ClassVar[float] = 0.0
    max_tokens: ClassVar[int] = 800

    def __init__(self, api_key: str, model: str | None = None, timeout: float = 60.0) -> None:
        self._api_key = api_key  # never logged, never in repr or error messages
        self.model = model or self.default_model
        self.timeout = timeout

    def __repr__(self) -> str:
        return f"{type(self).__name__}(model={self.model!r})"

    @abstractmethod
    def headers(self) -> dict[str, str]: ...

    @abstractmethod
    def build_payload(self, query: str) -> dict[str, Any]: ...

    @abstractmethod
    def parse_response(self, data: dict[str, Any]) -> EngineAnswer: ...

    def ask(self, query: str) -> EngineAnswer:
        """Send ``query`` and return the parsed answer; raises :class:`EngineError`."""
        data = self._post(self.build_payload(query))
        try:
            return self.parse_response(data)
        except (KeyError, IndexError, TypeError, AttributeError) as exc:
            raise EngineError(self.id, "unexpected response shape") from exc

    def _post(self, payload: dict[str, Any]) -> dict[str, Any]:
        try:
            with new_client(self.timeout) as client:
                resp = client.post(self.endpoint, headers=self.headers(), json=payload)
        except httpx.TimeoutException as exc:
            raise EngineError(self.id, f"request timed out after {self.timeout:g}s") from exc
        except httpx.HTTPError as exc:
            raise EngineError(self.id, f"network error ({type(exc).__name__})") from exc
        if resp.status_code >= 400:
            snippet = " ".join(resp.text.split())[:200]
            raise EngineError(self.id, f"HTTP {resp.status_code}: {snippet}", resp.status_code)
        try:
            data = resp.json()
        except ValueError as exc:
            raise EngineError(self.id, "response was not valid JSON") from exc
        if not isinstance(data, dict):
            raise EngineError(self.id, "unexpected response shape")
        return data


class ChatCompletionsEngine(Engine):
    """OpenAI-compatible ``/chat/completions`` engine (OpenAI, Perplexity, Grok)."""

    def headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self._api_key}",
            "Content-Type": "application/json",
        }

    def build_payload(self, query: str) -> dict[str, Any]:
        return {
            "model": self.model,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": query},
            ],
            "temperature": self.temperature,
            "max_tokens": self.max_tokens,
        }

    def parse_response(self, data: dict[str, Any]) -> EngineAnswer:
        text = data["choices"][0]["message"].get("content") or ""
        return EngineAnswer(
            text=text,
            model=data.get("model") or self.model,
            citations=self.parse_citations(data),
        )

    def parse_citations(self, data: dict[str, Any]) -> list[Citation]:
        """API-provided citations (``citations`` list and/or ``search_results``), if any."""
        urls: list[str] = []
        for item in data.get("citations") or []:
            url = item if isinstance(item, str) else (item or {}).get("url")
            if url:
                urls.append(url)
        for item in data.get("search_results") or []:
            url = item.get("url") if isinstance(item, dict) else None
            if url:
                urls.append(url)
        unique = list(dict.fromkeys(urls))
        return [Citation(u, "api") for u in unique]
