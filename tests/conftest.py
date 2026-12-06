"""Shared fixtures: canned provider responses and a mocked HTTP transport."""

from __future__ import annotations

import json
from collections.abc import Callable

import httpx
import pytest

from ai_visibility_check.engines import base

LIST_TEXT = (
    "Here are good options:\n\n"
    "1. **HubSpot** - free tier, easy setup\n"
    "2. **Acme CRM** - great for small teams\n"
    "3. **Pipedrive** - pipeline focused\n"
)
NO_BRAND_TEXT = "1. **HubSpot** - popular\n2. **Salesforce** - enterprise\n"

OPENAI_RESPONSE = {
    "model": "gpt-4o-mini",
    "choices": [{"message": {"role": "assistant", "content": LIST_TEXT}}],
}
ANTHROPIC_RESPONSE = {
    "model": "claude-sonnet-5-5",
    "content": [{"type": "text", "text": NO_BRAND_TEXT}],
}
PERPLEXITY_RESPONSE = {
    "model": "sonar",
    "choices": [{"message": {"content": LIST_TEXT}}],
    "citations": ["https://example.com/a", "https://example.com/b"],
    "search_results": [{"title": "C", "url": "https://example.com/c"}],
}
XAI_RESPONSE = {
    "model": "grok-4.7",
    "choices": [{"message": {"content": LIST_TEXT}}],
}

RESPONSES = {
    "api.openai.com": OPENAI_RESPONSE,
    "api.anthropic.com": ANTHROPIC_RESPONSE,
    "api.perplexity.ai": PERPLEXITY_RESPONSE,
    "api.x.ai": XAI_RESPONSE,
}

FAKE_ENV = {
    "OPENAI_API_KEY": "sk-test-fake",
    "ANTHROPIC_API_KEY": "test-key",
    "PERPLEXITY_API_KEY": "test-key",
    "XAI_API_KEY": "test-key",
}

KEY_VARS = list(FAKE_ENV)


class SeenRequests(list):
    """List of requests seen, plus per-host ``handlers`` overrides."""

    def __init__(self) -> None:
        super().__init__()
        self.handlers: dict[str, Callable[[httpx.Request], httpx.Response]] = {}


@pytest.fixture(autouse=True)
def clean_env(monkeypatch: pytest.MonkeyPatch) -> None:
    for var in KEY_VARS:
        monkeypatch.delenv(var, raising=False)


@pytest.fixture
def fake_env() -> dict[str, str]:
    return dict(FAKE_ENV)


@pytest.fixture
def mock_http(monkeypatch: pytest.MonkeyPatch):
    """Route all engine HTTP calls to canned responses. Returns the list of seen requests.

    Set ``mock_http.handlers[host] = callable(request) -> httpx.Response`` to override a host.
    """
    seen = SeenRequests()
    handlers = seen.handlers

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        host = request.url.host
        if host in handlers:
            return handlers[host](request)
        return httpx.Response(200, content=json.dumps(RESPONSES[host]))

    monkeypatch.setattr(
        base, "new_client", lambda timeout: httpx.Client(transport=httpx.MockTransport(handler))
    )
    return seen
