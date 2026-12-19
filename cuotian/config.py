"""Loads settings from the .env file."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_ROOT / ".env")


def _get(name: str, default: str = "") -> str:
    return os.getenv(name, default).strip()


def _get_int(name: str, default: int) -> int:
    try:
        return int(_get(name, str(default)))
    except ValueError:
        return default


@dataclass
class ProviderSettings:
    name: str
    api_key: str
    model: str

    @property
    def enabled(self) -> bool:
        if self.name in ("claude_cli", "codex_cli"):
            return True
        return bool(self.api_key)


@dataclass
class Settings:
    assistant_name: str = field(default_factory=lambda: _get("ASSISTANT_NAME", "Cuotian"))
    user_title: str = field(default_factory=lambda: _get("USER_TITLE", "boss"))
    language: str = field(default_factory=lambda: _get("LANGUAGE", "taglish").lower())
    orb_color: str = field(default_factory=lambda: _get("ORB_COLOR", "#22d3ee"))
    stt_model: str = field(default_factory=lambda: _get("STT_MODEL", "whisper-large-v3-turbo"))
    stt_language: str = field(default_factory=lambda: _get("STT_LANGUAGE", "tl"))
    tts_enabled: bool = field(default_factory=lambda: _get("TTS_ENABLED", "true").lower() in ("1", "true", "yes", "on"))
    tts_voice: str = field(default_factory=lambda: _get("TTS_VOICE", "fil-PH-AngeloNeural"))
    tts_rate: str = field(default_factory=lambda: _get("TTS_RATE", "+5%"))
    tts_effect: str = field(default_factory=lambda: _get("TTS_EFFECT", "cyber").lower())
    sfx_enabled: bool = field(
        default_factory=lambda: _get("SFX_ENABLED", "true").lower() in ("1", "true", "yes", "on")
    )
    hotkey: str = field(default_factory=lambda: _get("HOTKEY", "alt+c").lower())
    wake_word: str = field(default_factory=lambda: _get("WAKE_WORD", "hey cuotian"))
    wake_word_enabled: bool = field(
        default_factory=lambda: _get("WAKE_WORD_ENABLED", "true").lower() in ("1", "true", "yes", "on")
    )
    clap_wake: bool = field(
        default_factory=lambda: _get("CLAP_WAKE", "true").lower() in ("1", "true", "yes", "on")
    )
    wake_model: str = field(default_factory=lambda: _get("WAKE_MODEL", "base"))
    mic_sensitivity: float = field(default_factory=lambda: float(_get("MIC_SENSITIVITY", "0.010") or "0.010"))
    speaker_lock: bool = field(
        default_factory=lambda: _get("SPEAKER_LOCK", "true").lower() in ("1", "true", "yes", "on")
    )
    speaker_threshold: float = field(
        default_factory=lambda: float(_get("SPEAKER_THRESHOLD", "0.80") or "0.80")
    )
    projects_dir: str = field(
        default_factory=lambda: _get("PROJECTS_DIR", str(PROJECT_ROOT.parent))
    )
    default_project: str = field(default_factory=lambda: _get("DEFAULT_PROJECT", ""))
    default_coding_agent: str = field(
        default_factory=lambda: _get("DEFAULT_CODING_AGENT", "claude").lower()
    )
    coding_confirm: bool = field(
        default_factory=lambda: _get("CODING_CONFIRM", "true").lower() in ("1", "true", "yes", "on")
    )
    provider_order: list[str] = field(
        default_factory=lambda: [
            p.strip().lower()
            for p in _get("PROVIDER_ORDER", "groq,gemini,openrouter,openai,anthropic").split(",")
            if p.strip()
        ]
    )
    rate_limit_cooldown: int = field(default_factory=lambda: _get_int("RATE_LIMIT_COOLDOWN", 60))
    max_history: int = field(default_factory=lambda: _get_int("MAX_HISTORY", 20))
    request_timeout: int = field(default_factory=lambda: _get_int("REQUEST_TIMEOUT", 60))

    def provider(self, name: str) -> ProviderSettings:
        defaults = {
            "gemini": "gemini-3.5-flash-lite",
            "groq": "openai/gpt-oss-120b",
            "openrouter": "meta-llama/llama-3.3-70b-instruct:free",
            "openai": "gpt-4o-mini",
            "anthropic": "claude-3-5-haiku-latest",
        }
        key = name.upper()
        return ProviderSettings(
            name=name,
            api_key=_get(f"{key}_API_KEY"),
            model=_get(f"{key}_MODEL", defaults.get(name, "")),
        )


settings = Settings()
