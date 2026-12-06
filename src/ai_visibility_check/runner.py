"""VisibilityChecker: resolve engines from env, run queries, build a Report."""

from __future__ import annotations

import logging
import os
import re
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from datetime import datetime, timezone

from .engines import ENGINES, Engine, normalize_engine_id
from .errors import EngineError, NoEnginesError
from .models import QueryResult
from .parsing import analyze_answer
from .queries import generate_queries
from .report import Report

log = logging.getLogger("ai_visibility_check")


@dataclass
class CheckConfig:
    """Run configuration.

    ``engines`` is a list of engine ids/aliases (``None`` = all engines that have keys).
    ``models`` maps engine id -> model override.
    """

    engines: list[str] | None = None
    models: dict[str, str] = field(default_factory=dict)
    timeout: float = 60.0
    sleep: float = 0.0


def resolve_engines(
    config: CheckConfig, env: Mapping[str, str] | None = None
) -> tuple[list[Engine], list[dict[str, str]]]:
    """Build engines that have keys; list the rest as skipped (``missing_api_key``)."""
    env = os.environ if env is None else env
    ids = [normalize_engine_id(e) for e in (config.engines or list(ENGINES))]
    models = {normalize_engine_id(k): v for k, v in config.models.items() if v}
    engines: list[Engine] = []
    skipped: list[dict[str, str]] = []
    for eid in dict.fromkeys(ids):
        cls = ENGINES[eid]
        key = (env.get(cls.env_var) or "").strip()
        if not key:
            skipped.append({"id": eid, "reason": "missing_api_key"})
            log.warning("Skipping %s: %s is not set", eid, cls.env_var)
            continue
        engines.append(cls(api_key=key, model=models.get(eid), timeout=config.timeout))
    return engines, skipped


class VisibilityChecker:
    """Ask each available engine the queries and report whether ``brand`` is named."""

    def __init__(
        self,
        brand: str,
        queries: list[str] | None = None,
        category: str | None = None,
        config: CheckConfig | None = None,
        env: Mapping[str, str] | None = None,
        on_result: Callable[[QueryResult], None] | None = None,
    ) -> None:
        if not brand or not brand.strip():
            raise ValueError("brand must not be empty")
        self.brand = brand.strip()
        self.category = category
        self.queries = list(queries) if queries else generate_queries(self.brand, category)
        self.config = config or CheckConfig()
        self.env = env
        self.on_result = on_result

    def run(self) -> Report:
        engines, skipped = resolve_engines(self.config, self.env)
        if not engines:
            raise NoEnginesError(
                "No engines available: set at least one of "
                + ", ".join(cls.env_var for cls in ENGINES.values())
            )
        exclude = re.findall(r"[A-Za-z0-9+&.-]+", self.category or "")
        results: list[QueryResult] = []
        first = True
        for engine in engines:
            for query in self.queries:
                if not first and self.config.sleep > 0:
                    time.sleep(self.config.sleep)
                first = False
                try:
                    answer = engine.ask(query)
                    result = analyze_answer(
                        brand=self.brand,
                        query=query,
                        engine=engine.id,
                        answer=answer,
                        exclude=exclude,
                    )
                except EngineError as exc:
                    log.warning("%s failed for %r: %s", engine.id, query, exc.message)
                    result = QueryResult(
                        query=query, engine=engine.id, error=exc.message, model=engine.model
                    )
                results.append(result)
                if self.on_result:
                    self.on_result(result)
        return Report(
            brand=self.brand,
            category=self.category,
            generated_at=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            queries=self.queries,
            engines_used=[e.id for e in engines],
            engines_skipped=skipped,
            results=results,
            models={e.id: e.model for e in engines},
        )
