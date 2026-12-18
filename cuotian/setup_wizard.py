"""Interactive one-command setup wizard for Cuotian AI Assistant."""

from __future__ import annotations

import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ENV_EXAMPLE = ROOT / ".env.example"
ENV_FILE = ROOT / ".env"


def _set_env_value(content: str, key: str, value: str) -> str:
    pattern = re.compile(rf"^{re.escape(key)}=.*$", re.MULTILINE)
    line = f"{key}={value}"
    if pattern.search(content):
        return pattern.sub(lambda _: line, content, count=1)
    return content.rstrip() + "\n" + line + "\n"


def _ask(prompt: str, default: str = "") -> str:
    suffix = f" [{default}]" if default else ""
    try:
        ans = input(f"  {prompt}{suffix}: ").strip()
    except (EOFError, KeyboardInterrupt):
        print("\nSetup cancelled.")
        sys.exit(0)
    return ans if ans else default


def _create_desktop_shortcut() -> None:
    bat = ROOT / "cuotian.bat"
    ps = (
        '$s = (New-Object -ComObject WScript.Shell).CreateShortcut("$env:USERPROFILE\\Desktop\\Cuotian.lnk"); '
        f'$s.TargetPath = "{bat}"; '
        f'$s.WorkingDirectory = "{ROOT}"; '
        '$s.Hotkey = "CTRL+ALT+N"; '
        "$s.Save()"
    )
    subprocess.run(["powershell", "-NoProfile", "-Command", ps], check=False)


def main() -> None:
    print("\n============================================================")
    print("   CUOTIAN AI ASSISTANT - Interactive Setup Wizard")
    print("============================================================\n")

    if not ENV_EXAMPLE.exists():
        print("Error: .env.example not found.")
        sys.exit(1)

    if ENV_FILE.exists():
        overwrite = _ask(".env already exists. Reconfigure settings? (y/N)", "n").lower()
        if overwrite not in ("y", "yes"):
            print("\n  Keeping your existing .env file.")
            _finish()
            return
        content = ENV_FILE.read_text(encoding="utf-8")
    else:
        shutil.copyfile(ENV_EXAMPLE, ENV_FILE)
        content = ENV_FILE.read_text(encoding="utf-8")
        print("  Created .env from .env.example!\n")

    print("1) Assistant Identity")
    name = _ask("Assistant name", "Cuotian")
    title = _ask("What should it call you?", "boss")
    lang = _ask("Language (taglish / tagalog / english)", "taglish").lower()
    wake = _ask("Wake word", f"hey {name.lower()}")

    content = _set_env_value(content, "ASSISTANT_NAME", name)
    content = _set_env_value(content, "USER_TITLE", title)
    content = _set_env_value(content, "LANGUAGE", lang)
    content = _set_env_value(content, "WAKE_WORD", wake)

    print("\n2) Free AI API Keys (you only need ONE to start; press Enter to skip)")
    print("   - Google Gemini (FREE): https://aistudio.google.com/apikey")
    gemini_key = _ask("GEMINI_API_KEY (paste key or Enter to skip)")
    if gemini_key:
        content = _set_env_value(content, "GEMINI_API_KEY", gemini_key)

    print("   - Groq (FREE, fast + Whisper voice): https://console.groq.com/keys")
    groq_key = _ask("GROQ_API_KEY (paste key or Enter to skip)")
    if groq_key:
        content = _set_env_value(content, "GROQ_API_KEY", groq_key)

    ENV_FILE.write_text(content, encoding="utf-8")
    print("\n  Saved configuration to .env! (Never share or commit .env)")

    print("\n3) Optional Desktop Shortcut")
    mk_sc = _ask("Create Desktop shortcut with Ctrl+Alt+N launch hotkey? (Y/n)", "y").lower()
    if mk_sc in ("y", "yes"):
        _create_desktop_shortcut()
        print("  Desktop shortcut created! Press Ctrl+Alt+N anytime to launch.")

    _finish()


def _finish() -> None:
    print("\n============================================================")
    print("   Setup complete! Run '.\\cuotian' anytime to launch.")
    print("============================================================\n")
    launch = _ask("Launch Cuotian now? (Y/n)", "y").lower()
    if launch in ("y", "yes"):
        subprocess.Popen(["cmd", "/c", str(ROOT / "cuotian.bat")], cwd=str(ROOT))


if __name__ == "__main__":
    main()
