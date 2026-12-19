"""Optional CLI brain providers using local Claude Code or Codex subscriptions."""

from __future__ import annotations

import shutil
import subprocess

from cuotian.brain.base import Message, Provider, ProviderError


def _format_conversation(system: str, history: list[Message]) -> str:
    lines = [f"[System Instructions]\n{system}\n", "[Conversation]"]
    for m in history[-10:]:
        who = "User" if m.role == "user" else "Assistant"
        lines.append(f"{who}: {m.content}")
    lines.append("Assistant:")
    return "\n".join(lines)


class _CLISubscriptionProvider(Provider):
    cli_name: str = ""

    def __init__(self, api_key: str = "", model: str = "", timeout: int = 120):
        super().__init__(api_key, model or self.cli_name, timeout)
        self._exe = shutil.which(self.cli_name)
        if not self._exe:
            raise ProviderError(f"{self.cli_name} CLI not found in PATH")

    def _build_cmd(self, prompt: str) -> list[str]:
        raise NotImplementedError

    def chat(self, system: str, history: list[Message]) -> str:
        prompt = _format_conversation(system, history)
        try:
            proc = subprocess.run(
                self._build_cmd(prompt),
                capture_output=True,
                text=True,
                timeout=self.timeout,
                encoding="utf-8",
                errors="replace",
            )
        except subprocess.TimeoutExpired as e:
            raise ProviderError(f"{self.name} timed out after {self.timeout}s") from e
        except Exception as e:
            raise ProviderError(f"{self.name} error: {e}") from e

        out = (proc.stdout or "").strip()
        if proc.returncode != 0 or not out:
            err = (proc.stderr or "").strip() or f"exit code {proc.returncode}"
            raise ProviderError(f"{self.name} failed: {err}")
        return out


class ClaudeCLIProvider(_CLISubscriptionProvider):
    name = "claude_cli"
    cli_name = "claude"

    def _build_cmd(self, prompt: str) -> list[str]:
        return [self._exe, "-p", prompt]


class CodexCLIProvider(_CLISubscriptionProvider):
    name = "codex_cli"
    cli_name = "codex"

    def _build_cmd(self, prompt: str) -> list[str]:
        return [self._exe, "exec", prompt]
