"""Common pieces shared by all AI providers."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Literal

Role = Literal["user", "assistant"]


@dataclass
class Message:
    role: Role
    content: str


class ProviderError(Exception):
    """Generic provider failure (bad key, server error, network...)."""


class RateLimitError(ProviderError):
    """Provider hit its quota / rate limit. Router will cool it down and switch."""


class Provider(ABC):
    name: str = "base"

    def __init__(self, api_key: str, model: str, timeout: int = 60):
        self.api_key = api_key
        self.model = model
        self.timeout = timeout

    @abstractmethod
    def chat(self, system: str, history: list[Message]) -> str:
        """Send the conversation and return the assistant reply text."""

    def list_models(self) -> list[str]:
        """Return available model IDs for this provider (optional)."""
        return []
