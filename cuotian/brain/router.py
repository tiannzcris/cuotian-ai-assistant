"""The Brain: tries providers in order and auto-switches on failure."""

from __future__ import annotations

import time
from dataclasses import dataclass

from cuotian.brain.base import Message, Provider, ProviderError, RateLimitError
from cuotian.config import Settings
from cuotian.memory import MemoryStore
from cuotian.persona import system_prompt


def _build(name: str, api_key: str, model: str, timeout: int) -> Provider:
    if name == "gemini":
        from cuotian.brain.gemini import GeminiProvider
        return GeminiProvider(api_key, model, timeout)
    if name == "groq":
        from cuotian.brain.openai_compat import GroqProvider
        return GroqProvider(api_key, model, timeout)
    if name == "openrouter":
        from cuotian.brain.openai_compat import OpenRouterProvider
        return OpenRouterProvider(api_key, model, timeout)
    if name == "openai":
        from cuotian.brain.openai_compat import OpenAIProvider
        return OpenAIProvider(api_key, model, timeout)
    if name == "anthropic":
        from cuotian.brain.anthropic_provider import AnthropicProvider
        return AnthropicProvider(api_key, model, timeout)
    if name == "claude_cli":
        from cuotian.brain.cli_provider import ClaudeCLIProvider
        return ClaudeCLIProvider(api_key, model, timeout)
    if name == "codex_cli":
        from cuotian.brain.cli_provider import CodexCLIProvider
        return CodexCLIProvider(api_key, model, timeout)
    raise ValueError(f"Unknown provider: {name}")


@dataclass
class Reply:
    text: str
    provider: str
    model: str
    errors: list[str]


class NoProviderAvailable(Exception):
    pass


class Brain:
    def __init__(self, settings: Settings, memory: MemoryStore | None = None):
        self.settings = settings
        self.memory = memory
        self.system = system_prompt(
            settings, memory.format_for_prompt() if memory else ""
        )
        self.history: list[Message] = []
        self.providers: list[Provider] = []
        self.load_errors: list[str] = []
        self._cooldown_until: dict[str, float] = {}
        self.forced: str | None = None  # set with /use <name>

        for name in settings.provider_order:
            ps = settings.provider(name)
            if not ps.enabled:
                continue
            try:
                self.providers.append(_build(name, ps.api_key, ps.model, settings.request_timeout))
            except Exception as e:  # missing package, bad config...
                self.load_errors.append(f"{name}: {e}")

        # Auto-discover optional subscription CLIs (available via /use claude_cli or dropdown,
        # NOT added to auto-fallback unless the user puts them in PROVIDER_ORDER)
        self.optional_providers: dict[str, Provider] = {}
        for cli_name in ("claude_cli", "codex_cli"):
            if cli_name in self.provider_names:
                continue
            try:
                self.optional_providers[cli_name] = _build(cli_name, "", cli_name, max(90, settings.request_timeout))
            except Exception:
                pass

    # ---- info helpers ----
    @property
    def provider_names(self) -> list[str]:
        return [p.name for p in self.providers]

    @property
    def all_provider_names(self) -> list[str]:
        return self.provider_names + list(self.optional_providers.keys())

    def status(self) -> list[tuple[str, str, str]]:
        now = time.time()
        rows = []
        for p in self.providers:
            left = self._cooldown_until.get(p.name, 0) - now
            state = f"cooldown {int(left)}s" if left > 0 else "ready"
            if self.forced == p.name:
                state += " (forced)"
            rows.append((p.name, p.model, state))
        for p in self.optional_providers.values():
            state = "subscription CLI (forced)" if self.forced == p.name else "subscription CLI (use /use)"
            rows.append((p.name, p.model, state))
        return rows

    def reset(self) -> None:
        self.history.clear()

    def refresh_system_prompt(self) -> None:
        mem_text = self.memory.format_for_prompt() if self.memory else ""
        self.system = system_prompt(self.settings, mem_text)

    # ---- main call ----
    def ask(self, text: str) -> Reply:
        if not self.providers:
            raise NoProviderAvailable(
                "Walang naka-setup na AI provider. Maglagay ng kahit isang API key sa .env file."
            )

        self.history.append(Message("user", text))
        self.history = self.history[-self.settings.max_history:]

        candidates = self.providers
        if self.forced:
            if self.forced in self.optional_providers:
                candidates = [self.optional_providers[self.forced]]
            else:
                candidates = [p for p in self.providers if p.name == self.forced] or self.providers

        errors: list[str] = []
        now = time.time()
        for p in candidates:
            if not self.forced and self._cooldown_until.get(p.name, 0) > now:
                errors.append(f"{p.name}: skipped (cooldown)")
                continue
            try:
                answer = p.chat(self.system, self.history)
            except RateLimitError as e:
                self._cooldown_until[p.name] = time.time() + self.settings.rate_limit_cooldown
                errors.append(f"{p.name}: rate limit -> switching")
                continue
            except ProviderError as e:
                errors.append(f"{p.name}: {e}")
                continue
            self.history.append(Message("assistant", answer))
            return Reply(answer, p.name, p.model, errors)

        self.history.pop()  # don't keep the unanswered message
        raise NoProviderAvailable("Lahat ng provider ay nag-fail:\n  " + "\n  ".join(errors))
