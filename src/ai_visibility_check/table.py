"""Terminal rendering with rich."""

from __future__ import annotations

from rich.console import Console
from rich.table import Table

from .report import Report, _pct


def render_table(report: Report, console: Console, verbose: bool = False) -> None:
    console.print(f"[bold]AI visibility check for {report.brand}[/bold]", highlight=False)
    console.print(
        f"Queries: {len(report.queries)}    Engines: {', '.join(report.engines_used)}",
        highlight=False,
    )
    console.print()
    table = Table(box=None, pad_edge=False, header_style="bold")
    for col in ("Engine", "Mention rate", "Avg position", "Queries ok/err"):
        table.add_column(col, no_wrap=True)
    for engine, s in report.summary.items():
        ok = s["queries"] - s["errors"]
        avg = "-" if s["avg_position"] is None else f"{s['avg_position']:.1f}"
        table.add_row(engine, _pct(s["mentions"], ok), avg, f"{ok}/{s['errors']}")
    console.print(table)
    top = report.competitor_counts()[:5]
    if top:
        console.print()
        console.print(
            "Top competitors named: " + ", ".join(f"{n} ({c})" for n, c in top),
            highlight=False,
            markup=False,
        )
    if verbose:
        console.print()
        for q in report.queries:
            console.print(f"Q: {q}", highlight=False, markup=False)
            for r in (x for x in report.results if x.query == q):
                if r.error:
                    status = f"error ({r.error})"
                elif r.mentioned:
                    status = "mentioned" + (f" #{r.position}" if r.position else "")
                else:
                    status = "not mentioned"
                console.print(f"  {r.engine:<11}{status}", highlight=False, markup=False)
