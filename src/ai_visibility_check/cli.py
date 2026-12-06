"""Command-line interface."""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

from rich.console import Console

from . import __version__
from .engines import ENGINES, normalize_engine_id
from .errors import NoEnginesError
from .queries import derive_category
from .runner import CheckConfig, VisibilityChecker
from .table import render_table

DESCRIPTION = """\
Check whether ChatGPT, Claude, Perplexity, and Grok (xAI API) name your brand when people
ask buying questions.

Queries come from --queries FILE, repeated --query TEXT, or are auto-generated from
--category (mostly unbranded buyer-intent prompts). If --category is also omitted, a category
is derived from the brand name (e.g. "Acme CRM" -> "CRM software", otherwise "software").

API keys are read from OPENAI_API_KEY, ANTHROPIC_API_KEY, PERPLEXITY_API_KEY, XAI_API_KEY.
Engines without a key are skipped with a warning.
"""


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="ai-visibility-check",
        description=DESCRIPTION,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    p.add_argument("--brand", required=True, help="brand / product name to look for")
    p.add_argument("--queries", metavar="PATH", help="text file, one query per line (# comments)")
    p.add_argument("--query", action="append", default=[], metavar="TEXT",
                   help="a single query (repeatable)")
    p.add_argument("--category", help="category used to auto-generate queries when none given")
    p.add_argument("--engines", help="comma-separated: openai,anthropic,perplexity,grok "
                   "(aliases: chatgpt, claude, xai). Default: all engines that have keys")
    for eid, cls in ENGINES.items():
        p.add_argument(
            f"--model-{eid}", metavar="ID", help=f"model id (default: {cls.default_model})"
        )
    p.add_argument("--out", default="ai-visibility-report.md", metavar="PATH",
                   help="Markdown report path (default: %(default)s)")
    p.add_argument("--json", default="ai-visibility-report.json", metavar="PATH", dest="json_path",
                   help="JSON report path (default: %(default)s)")
    p.add_argument("--no-files", action="store_true", help="print only; do not write report files")
    p.add_argument("--table", action=argparse.BooleanOptionalAction, default=True,
                   help="print the summary table (default: on)")
    p.add_argument("--timeout", type=float, default=60.0, help="seconds per request (default: 60)")
    p.add_argument("--sleep", type=float, default=0.0,
                   help="seconds between requests (default: 0)")
    p.add_argument("-v", "--verbose", action="store_true", help="verbose output")
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    return p


def read_queries_file(path: str) -> list[str]:
    lines = Path(path).read_text(encoding="utf-8").splitlines()
    return [ln.strip() for ln in lines if ln.strip() and not ln.strip().startswith("#")]


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)  # argparse exits with code 2 on bad usage
    err = Console(stderr=True)
    logging.basicConfig(
        level=logging.INFO if args.verbose else logging.ERROR,
        format="%(levelname)s: %(message)s",
        stream=sys.stderr,
    )

    queries: list[str] = []
    try:
        if args.queries:
            queries += read_queries_file(args.queries)
        queries += [q.strip() for q in args.query if q.strip()]
        engines = None
        if args.engines:
            engines = [normalize_engine_id(e) for e in args.engines.split(",") if e.strip()]
            if not engines:
                raise ValueError("--engines is empty")
    except (OSError, ValueError) as exc:
        err.print(f"error: {exc}", markup=False)
        return 2
    if args.queries and not queries and not args.query:
        err.print(f"error: no queries found in {args.queries}", markup=False)
        return 2

    models = {eid: getattr(args, f"model_{eid}") for eid in ENGINES}
    config = CheckConfig(engines=engines, models={k: v for k, v in models.items() if v},
                         timeout=args.timeout, sleep=args.sleep)
    category = args.category or (None if queries else derive_category(args.brand))
    try:
        checker = VisibilityChecker(args.brand, queries or None, category, config)
        report = checker.run()
    except NoEnginesError as exc:
        err.print(f"error: {exc}", markup=False)
        err.print("Set the keys in your environment (see .env.example), or pass --engines.",
                  markup=False)
        return 2
    except ValueError as exc:
        err.print(f"error: {exc}", markup=False)
        return 2
    except Exception as exc:  # noqa: BLE001 - last-resort handler
        err.print(f"unexpected error: {type(exc).__name__}: {exc}", markup=False)
        return 1

    for s in report.engines_skipped:
        err.print(f"warning: skipping {s['id']}: {ENGINES[s['id']].env_var} is not set",
                  markup=False)
    if args.table:
        render_table(report, Console(), verbose=args.verbose)
    if not args.no_files:
        try:
            report.write(args.out, args.json_path)
        except OSError as exc:
            err.print(f"error: could not write reports: {exc}", markup=False)
            return 1
        print(f"\nWrote {args.out} and {args.json_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
