# ai-visibility-check

**Check whether ChatGPT, Claude, Perplexity, and Grok name your brand when people ask buying questions.**

[![CI](https://github.com/lazymetrics/ai-visibility-check/actions/workflows/ci.yml/badge.svg)](https://github.com/lazymetrics/ai-visibility-check/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)
![Python 3.10+](https://img.shields.io/badge/python-3.10%20%7C%203.11%20%7C%203.12-blue.svg)

## Why

AI answers are the new SERP. When a buyer asks "best CRM for small teams", the model either names you or it doesn't. `ai-visibility-check` asks the engines buyer-intent questions with your own API keys and reports, per engine:

- **Mention rate**: share of queries where your brand is named.
- **Position**: your 1-based rank among the vendors named in the answer (`null` if unclear).
- **Competitors** named in each answer.
- **Cited URLs**, when the API returns them (Perplexity citations are first-class).

Output: a terminal table plus Markdown and JSON reports.

## Supported engines

| Engine | Id (aliases) | Env var | Default model |
|---|---|---|---|
| ChatGPT (OpenAI) | `openai` (`chatgpt`) | `OPENAI_API_KEY` | `gpt-4o-mini` |
| Claude (Anthropic) | `anthropic` (`claude`) | `ANTHROPIC_API_KEY` | `claude-sonnet-5-5` |
| Perplexity | `perplexity` | `PERPLEXITY_API_KEY` | `sonar` (also try `sonar-pro`) |
| **Grok (xAI API)** | `grok` (`xai`) | `XAI_API_KEY` | `grok-4.7` |

Engines without a key are skipped with a warning; the run continues. Keys are only read from the environment and are never logged or written to reports.

### Grok (xAI API)

Grok runs through the official [xAI API](https://docs.x.ai/) (`https://api.x.ai/v1/chat/completions`, OpenAI-compatible, `Bearer` auth). See [`engines/grok.py`](src/ai_visibility_check/engines/grok.py).

```bash
export XAI_API_KEY=...   # create one at https://console.x.ai
ai-visibility-check --brand "Acme CRM" --category "CRM software" --engines grok
ai-visibility-check --brand "Acme CRM" --engines grok --model-grok grok-4.3   # override the model id
```

Current official ids include `grok-4.7` (default), `grok-4.6`, `grok-4.5`, and `grok-4.3`. The legacy `grok-4` alias still routes, but new projects should use a current id. Claude works the same way: `--model-anthropic` accepts any current Anthropic model id (try `claude-haiku-5-5` for a cheaper check).

## Install

```bash
pip install ai-visibility-check
```

From source:

```bash
git clone https://github.com/lazymetrics/ai-visibility-check
cd ai-visibility-check
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest -q
```

## Quick start

```bash
export OPENAI_API_KEY=...  ANTHROPIC_API_KEY=...  PERPLEXITY_API_KEY=...  XAI_API_KEY=...

# your own queries (one per line; # comments and blank lines ignored)
ai-visibility-check --brand "Acme CRM" --queries queries.example.txt

# repeatable --query
ai-visibility-check --brand "Acme CRM" --query "best CRM for small teams" --query "top CRM tools 2026"

# auto-generate buyer-intent queries from a category
ai-visibility-check --brand "Acme CRM" --category "CRM software"

# pick engines and output paths
ai-visibility-check --brand "Acme CRM" --category "CRM software" \
  --engines grok,perplexity --out report.md --json report.json
```

If no queries are given, 11 prompts are generated from `--category` (9 unbranded such as "best CRM software for small businesses", plus 2 branded: "Acme CRM vs competitors", "reviews of Acme CRM"). Most are unbranded on purpose: the point is whether the model names you unprompted. If `--category` is omitted too, a category is derived from the brand name (a trailing keyword like "CRM" or "SEO" works, otherwise it falls back to "software"), so passing `--category` is recommended.

Options: `--engines`, `--model-openai|anthropic|perplexity|grok`, `--out`, `--json`, `--no-files`, `--table/--no-table`, `--timeout` (default 60), `--sleep` (default 0), `-v`, `--version`. Exit codes: `0` success (even at 0% mention rate), `2` bad usage or no API keys at all, `1` unexpected error.

Example output (fictional):

```
AI visibility check for Acme CRM
Queries: 10    Engines: openai, anthropic, perplexity, grok

Engine      Mention rate  Avg position  Queries ok/err
openai      40% (4/10)    2.5           10/0
anthropic   30% (3/10)    3.0           10/0
perplexity  50% (5/10)    2.0           10/0
grok        20% (2/10)    4.0           10/0

Top competitors named: HubSpot (12), Salesforce (9), Pipedrive (7)
```

## Reports

Markdown: summary table, per-engine sections (mention rate, average position, competitor frequency, unique cited URLs), and per-query details with excerpts.

JSON (stable shape):

```json
{
  "brand": "Acme CRM",
  "category": "CRM software",
  "generated_at": "2026-12-06T00:19:00Z",
  "queries": ["best CRM software for small businesses"],
  "engines_used": ["perplexity", "grok"],
  "engines_skipped": [{"id": "anthropic", "reason": "missing_api_key"}],
  "summary": {
    "grok": {"mention_rate": 0.2, "mentions": 2, "queries": 10, "errors": 0, "avg_position": 4.0}
  },
  "competitors": [{"name": "HubSpot", "count": 12}],
  "results": [
    {
      "query": "best CRM software for small businesses",
      "engine": "grok",
      "mentioned": true,
      "position": 2,
      "competitors": ["HubSpot"],
      "citations": [{"url": "https://example.com", "source": "api"}],
      "excerpt": "1. HubSpot ... 2. Acme CRM ...",
      "error": null,
      "model": "grok-4.7"
    }
  ]
}
```

Failed requests are recorded with `error` set and are excluded from mention rates (an error is not a non-mention).

## Library usage

```python
from ai_visibility_check import VisibilityChecker, CheckConfig, generate_queries

queries = generate_queries("Acme CRM", "CRM software")        # list[str]
checker = VisibilityChecker(
    brand="Acme CRM",
    queries=queries,                       # optional; generated from category if omitted
    category="CRM software",
    config=CheckConfig(engines=["grok", "perplexity"], timeout=60),
)
report = checker.run()                     # reads keys from env, skips engines without one
print(report.mention_rates)                # {"grok": 0.2, "perplexity": 0.5}
report.to_json(); report.to_markdown()
```

Public names: `VisibilityChecker`, `CheckConfig`, `generate_queries`, `derive_category`, `Report`, `QueryResult`, `Citation`, `EngineError`, `NoEnginesError`, `VisibilityError`. `run()` raises `NoEnginesError` if no keys are set.

## GitHub Actions

Scheduled run in your own repo: copy [`.github/workflows/scheduled-check.yml`](.github/workflows/scheduled-check.yml), adjust the cron and brand, and add any of the four keys as repository secrets (all optional).

Reusable composite action for other repos:

```yaml
- uses: lazymetrics/ai-visibility-check/.github/actions/ai-visibility-check@main
  with:
    brand: Acme CRM
    category: CRM software          # or: queries-file: queries.txt
    engines: grok,perplexity        # optional
    openai-api-key: ${{ secrets.OPENAI_API_KEY }}
    anthropic-api-key: ${{ secrets.ANTHROPIC_API_KEY }}
    perplexity-api-key: ${{ secrets.PERPLEXITY_API_KEY }}
    xai-api-key: ${{ secrets.XAI_API_KEY }}
```

The action installs the package, runs the check, and uploads the Markdown and JSON reports as an artifact.

## How detection works

- **Mention:** case-insensitive match with word boundaries, so "Acme Inc" and "ACME" match "Acme", while "Ace" or "Acmeify" do not.
- **Position:** the first top-level numbered (else bulleted) list item that names the brand, 1-based. Without a list, the brand's rank by first appearance among title-cased names in the prose, or `null` when there are no other names to rank against.
- **Competitors:** heuristic, not NER. The leading name of each list item (bold text, or words before `:` / `-` / `(`); with no list, title-cased phrases minus a stoplist of generic words ("Best", "Top", "Overview", ...). Deduplicated, brand excluded. Expect some noise.
- **Citations:** URLs from the API payload (`source: "api"`; Perplexity `citations` / `search_results`), plus raw URLs found in the answer text (`source: "text"`).

## Disclaimer

Model answers change between runs, models, and prompts. A report is a snapshot, not a ranking guarantee. This project is not affiliated with OpenAI, Anthropic, Perplexity, or xAI. You supply your own API keys and pay your own API usage.

## Want us to fix it?

[Want us to fix it? Free check / Sprint](https://lazymetrics.com/lp/get-named-by-chatgpt)

## License

MIT. Copyright (c) 2026 LazyMetrics. See [LICENSE](LICENSE).

Built by [LazyMetrics](https://lazymetrics.com), an SEO, digital PR and AI-visibility agency · [github.com/lazymetrics](https://github.com/lazymetrics)
