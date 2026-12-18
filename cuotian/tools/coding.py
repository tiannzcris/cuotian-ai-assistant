"""Delegate coding tasks to Claude Code CLI or Codex CLI (uses user's subscription)."""

from __future__ import annotations

import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

from cuotian.config import Settings


@dataclass
class CodingResult:
    ok: bool
    agent: str
    project: str
    output: str


def resolve_project(project_name: str, cfg: Settings) -> Path | None:
    """Find a project folder strictly inside PROJECTS_DIR (blocks path traversal)."""
    name = (project_name or cfg.default_project or "").strip()
    if not name:
        return None

    root = Path(cfg.projects_dir).expanduser().resolve()
    if not root.is_dir():
        return None

    # Block path traversal (e.g. "../Windows")
    candidate = (root / name).resolve()
    if candidate.is_dir() and candidate != root and candidate.is_relative_to(root):
        return candidate

    # Case-insensitive / partial folder match inside PROJECTS_DIR
    lower = name.lower()
    for p in root.iterdir():
        if p.is_dir() and p.name.lower() == lower:
            return p.resolve()
    for p in root.iterdir():
        if p.is_dir() and lower in p.name.lower():
            return p.resolve()
    return None


def _find_cli(agent: str) -> str | None:
    agent = agent.lower().strip()
    if agent in ("claude", "claude_code", "claude-code"):
        return shutil.which("claude")
    if agent in ("codex", "openai-codex"):
        return shutil.which("codex")
    return None


def run_coding_agent(
    agent: str,
    project_path: Path,
    task: str,
    timeout: int = 300,
) -> CodingResult:
    """Run Claude Code CLI or Codex CLI non-interactively in `project_path`."""
    norm_agent = "codex" if "codex" in agent.lower() else "claude"
    exe = _find_cli(norm_agent)
    if not exe:
        install_hint = (
            "npm install -g @anthropic-ai/claude-code"
            if norm_agent == "claude"
            else "npm install -g @openai/codex"
        )
        return CodingResult(
            ok=False,
            agent=norm_agent,
            project=project_path.name,
            output=(
                f"Hindi naka-install ang `{norm_agent}` CLI sa PATH mo. "
                f"I-install muna gamit ang: `{install_hint}` tapos mag-sign in."
            ),
        )

    if norm_agent == "claude":
        cmd = [exe, "-p", task]
    else:
        cmd = [exe, "exec", task]

    try:
        proc = subprocess.run(
            cmd,
            cwd=str(project_path),
            capture_output=True,
            text=True,
            timeout=timeout,
            encoding="utf-8",
            errors="replace",
        )
    except subprocess.TimeoutExpired:
        return CodingResult(
            ok=False,
            agent=norm_agent,
            project=project_path.name,
            output=f"Nag-timeout ang {norm_agent} pagkatapos ng {timeout} segundo.",
        )
    except Exception as e:
        return CodingResult(
            ok=False,
            agent=norm_agent,
            project=project_path.name,
            output=f"Hindi mapatakbo ang {norm_agent}: {e}",
        )

    out = (proc.stdout or "").strip() or (proc.stderr or "").strip()
    if not out:
        out = "Tapos na (walang text output)."
    if len(out) > 2500:
        out = out[:2500] + "\n...(truncated)"

    return CodingResult(
        ok=(proc.returncode == 0),
        agent=norm_agent,
        project=project_path.name,
        output=out,
    )
