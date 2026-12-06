"""Report model with JSON and Markdown rendering."""

from __future__ import annotations

import json
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .models import QueryResult

CTA_URL = "https://lazymetrics.com/lp/get-named-by-chatgpt"
CTA_TEXT = "Want us to fix it? Free check / Sprint"


def _pct(mentions: int, total: int) -> str:
    return f"{round(100 * mentions / total)}% ({mentions}/{total})" if total else "n/a"


def _cell(text: str) -> str:
    return text.replace("|", "\\|").replace("\n", " ")


@dataclass
class Report:
    brand: str
    generated_at: str
    queries: list[str]
    engines_used: list[str]
    engines_skipped: list[dict[str, str]] = field(default_factory=list)
    results: list[QueryResult] = field(default_factory=list)
    category: str | None = None
    models: dict[str, str] = field(default_factory=dict)

    # ---- aggregates -------------------------------------------------------------------
    def _for_engine(self, engine: str) -> list[QueryResult]:
        return [r for r in self.results if r.engine == engine]

    @property
    def summary(self) -> dict[str, dict[str, Any]]:
        out: dict[str, dict[str, Any]] = {}
        for engine in self.engines_used:
            rows = self._for_engine(engine)
            ok = [r for r in rows if r.error is None]
            hits = [r for r in ok if r.mentioned]
            positions = [r.position for r in hits if r.position is not None]
            out[engine] = {
                "mention_rate": round(len(hits) / len(ok), 4) if ok else 0.0,
                "mentions": len(hits),
                "queries": len(rows),
                "errors": len(rows) - len(ok),
                "avg_position": round(sum(positions) / len(positions), 2) if positions else None,
            }
        return out

    @property
    def mention_rates(self) -> dict[str, float]:
        """Engine id -> share of successfully answered queries that name the brand (0..1)."""
        return {e: s["mention_rate"] for e, s in self.summary.items()}

    def competitor_counts(self, engine: str | None = None) -> list[tuple[str, int]]:
        counter: Counter[str] = Counter()
        names: dict[str, str] = {}
        for r in self.results:
            if engine and r.engine != engine:
                continue
            for name in r.competitors:
                names.setdefault(name.lower(), name)
                counter[name.lower()] += 1
        ranked = sorted(counter.items(), key=lambda kv: (-kv[1], kv[0]))
        return [(names[k], n) for k, n in ranked]

    def citation_counts(self, engine: str | None = None) -> list[tuple[str, int]]:
        counter: Counter[str] = Counter()
        for r in self.results:
            if engine and r.engine != engine:
                continue
            counter.update({c.url for c in r.citations})
        return sorted(counter.items(), key=lambda kv: (-kv[1], kv[0]))

    # ---- JSON -------------------------------------------------------------------------
    def to_dict(self) -> dict[str, Any]:
        return {
            "brand": self.brand,
            "category": self.category,
            "generated_at": self.generated_at,
            "queries": list(self.queries),
            "engines_used": list(self.engines_used),
            "engines_skipped": list(self.engines_skipped),
            "summary": self.summary,
            "competitors": [{"name": n, "count": c} for n, c in self.competitor_counts()],
            "results": [r.to_dict() for r in self.results],
        }

    def to_json(self, indent: int | None = 2) -> str:
        return json.dumps(self.to_dict(), indent=indent, ensure_ascii=False)

    # ---- Markdown ---------------------------------------------------------------------
    def to_markdown(self) -> str:
        lines = [
            f"# AI visibility report: {self.brand}",
            "",
            f"- **Brand:** {self.brand}",
        ]
        if self.category:
            lines.append(f"- **Category:** {self.category}")
        lines += [
            f"- **Generated (UTC):** {self.generated_at}",
            f"- **Queries:** {len(self.queries)}",
            f"- **Engines used:** {', '.join(self.engines_used) or 'none'}",
        ]
        if self.engines_skipped:
            skipped = ", ".join(
                f"{s['id']} ({'no API key' if s['reason'] == 'missing_api_key' else s['reason']})"
                for s in self.engines_skipped
            )
            lines.append(f"- **Engines skipped:** {skipped}")
        lines += [
            "",
            "## Summary",
            "",
            "| Engine | Mention rate | Avg position | Queries ok/err |",
            "|---|---|---|---|",
        ]
        for engine, s in self.summary.items():
            ok = s["queries"] - s["errors"]
            avg = "-" if s["avg_position"] is None else f"{s['avg_position']:.1f}"
            lines.append(f"| {engine} | {_pct(s['mentions'], ok)} | {avg} | {ok}/{s['errors']} |")
        top = self.competitor_counts()[:5]
        if top:
            lines += ["", "Top competitors named: " + ", ".join(f"{n} ({c})" for n, c in top)]

        for engine in self.engines_used:
            lines += ["", f"## {engine}", ""]
            s = self.summary[engine]
            ok = s["queries"] - s["errors"]
            avg = "n/a" if s["avg_position"] is None else f"{s['avg_position']:.1f}"
            lines.append(f"- Mention rate: {_pct(s['mentions'], ok)}")
            lines.append(f"- Average position (among mentions): {avg}")
            if self.models.get(engine):
                lines.append(f"- Model: `{self.models[engine]}`")
            comps = self.competitor_counts(engine)[:10]
            lines.append(
                "- Competitors: " + (", ".join(f"{n} ({c})" for n, c in comps) if comps else "none")
            )
            cites = self.citation_counts(engine)
            lines.append(f"- Cited URLs: {len(cites)} unique")
            lines += [f"  - {u} ({c})" for u, c in cites[:15]]

        lines += ["", "## Per-query details"]
        for q in self.queries:
            lines += ["", f"### {q}", ""]
            for r in (x for x in self.results if x.query == q):
                if r.error:
                    lines.append(f"- **{r.engine}**: error - {_cell(r.error)}")
                    continue
                verdict = "yes" if r.mentioned else "no"
                pos = f", position {r.position}" if r.position is not None else ""
                lines.append(f"- **{r.engine}**: mentioned: {verdict}{pos}")
                if r.excerpt:
                    lines.append(f"  - Excerpt: {_cell(r.excerpt)}")
                if r.competitors:
                    lines.append(f"  - Competitors: {', '.join(r.competitors)}")
                if r.citations:
                    cites = ", ".join(f"{c.url} ({c.source})" for c in r.citations)
                    lines.append(f"  - Citations: {cites}")

        lines += [
            "",
            "---",
            "",
            "Generated by "
            "[ai-visibility-check](https://github.com/lazymetrics/ai-visibility-check). "
            "Model answers change; this is a snapshot. "
            f"[{CTA_TEXT}]({CTA_URL})",
            "",
        ]
        return "\n".join(lines)

    def write(self, markdown_path: str | Path | None, json_path: str | Path | None) -> None:
        if markdown_path:
            Path(markdown_path).write_text(self.to_markdown(), encoding="utf-8")
        if json_path:
            Path(json_path).write_text(self.to_json() + "\n", encoding="utf-8")
