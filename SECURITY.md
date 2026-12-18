# Security Policy

## Supported Versions
Only the latest version on the `main` branch receives security fixes and updates.

| Version | Supported |
|---|---|
| `2.1.x` (latest) | ✅ Yes |
| `< 2.1.0` | ❌ Please run `.\update` |

## Built-In Security Safeguards
- **Secrets stay local**: `.env`, `cuotian_memory.json`, and `cuotian_voiceprint.json` are excluded in `.gitignore` and never committed.
- **App allowlist**: `open_app` only launches known applications defined in `APP_MAP` (`cuotian/tools/pc.py`) to prevent arbitrary file or script execution.
- **URL validation**: `open_url` only allows valid `http://` and `https://` URLs.
- **Project sandbox**: coding agent delegation (`claude` / `codex` CLI) only resolves folders strictly inside `PROJECTS_DIR` (blocks `..` path traversal) and asks for user confirmation (`CODING_CONFIRM=true`) before running.
- **On-demand Screen Vision**: screenshots are **never** taken in the background — only when you explicitly ask Cuotian to inspect your screen.
- **Memory sanitization**: `<action>` tags are stripped from saved memories to guard against stored prompt injection.

## Checking for Updates & Package Vulnerabilities
1. **Automatic in-app check**: Cuotian automatically checks GitHub on launch and notifies you in the chat panel and system tray when a newer version is available. You can also right-click the tray icon → **🔄 Check for Updates**, or run `/update` in `.\cuotian --cli`.
2. **One-command update**: run `.\update` to pull the latest version and update dependencies.
3. **Dependency CVE audit**: install `pip-audit` once and run it (or run `.\update`, which runs it automatically if installed):
   ```powershell
   .\.venv\Scripts\python.exe -m pip install pip-audit
   .\.venv\Scripts\python.exe -m pip_audit
   ```

## Reporting a Vulnerability
If you find a security issue in Cuotian AI Assistant:
1. **Do not** post sensitive exploit details in a public issue if it exposes active users.
2. Open a private GitHub Security Advisory on the repository (**Security → Advisories → Report a vulnerability**) or contact the repository owner directly.
3. Include steps to reproduce and the affected file(s). We will review and release a patch as quickly as possible.
