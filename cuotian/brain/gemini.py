"""Google Gemini provider (has a free tier)."""

from __future__ import annotations

from cuotian.brain.base import Message, Provider, ProviderError, RateLimitError


class GeminiProvider(Provider):
    name = "gemini"

    def __init__(self, api_key: str, model: str, timeout: int = 60):
        super().__init__(api_key, model, timeout)
        from google import genai

        self._client = genai.Client(
            api_key=api_key,
            http_options={"timeout": timeout * 1000},
        )

    def chat(self, system: str, history: list[Message]) -> str:
        from google.genai import errors, types

        contents = [
            types.Content(
                role="model" if m.role == "assistant" else "user",
                parts=[types.Part(text=m.content)],
            )
            for m in history
        ]
        try:
            resp = self._client.models.generate_content(
                model=self.model,
                contents=contents,
                config=types.GenerateContentConfig(system_instruction=system),
            )
        except errors.APIError as e:
            if getattr(e, "code", None) == 429:
                raise RateLimitError(f"Gemini rate limit: {e}") from e
            raise ProviderError(f"Gemini error: {e}") from e
        except Exception as e:  # network, timeout, etc.
            raise ProviderError(f"Gemini error: {e}") from e

        text = (resp.text or "").strip()
        if not text:
            raise ProviderError("Gemini returned an empty response")
        return text

    def list_models(self) -> list[str]:
        try:
            return sorted(
                m.name.removeprefix("models/")
                for m in self._client.models.list()
                if getattr(m, "name", None)
            )
        except Exception as e:
            raise ProviderError(f"Gemini error: {e}") from e
