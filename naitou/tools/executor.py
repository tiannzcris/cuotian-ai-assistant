"""Parses <action>{...}</action> tags from Naitou's reply and executes safe tools."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

from naitou.config import Settings
from naitou.tools.coding import resolve_project
from naitou.tools.pc import get_time, list_projects, open_app, open_url, web_search

_ACTION_RE = re.compile(r"<action>\s*(\{[\s\S]*?\})\s*</action>", re.IGNORECASE)

_CONFIRM_WORDS = {
    "go", "oo", "o", "yes", "yeah", "yep", "sige", "sigi", "ge", "ok", "okay",
    "ituloy", "tuloy", "g", "proceed", "confirm", "do it", "gawin mo", "sige na",
}
_CANCEL_WORDS = {
    "no", "hindi", "wag", "huwag", "cancel", "stop", "tama na", "abort", "nevermind", "nvm",
}


@dataclass
class Action:
    tool: str
    args: dict


@dataclass
class PendingCodingTask:
    agent: str
    project_path: Path
    task: str


def is_confirm(text: str) -> bool:
    t = re.sub(r"[^a-z0-9\s]", "", text.lower()).strip()
    return t in _CONFIRM_WORDS


def is_cancel(text: str) -> bool:
    t = re.sub(r"[^a-z0-9\s]", "", text.lower()).strip()
    return t in _CANCEL_WORDS


def parse_action(reply_text: str) -> tuple[str, Action | None]:
    """Extract an optional <action>{...}</action> block from the AI reply.

    Returns `(clean_reply_text, Action | None)`.
    """
    match = _ACTION_RE.search(reply_text)
    if not match:
        return reply_text.strip(), None

    clean = _ACTION_RE.sub("", reply_text).strip()
    try:
        data = json.loads(match.group(1))
        tool = str(data.get("tool", "")).strip().lower()
        args = data.get("args") or {}
        if not isinstance(args, dict):
            args = {}
        if tool:
            return clean, Action(tool=tool, args=args)
    except Exception:
        pass
    return clean, None


def execute_action(
    action: Action, cfg: Settings
) -> tuple[str, PendingCodingTask | None]:
    """Run a PC tool immediately, or prepare a PendingCodingTask for confirmation."""
    t = action.tool
    a = action.args

    if t == "open_app":
        return open_app(str(a.get("name", ""))), None
    if t == "open_url":
        return open_url(str(a.get("url", ""))), None
    if t == "web_search":
        return web_search(str(a.get("query", ""))), None
    if t == "get_time":
        return f"Ang oras ngayon ay {get_time()}.", None
    if t == "list_projects":
        return list_projects(cfg.projects_dir), None

    if t == "delegate_coding":
        agent = str(a.get("agent") or cfg.default_coding_agent or "claude").strip().lower()
        project_name = str(a.get("project") or cfg.default_project or "").strip()
        task = str(a.get("task") or "").strip()
        if not task:
            return "Boss, ano ang eksaktong ipapagawa natin sa coding agent?", None

        proj_path = resolve_project(project_name, cfg)
        if not proj_path:
            avail = list_projects(cfg.projects_dir)
            hint = f"Hindi ko mahanap ang project na '{project_name}'." if project_name else "Aling project folder ang gagamitin?"
            return f"{hint} {avail}", None

        pending = PendingCodingTask(agent=agent, project_path=proj_path, task=task)
        agent_label = "Codex CLI" if "codex" in agent else "Claude Code"
        return (
            f"Ipapasa ko kay **{agent_label}** sa project na `{proj_path.name}`:\n"
            f'"{task}"\n\nSabihin ang **go / oo** para ituloy, o **cancel** para ihinto.',
            pending,
        )

    return f"Hindi kilalang tool: {t}", None
