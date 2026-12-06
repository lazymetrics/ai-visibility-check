"""ChatGPT via the OpenAI Chat Completions API."""

from __future__ import annotations

from .base import ChatCompletionsEngine


class OpenAIEngine(ChatCompletionsEngine):
    id = "openai"
    label = "ChatGPT (OpenAI)"
    env_var = "OPENAI_API_KEY"
    endpoint = "https://api.openai.com/v1/chat/completions"
    default_model = "gpt-4o-mini"
