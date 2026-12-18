"""Local persistent long-term memory stored in cuotian_memory.json (gitignored)."""

from __future__ import annotations

import datetime
import json
import re
from pathlib import Path

from cuotian.config import PROJECT_ROOT

DEFAULT_MEMORY_PATH = PROJECT_ROOT / "cuotian_memory.json"


class MemoryStore:
    def __init__(self, path: Path = DEFAULT_MEMORY_PATH):
        self.path = path
        self._items: list[dict[str, str]] = []
        self.load()

    def load(self) -> None:
        if not self.path.exists():
            self._items = []
            return
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            if isinstance(data, list):
                self._items = [x for x in data if isinstance(x, dict) and x.get("fact")]
        except Exception:
            self._items = []

    def _save(self) -> None:
        self.path.write_text(
            json.dumps(self._items, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )

    def add(self, fact: str) -> str:
        # Strip any embedded <action> tags to prevent stored prompt injection
        clean = re.sub(r"</?action>", "", fact, flags=re.IGNORECASE).strip()
        if not clean:
            return "Walang impormasyon na tatandaan."
        # Avoid exact duplicates
        for item in self._items:
            if item["fact"].lower() == clean.lower():
                return f"Tanda ko na iyan: {clean}"
        self._items.append(
            {
                "fact": clean,
                "saved_at": datetime.datetime.now().strftime("%Y-%m-%d %H:%M"),
            }
        )
        self._save()
        return f"Tanda ko na boss: {clean}"

    def forget(self, keyword: str) -> str:
        kw = keyword.strip().lower()
        if not kw:
            return "Ano ang gusto mong kalimutan ko?"
        before = len(self._items)
        self._items = [x for x in self._items if kw not in x["fact"].lower()]
        removed = before - len(self._items)
        if removed == 0:
            return f"Wala akong nahanap na memory tungkol sa '{keyword}'."
        self._save()
        return f"Kinalimutan ko na ang {removed} memory tungkol sa '{keyword}'."

    def list_all(self) -> list[str]:
        return [x["fact"] for x in self._items]

    def format_for_prompt(self) -> str:
        if not self._items:
            return ""
        lines = "\n".join(f"- {x['fact']}" for x in self._items[-40:])
        return f"\nSaved long-term memories about the user (use naturally when relevant):\n{lines}\n"
