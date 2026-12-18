"""Providers that speak the OpenAI API format: Groq, OpenRouter, OpenAI."""

from __future__ import annotations

from cuotian.brain.base import Message, Provider, ProviderError, RateLimitError


class OpenAICompatibleProvider(Provider):
    name = "openai"
    base_url: str | None = None

    def __init__(self, api_key: str, model: str, timeout: int = 60):
        super().__init__(api_key, model, timeout)
        from openai import OpenAI

        self._client = OpenAI(
            api_key=api_key,
            base_url=self.base_url,
            timeout=timeout,
            max_retries=0,  # the router handles switching instead of retrying
            default_headers=self.extra_headers(),
        )

    def extra_headers(self) -> dict[str, str]:
        return {}

    def chat(self, system: str, history: list[Message]) -> str:
        import openai

        messages = [{"role": "system", "content": system}]
        messages += [{"role": m.role, "content": m.content} for m in history]
        try:
            resp = self._client.chat.completions.create(model=self.model, messages=messages)
        except openai.RateLimitError as e:
            raise RateLimitError(f"{self.name} rate limit: {e}") from e
        except Exception as e:
            raise ProviderError(f"{self.name} error: {e}") from e

        text = (resp.choices[0].message.content or "").strip() if resp.choices else ""
        if not text:
            raise ProviderError(f"{self.name} returned an empty response")
        return text

    def list_models(self) -> list[str]:
        try:
            return sorted(m.id for m in self._client.models.list().data)
        except Exception as e:
            raise ProviderError(f"{self.name} error: {e}") from e


class GroqProvider(OpenAICompatibleProvider):
    name = "groq"
    base_url = "https://api.groq.com/openai/v1"


class OpenRouterProvider(OpenAICompatibleProvider):
    name = "openrouter"
    base_url = "https://openrouter.ai/api/v1"

    def extra_headers(self) -> dict[str, str]:
        return {"X-Title": "Cuotian"}


class OpenAIProvider(OpenAICompatibleProvider):
    name = "openai"
    base_url = None
