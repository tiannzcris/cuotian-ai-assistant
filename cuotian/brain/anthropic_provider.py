"""Anthropic Claude API provider (paid, pay-as-you-go)."""

from __future__ import annotations

from cuotian.brain.base import Message, Provider, ProviderError, RateLimitError


class AnthropicProvider(Provider):
    name = "anthropic"

    def __init__(self, api_key: str, model: str, timeout: int = 60):
        super().__init__(api_key, model, timeout)
        import anthropic

        self._client = anthropic.Anthropic(api_key=api_key, timeout=timeout, max_retries=0)

    def chat(self, system: str, history: list[Message]) -> str:
        import anthropic

        try:
            resp = self._client.messages.create(
                model=self.model,
                max_tokens=1024,
                system=system,
                messages=[{"role": m.role, "content": m.content} for m in history],
            )
        except anthropic.RateLimitError as e:
            raise RateLimitError(f"Anthropic rate limit: {e}") from e
        except Exception as e:
            raise ProviderError(f"Anthropic error: {e}") from e

        text = "".join(b.text for b in resp.content if getattr(b, "type", "") == "text").strip()
        if not text:
            raise ProviderError("Anthropic returned an empty response")
        return text
