"""Perplexity via its OpenAI-compatible API (``sonar``, ``sonar-pro``, ...).

Perplexity returns ``citations`` (list of URL strings) and/or ``search_results``
(list of objects with a ``url``); both are parsed as first-class cited URLs.
"""

from __future__ import annotations

from .base import ChatCompletionsEngine


class PerplexityEngine(ChatCompletionsEngine):
    id = "perplexity"
    label = "Perplexity"
    env_var = "PERPLEXITY_API_KEY"
    endpoint = "https://api.perplexity.ai/chat/completions"
    default_model = "sonar"
