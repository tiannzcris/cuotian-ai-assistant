"""Parses <action>{...}</action> tags from Cuotian's reply and executes safe tools."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

from cuotian.config import Settings
from cuotian.memory import MemoryStore
from cuotian.tools.coding import resolve_project
from cuotian.tools.pc import get_time, list_projects, open_app, open_url, web_search
from cuotian.tools.system import lock_pc, media_control, system_status, volume_control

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


@dataclass
class ReminderRequest:
    seconds: float
    message: str


@dataclass
class VisionRequest:
    question: str


@dataclass
class ToolOutcome:
    message: str
    pending_coding: PendingCodingTask | None = None
    reminder: ReminderRequest | None = None
    vision: VisionRequest | None = None
    memory_changed: bool = False


def is_confirm(text: str) -> bool:
    t = re.sub(r"[^a-z0-9\s]", "", text.lower()).strip()
    return t in _CONFIRM_WORDS


def is_cancel(text: str) -> bool:
    t = re.sub(r"[^a-z0-9\s]", "", text.lower()).strip()
    return t in _CANCEL_WORDS


def parse_action(reply_text: str) -> tuple[str, Action | None]:
    """Extract an optional <action>{...}</action> block from the AI reply."""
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
    action: Action,
    cfg: Settings,
    memory: MemoryStore | None = None,
) -> ToolOutcome:
    """Execute a tool or return a follow-up request (coding / reminder / vision)."""
    t = action.tool
    a = action.args

    if t == "open_app":
        return ToolOutcome(open_app(str(a.get("name", ""))))
    if t == "open_url":
        return ToolOutcome(open_url(str(a.get("url", ""))))
    if t == "web_search":
        return ToolOutcome(web_search(str(a.get("query", ""))))
    if t == "get_time":
        return ToolOutcome(f"Ang oras ngayon ay {get_time()}.")
    if t == "list_projects":
        return ToolOutcome(list_projects(cfg.projects_dir))

    # System & media controls
    if t == "volume":
        try:
            steps = max(1, min(25, int(a.get("steps") or 5)))
        except (TypeError, ValueError):
            steps = 5
        return ToolOutcome(volume_control(str(a.get("action", "up")), steps=steps))
    if t == "media":
        return ToolOutcome(media_control(str(a.get("action", "play_pause"))))
    if t == "system_status":
        return ToolOutcome(system_status())
    if t == "lock_pc":
        return ToolOutcome(lock_pc())

    # Long-term memory
    if t == "remember":
        if memory is None:
            return ToolOutcome("Hindi naka-enable ang memory store.")
        return ToolOutcome(memory.add(str(a.get("fact", ""))), memory_changed=True)
    if t == "forget":
        if memory is None:
            return ToolOutcome("Hindi naka-enable ang memory store.")
        return ToolOutcome(memory.forget(str(a.get("keyword", ""))), memory_changed=True)
    if t == "list_memories":
        if memory is None:
            return ToolOutcome("Walang memory store.")
        items = memory.list_all()
        if not items:
            return ToolOutcome("Wala pa akong naka-save na memory tungkol sa iyo.")
        return ToolOutcome("Mga tanda ko:\n• " + "\n• ".join(items))

    # Timers & reminders
    if t == "set_reminder":
        try:
            mins = float(a.get("minutes") or 0)
            secs = float(a.get("seconds") or 0)
        except (TypeError, ValueError):
            return ToolOutcome("Hindi ko naintindihan ang oras ng reminder boss. Ulitin mo nga?")
        total_secs = mins * 60.0 + secs
        if total_secs <= 0:
            return ToolOutcome("Gaano katagal ang timer o reminder boss?")
        msg = str(a.get("message") or "Tapos na ang timer mo!").strip()
        if total_secs >= 60:
            dur_lbl = f"{total_secs / 60:.0f} minuto" if total_secs % 60 == 0 else f"{total_secs / 60:.1f} minuto"
        else:
            dur_lbl = f"{int(total_secs)} segundo"
        return ToolOutcome(
            f"⏰ Na-set ko na ang reminder sa loob ng {dur_lbl}: \"{msg}\"",
            reminder=ReminderRequest(seconds=total_secs, message=msg),
        )

    # On-demand screen vision
    if t == "analyze_screen":
        q = str(a.get("question") or "Ano ang nakikita mo sa screen?").strip()
        return ToolOutcome("👁️ Tinitingnan ko ang screen mo...", vision=VisionRequest(question=q))

    # Coding agent delegation
    if t == "delegate_coding":
        agent = str(a.get("agent") or cfg.default_coding_agent or "claude").strip().lower()
        project_name = str(a.get("project") or cfg.default_project or "").strip()
        task = str(a.get("task") or "").strip()
        if not task:
            return ToolOutcome("Boss, ano ang eksaktong ipapagawa natin sa coding agent?")

        proj_path = resolve_project(project_name, cfg)
        if not proj_path:
            avail = list_projects(cfg.projects_dir)
            hint = f"Hindi ko mahanap ang project na '{project_name}'." if project_name else "Aling project folder ang gagamitin?"
            return ToolOutcome(f"{hint} {avail}")

        pending = PendingCodingTask(agent=agent, project_path=proj_path, task=task)
        agent_label = "Codex CLI" if "codex" in agent else "Claude Code"
        return ToolOutcome(
            f"Ipapasa ko kay **{agent_label}** sa project na `{proj_path.name}`:\n"
            f'"{task}"\n\nSabihin ang **go / oo** para ituloy, o **cancel** para ihinto.',
            pending_coding=pending,
        )

    return ToolOutcome(f"Hindi kilalang tool: {t}")
