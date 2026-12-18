"""Safe Windows PC tools that Cuotian can run directly (100% free)."""

from __future__ import annotations

import datetime
import os
import shutil
import subprocess
import urllib.parse
import webbrowser
from pathlib import Path

# Common Windows apps mapped to commands / executables
APP_MAP: dict[str, tuple[str, ...]] = {
    "vscode": ("code",),
    "vs code": ("code",),
    "visual studio code": ("code",),
    "code": ("code",),
    "chrome": ("chrome", r"C:\Program Files\Google\Chrome\Application\chrome.exe"),
    "google chrome": ("chrome", r"C:\Program Files\Google\Chrome\Application\chrome.exe"),
    "edge": ("msedge", r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
    "browser": ("msedge", "chrome"),
    "notepad": ("notepad.exe",),
    "calculator": ("calc.exe",),
    "calc": ("calc.exe",),
    "explorer": ("explorer.exe",),
    "files": ("explorer.exe",),
    "file explorer": ("explorer.exe",),
    "terminal": ("wt.exe", "powershell.exe"),
    "powershell": ("powershell.exe",),
    "cmd": ("cmd.exe",),
    "paint": ("mspaint.exe",),
    "settings": ("ms-settings:",),
    "spotify": ("spotify:",),
    "discord": ("discord:",),
    "task manager": ("taskmgr.exe",),
}


def open_app(name: str) -> str:
    """Open an allowlisted Windows app by friendly name."""
    key = (name or "").strip().lower()
    if not key:
        return "Walang pangalan ng app na ibinigay."

    # Security: only allow known apps from APP_MAP (blocks arbitrary file/script execution)
    candidates = APP_MAP.get(key)
    if not candidates:
        allowed = ", ".join(sorted({"vscode", "chrome", "edge", "notepad", "calculator", "explorer", "terminal", "spotify", "discord", "settings"}))
        return f"Hindi naka-allowlist ang app na '{name}'. Mga puwedeng buksan: {allowed}."

    for cand in candidates:
        if cand.endswith(":"):
            try:
                os.startfile(cand)  # type: ignore[attr-defined]
                return f"Binuksan ko na ang {name}."
            except OSError:
                continue

        exe = cand if Path(cand).exists() else shutil.which(cand)
        if exe:
            try:
                subprocess.Popen([exe], shell=False)
                return f"Binuksan ko na ang {name}."
            except OSError:
                continue

    return f"Hindi ko mahanap o mabuksan ang app na '{name}' sa PC mo."


def open_url(url: str) -> str:
    """Open an http(s) URL in the default browser."""
    u = (url or "").strip()
    if not u:
        return "Walang URL na ibinigay."
    if not u.startswith(("http://", "https://")):
        u = "https://" + u
    parsed = urllib.parse.urlparse(u)
    if parsed.scheme not in ("http", "https") or not parsed.netloc or any(c.isspace() for c in u):
        return "Hindi valid o hindi ligtas ang URL."
    webbrowser.open(u)
    return f"Binuksan ko na ang {u}."


def web_search(query: str) -> str:
    """Search Google in the default browser."""
    q = (query or "").strip()
    if not q:
        return "Ano ang gusto mong i-search?"
    url = "https://www.google.com/search?q=" + urllib.parse.quote_plus(q)
    webbrowser.open(url)
    return f"Nag-search ako sa Google ng: {q}"


def get_time() -> str:
    """Return the current local date and time."""
    now = datetime.datetime.now()
    return now.strftime("%A, %B %d, %Y — %I:%M %p")


def list_projects(projects_dir: str) -> str:
    """List project folders in the user's Projects directory."""
    root = Path(projects_dir).expanduser()
    if not root.exists():
        return f"Walang folder na {root}."
    folders = sorted(p.name for p in root.iterdir() if p.is_dir() and not p.name.startswith("."))
    if not folders:
        return f"Walang projects sa loob ng {root}."
    return "Mga projects mo: " + ", ".join(folders)
