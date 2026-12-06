import json

import httpx
import pytest

from ai_visibility_check import CheckConfig, NoEnginesError, VisibilityChecker
from ai_visibility_check.cli import main

BRAND = "Acme CRM"


def test_runner_skips_missing_keys(mock_http):
    env = {"XAI_API_KEY": "test-key", "PERPLEXITY_API_KEY": "test-key"}
    report = VisibilityChecker(BRAND, ["q1", "q2"], "CRM", env=env).run()
    assert report.engines_used == ["perplexity", "grok"]
    assert {s["id"] for s in report.engines_skipped} == {"openai", "anthropic"}
    assert all(s["reason"] == "missing_api_key" for s in report.engines_skipped)
    assert report.mention_rates == {"perplexity": 1.0, "grok": 1.0}
    assert {r.host for r in map(lambda q: q.url, mock_http)} == {"api.perplexity.ai", "api.x.ai"}


def test_runner_no_keys_raises():
    with pytest.raises(NoEnginesError):
        VisibilityChecker(BRAND, ["q"], env={}).run()


def test_engine_error_does_not_abort(mock_http, fake_env):
    mock_http.handlers["api.openai.com"] = lambda r: httpx.Response(500, text="boom")
    report = VisibilityChecker(BRAND, ["q1", "q2"], env=fake_env).run()
    s = report.summary
    assert s["openai"]["errors"] == 2 and s["openai"]["mention_rate"] == 0.0
    assert s["grok"]["errors"] == 0 and s["grok"]["mentions"] == 2
    assert s["anthropic"]["mentions"] == 0 and s["anthropic"]["errors"] == 0
    errs = [r for r in report.results if r.error]
    assert len(errs) == 2 and not any(r.mentioned for r in errs)


def test_report_json_schema_and_markdown(mock_http, fake_env):
    report = VisibilityChecker(
        BRAND, ["q1"], "CRM", config=CheckConfig(engines=["chatgpt", "xai"]), env=fake_env
    ).run()
    data = json.loads(report.to_json())
    assert set(data) == {
        "brand", "category", "generated_at", "queries", "engines_used",
        "engines_skipped", "summary", "competitors", "results",
    }
    assert data["engines_used"] == ["openai", "grok"]
    assert set(data["summary"]["grok"]) == {
        "mention_rate", "mentions", "queries", "errors", "avg_position",
    }
    assert data["summary"]["grok"]["avg_position"] == 2.0
    assert set(data["results"][0]) == {
        "query", "engine", "mentioned", "position", "competitors",
        "citations", "excerpt", "error", "model",
    }
    assert data["competitors"][0]["name"] in {"HubSpot", "Pipedrive"}
    md = report.to_markdown()
    assert "# AI visibility report: Acme CRM" in md
    assert "| grok |" in md and "lazymetrics.com/lp/get-named-by-chatgpt" in md


def test_perplexity_citations_in_report(mock_http, fake_env):
    report = VisibilityChecker(
        BRAND, ["q"], config=CheckConfig(engines=["perplexity"]), env=fake_env
    ).run()
    assert len(report.citation_counts("perplexity")) == 3


# ---- CLI ------------------------------------------------------------------------------
def test_cli_help(capsys):
    with pytest.raises(SystemExit) as exc:
        main(["--help"])
    assert exc.value.code == 0
    out = capsys.readouterr().out
    assert "--brand" in out and "Grok (xAI API)" in out


def test_cli_missing_brand_exits_2():
    with pytest.raises(SystemExit) as exc:
        main(["--query", "x"])
    assert exc.value.code == 2


def test_cli_no_keys_exits_2(capsys, tmp_path):
    code = main(["--brand", "Acme", "--query", "q", "--no-files"])
    assert code == 2
    assert "XAI_API_KEY" in capsys.readouterr().err


def test_cli_bad_engine_exits_2(capsys):
    assert main(["--brand", "Acme", "--query", "q", "--engines", "bard"]) == 2


def test_cli_end_to_end(mock_http, monkeypatch, tmp_path, capsys):
    monkeypatch.setenv("XAI_API_KEY", "test-key")
    monkeypatch.setenv("PERPLEXITY_API_KEY", "test-key")
    qfile = tmp_path / "q.txt"
    qfile.write_text("# comment\n\nbest CRM\ntop CRM tools\n")
    md, js = tmp_path / "r.md", tmp_path / "r.json"
    code = main([
        "--brand", BRAND, "--queries", str(qfile), "--query", "extra",
        "--out", str(md), "--json", str(js),
    ])
    assert code == 0
    out = capsys.readouterr()
    assert "AI visibility check for Acme CRM" in out.out
    assert "Mention rate" in out.out and "grok" in out.out
    assert "skipping openai" in out.err
    data = json.loads(js.read_text())
    assert data["queries"] == ["best CRM", "top CRM tools", "extra"]
    assert len(data["results"]) == 6
    assert md.read_text().startswith("# AI visibility report")
    assert "test-key" not in js.read_text() + md.read_text() + out.out + out.err


def test_cli_no_files_and_category(mock_http, monkeypatch, tmp_path, capsys):
    monkeypatch.setenv("XAI_API_KEY", "test-key")
    monkeypatch.chdir(tmp_path)
    code = main(["--brand", BRAND, "--category", "CRM", "--engines", "xai", "--no-files", "-v"])
    assert code == 0
    assert list(tmp_path.iterdir()) == []
    assert "Q: best CRM for small businesses" in capsys.readouterr().out
