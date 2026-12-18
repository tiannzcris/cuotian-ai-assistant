"""Instant Vocal Shortcuts (custom codewords -> single or multi-step actions)."""

from __future__ import annotations

import datetime
import json
import re
from dataclasses import dataclass
from pathlib import Path

from cuotian.config import PROJECT_ROOT, Settings
from cuotian.tools.pc import open_app, open_url, web_search
from cuotian.tools.system import lock_pc, media_control, system_status, volume_control

SHORTCUTS_PATH = PROJECT_ROOT / "shortcuts.json"

DEFAULT_SHORTCUTS: list[dict] = [
    {
        "phrases": ["clip that", "cuotian clip that", "i-clip mo yan"],
        "reply": "Clipped na, boss! Naka-save na sa Pictures.",
        "steps": [{"tool": "clip_screen", "args": {}}],
    },
    {
        "phrases": ["drop my needle", "drop the needle", "drop the beat"],
        "reply": "Dropping the needle, boss!",
        "steps": [{"tool": "media", "args": {"action": "play_pause"}}],
    },
    {
        "phrases": ["hold my needle", "hold the needle", "stop the beat"],
        "reply": "Holding the needle, boss.",
        "steps": [{"tool": "media", "args": {"action": "play_pause"}}],
    },
    {
        "phrases": ["activate mark 42", "mark 42", "code mode", "work mode"],
        "reply": "Activating Mark 42. Ready to code, boss!",
        "steps": [
            {"tool": "open_app", "args": {"name": "vscode"}},
            {"tool": "open_app", "args": {"name": "terminal"}},
        ],
    },
    {
        "phrases": ["stealth mode", "going dark", "ninja mode"],
        "reply": "Going dark, boss.",
        "steps": [
            {"tool": "volume", "args": {"action": "mute"}},
            {"tool": "lock_pc", "args": {}},
        ],
    },
]


@dataclass
class ShortcutMatch:
    phrase: str
    reply: str
    steps: list[dict]


def _norm(text: str) -> str:
    return re.sub(r"[^a-z0-9\s]", " ", text.lower()).strip()


def _collapse(text: str) -> str:
    return " ".join(_norm(text).split())


def save_screenshot_clip() -> str:
    """Save a timestamped PNG screenshot to Pictures/Cuotian Clips."""
    from cuotian.tools.vision import capture_screen_png

    clips_dir = Path.home() / "Pictures" / "Cuotian Clips"
    clips_dir.mkdir(parents=True, exist_ok=True)
    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    out_path = clips_dir / f"clip_{ts}.png"
    png = capture_screen_png(max_width=2560)
    out_path.write_bytes(png)
    return f"Na-save ang screenshot sa {out_path}"


class ShortcutStore:
    def __init__(self, path: Path = SHORTCUTS_PATH):
        self.path = path
        self._items: list[dict] = []
        self.load()

    def load(self) -> None:
        if not self.path.exists():
            self._items = [dict(x) for x in DEFAULT_SHORTCUTS]
            self._save()
            return
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            if isinstance(data, list):
                self._items = data
            else:
                self._items = [dict(x) for x in DEFAULT_SHORTCUTS]
        except Exception:
            self._items = [dict(x) for x in DEFAULT_SHORTCUTS]

    def _save(self) -> None:
        self.path.write_text(
            json.dumps(self._items, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )

    def match(self, spoken_text: str) -> ShortcutMatch | None:
        norm = _collapse(spoken_text)
        if not norm:
            return None
        for item in self._items:
            for phrase in item.get("phrases", []):
                p = _collapse(str(phrase))
                if p and (norm == p or p in norm):
                    return ShortcutMatch(
                        phrase=str(phrase),
                        reply=str(item.get("reply") or "Copy that, boss!"),
                        steps=list(item.get("steps") or []),
                    )
        return None

    def list_summary(self) -> str:
        lines = []
        for item in self._items:
            phrases = item.get("phrases") or []
            if phrases:
                tools = ", ".join(s.get("tool", "?") for s in item.get("steps", []))
                lines.append(f'• "{phrases[0]}" → {tools}')
        return "Mga Vocal Shortcuts mo:\n" + "\n".join(lines) if lines else "Walang naka-set na shortcuts."


def run_shortcut_steps(steps: list[dict], cfg: Settings) -> list[str]:
    """Execute each step of a matched vocal shortcut."""
    results: list[str] = []
    for step in steps:
        t = str(step.get("tool", "")).strip().lower()
        a = step.get("args") or {}
        if t == "clip_screen":
            results.append(save_screenshot_clip())
        elif t == "open_app":
            results.append(open_app(str(a.get("name", ""))))
        elif t == "open_url":
            results.append(open_url(str(a.get("url", ""))))
        elif t == "web_search":
            results.append(web_search(str(a.get("query", ""))))
        elif t == "volume":
            results.append(volume_control(str(a.get("action", "mute")), steps=int(a.get("steps") or 5)))
        elif t == "media":
            results.append(media_control(str(a.get("action", "play_pause"))))
        elif t == "system_status":
            results.append(system_status())
        elif t == "lock_pc":
            results.append(lock_pc())
    return results
