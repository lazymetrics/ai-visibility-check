"""Grok via the official xAI API (https://docs.x.ai/).

The xAI API is OpenAI-compatible: ``POST https://api.x.ai/v1/chat/completions`` with a
``Bearer`` token read from ``XAI_API_KEY``. Override the model with ``--model-grok``
(for example ``grok-4.3`` or the legacy ``grok-4`` alias) if you want a different id.
"""

from __future__ import annotations

from typing import ClassVar

from .base import ChatCompletionsEngine


class GrokEngine(ChatCompletionsEngine):
    """Grok (xAI API)."""

    id = "grok"
    label = "Grok (xAI API)"
    env_var = "XAI_API_KEY"
    endpoint = "https://api.x.ai/v1/chat/completions"
    default_model = "grok-4.7"
    # grok-4.7 is a reasoning model; hidden reasoning tokens count against the limit.
    max_tokens: ClassVar[int] = 2000
