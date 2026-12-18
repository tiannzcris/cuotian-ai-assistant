"""Lightweight GitHub update checker for Cuotian AI Assistant (stdlib only)."""

from __future__ import annotations

import re
import urllib.request
from dataclasses import dataclass

from cuotian import __version__

REPO_URL = "https://github.com/tiannzcris/cuotian-ai-assistant"
REMOTE_INIT_URL = (
    "https://raw.githubusercontent.com/tiannzcris/cuotian-ai-assistant/main/cuotian/__init__.py"
)
_VER_RE = re.compile(r'__version__\s*=\s*["\']([0-9]+(?:\.[0-9]+)*)["\']')


@dataclass
class UpdateInfo:
    current: str
    latest: str | None
    update_available: bool
    error: str | None = None


def _parse_ver(v: str) -> tuple[int, ...]:
    return tuple(int(p) for p in v.strip().split(".") if p.isdigit())


def check_for_updates(timeout: float = 5.0) -> UpdateInfo:
    """Check GitHub main branch for a newer Cuotian version."""
    try:
        req = urllib.request.Request(
            REMOTE_INIT_URL,
            headers={"User-Agent": f"Cuotian/{__version__}"},
        )
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = resp.read(2048).decode("utf-8", errors="ignore")
        m = _VER_RE.search(body)
        if not m:
            return UpdateInfo(__version__, None, False, "Hindi mabasa ang remote version.")
        latest = m.group(1)
        is_newer = _parse_ver(latest) > _parse_ver(__version__)
        return UpdateInfo(__version__, latest, is_newer)
    except Exception as e:
        return UpdateInfo(__version__, None, False, str(e))
