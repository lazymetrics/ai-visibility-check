import json

import httpx
import pytest

from ai_visibility_check.engines import GrokEngine, PerplexityEngine, normalize_engine_id
from ai_visibility_check.errors import EngineError

from .conftest import PERPLEXITY_RESPONSE


def test_grok_url_headers_and_parse(mock_http):
    engine = GrokEngine(api_key="test-key")
    answer = engine.ask("best CRM")
    req = mock_http[0]
    assert str(req.url) == "https://api.x.ai/v1/chat/completions"
    assert req.headers["authorization"] == "Bearer test-key"
    body = json.loads(req.content)
    assert body["model"] == "grok-4.7"
    assert body["messages"][0]["role"] == "system"
    assert body["messages"][1] == {"role": "user", "content": "best CRM"}
    assert "HubSpot" in answer.text
    assert answer.citations == []


def test_perplexity_citations_parsed():
    engine = PerplexityEngine(api_key="test-key")
    answer = engine.parse_response(PERPLEXITY_RESPONSE)
    assert [c.url for c in answer.citations] == [
        "https://example.com/a",
        "https://example.com/b",
        "https://example.com/c",
    ]
    assert {c.source for c in answer.citations} == {"api"}


def test_anthropic_request_shape(mock_http):
    from ai_visibility_check.engines import AnthropicEngine

    AnthropicEngine(api_key="test-key").ask("q")
    req = mock_http[0]
    assert str(req.url) == "https://api.anthropic.com/v1/messages"
    assert req.headers["x-api-key"] == "test-key"
    assert req.headers["anthropic-version"] == "2023-06-01"
    body = json.loads(req.content)
    assert "system" in body and body["max_tokens"] > 0


def test_http_error_is_typed_and_hides_key(mock_http):
    mock_http.handlers["api.x.ai"] = lambda r: httpx.Response(401, text="unauthorized")
    with pytest.raises(EngineError) as exc:
        GrokEngine(api_key="secret-value").ask("q")
    assert exc.value.status_code == 401
    assert "secret-value" not in str(exc.value)
    assert "secret-value" not in repr(GrokEngine(api_key="secret-value"))


def test_timeout_is_typed(mock_http):
    def boom(request):
        raise httpx.ReadTimeout("slow", request=request)

    mock_http.handlers["api.x.ai"] = boom
    with pytest.raises(EngineError, match="timed out"):
        GrokEngine(api_key="k", timeout=5).ask("q")


def test_aliases():
    assert normalize_engine_id("ChatGPT") == "openai"
    assert normalize_engine_id("claude") == "anthropic"
    assert normalize_engine_id("xai") == "grok"
    with pytest.raises(ValueError):
        normalize_engine_id("bard")
