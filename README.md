# 🔵 Cuotian AI Assistant

**Your own floating 3D voice AI assistant for Windows**, inspired by J.A.R.V.I.S.  
Works **100% free** using free-tier AI providers with automatic fallback, and can delegate heavy coding tasks to **Claude Code** or **Codex CLI** if you have a coding subscription.

---

## ✨ Features
- 🔵 **Floating 3D Cyan Sun Orb**: always-on-top, 100% transparent OpenGL shader orb with live voice reactivity, color themes, and a glassy dark chat panel
- 🧠 **Multi-Provider Brain + Auto-Switch**: supports Google Gemini, Groq, OpenRouter, OpenAI, and Anthropic — automatically switches to the next provider if one hits its free-tier limit
- 🎤 **Voice STT & Cyber TTS + Sci-Fi SFX**: Groq `whisper-large-v3-turbo` (+ Gemini Audio fallback), hallucination filtering, free `edge-tts` neural voices with customizable `cyber` / `robot` / `off` DSP voice filter, and synthesized futuristic sound effects
- 👂 **3 Ways to Wake Cuotian**:
  - Say **"Hey Cuotian"** *(100% local `faster-whisper` — zero cloud API usage while waiting)*
  - **Double-clap (👏 👏)** near your mic
  - Press **`Alt+C`** from any app (global push-to-talk hotkey)
- ⚡ **Instant Vocal Shortcuts (Codewords)**: custom Tony Stark–style triggers in `shortcuts.json` (0ms AI latency, supports multi-step routines like *"activate mark 42"*, *"drop my needle"*, *"clip that"*)
- 🔒 **Speaker Lock + 👥 Guest Mode**: enroll your voice (supports both laptop built-in mic and headset!) so Cuotian ignores background voices — say **"guest mode"** to allow others, and **"solo mode"** (or **"focus mode"**) to lock back to your voice only
- 👁️ **On-Demand Screen Vision**: say *"tingnan mo 'tong error sa screen ko"* — only takes a screenshot when explicitly asked, analyzed via Gemini Vision
- 💾 **Long-Term Memory**: remembers your preferences, tech stack, and notes locally in `cuotian_memory.json` (gitignored)
- 🎛️ **PC Controls, Media, Reminders & System Tray**: open apps, search Google, control volume & Spotify/YouTube playback, check battery/RAM/disk, set spoken timers/reminders, hide to system tray, and optional **Start with Windows**
- 🛠️ **Claude Code / Codex Delegation**: pass coding tasks to your local `claude` or `codex` CLI with safety confirmation (the orb turns **orange** while working!)
- 🇵🇭 **Taglish / Tagalog / English** configurable personality

---

## 🚀 Setup Guide (Windows 10 / 11)

### Step 1: Install Python 3.12 and Git
Open **PowerShell** and run:
```powershell
winget install -e --id Python.Python.3.12 --override "/quiet InstallAllUsers=0 PrependPath=1 Include_launcher=1"
winget install -e --id Git.Git
```
> Restart your terminal (or VS Code) after installing.  
> If typing `python --version` opens the Microsoft Store, go to **Settings → Apps → Advanced app settings → App execution aliases** and turn **OFF** `python.exe` and `python3.exe`.

### Step 2: Clone and Run One-Command Setup
```powershell
git clone https://github.com/tiannzcris/cuotian-ai-assistant.git
cd cuotian-ai-assistant
.\setup
```
`.\setup` automatically creates `.venv`, installs all packages, generates your `.env` interactively (asking for your name, language, and free API keys), optionally creates the `Ctrl+Alt+N` Desktop shortcut, and launches Cuotian!

<details>
<summary>Manual setup (if you prefer step-by-step)</summary>

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
copy .env.example .env
notepad .env
```

</details>

### Step 3: Free API Keys (You only need ONE to start)
Adding two (e.g. **Gemini + Groq**) enables automatic fallback and ultra-fast Whisper voice transcription.

| Provider | Cost | Where to get a key |
|---|---|---|
| **Google Gemini** *(recommended)* | Free tier | https://aistudio.google.com/apikey |
| **Groq** *(fast + Whisper STT)* | Free tier | https://console.groq.com/keys |
| **OpenRouter** | Free models available | https://openrouter.ai/keys |
| **OpenAI** | Paid (pay-as-you-go) | https://platform.openai.com/api-keys |
| **Anthropic** | Paid (pay-as-you-go) | https://console.anthropic.com/ |

> **Note:** Free-tier limits and model names change over time. Use `/models groq` or `/models gemini` in `--cli` mode to check active models on your account.  
> **ChatGPT Plus / Claude Pro subscriptions do NOT include API keys** — to use them as Cuotian's brain (optional), install their official CLI and log in once:
> - **Claude Pro/Max**: `npm install -g @anthropic-ai/claude-code` → run `claude` to sign in → switch anytime with `/use claude_cli` or the chat dropdown.
> - **ChatGPT Plus/Pro**: `npm install -g @openai/codex` → run `codex` to sign in → switch anytime with `/use codex_cli` or the chat dropdown.
> - Switch back to free auto-switch anytime with `/auto`.

### Step 4: Run Cuotian
```powershell
# Launch the floating 3D orb + chat panel (no console window)
.\cuotian

# Or run in terminal text-chat mode
.\cuotian --cli
```
You can also **double-click `cuotian.bat`** in File Explorer.

#### Optional: Create a Desktop Shortcut with a Launch Hotkey (`Ctrl+Alt+N`)
Run once in PowerShell (adjust path if you cloned elsewhere):
```powershell
$root = (Get-Location).Path
$s = (New-Object -ComObject WScript.Shell).CreateShortcut("$env:USERPROFILE\Desktop\Cuotian.lnk")
$s.TargetPath = "$root\cuotian.bat"
$s.WorkingDirectory = $root
$s.Hotkey = "CTRL+ALT+N"
$s.Save()
```
Now you can launch Cuotian anytime from anywhere by pressing **`Ctrl + Alt + N`**.

---

## 🎮 How to Use Cuotian

### Orb & Tray Controls
- **Click the orb** → open / close the chat panel
- **Drag the orb** → move it anywhere on your screen (stays on top of VS Code, browsers, and apps)
- **Right-click the orb** → change color, enroll your voice, toggle Wake Word / Speaker Lock / Guest Mode / Start with Windows, hide to tray, or quit
- **On launch** → Cuotian greets you out loud and automatically starts listening right away

### Voice Commands You Can Try
| Category | Example Command |
|---|---|
| **Wake up** | *"Hey Cuotian"* (pronounced *"Koo-shan"*), **👏 👏 double-clap**, or press **`Alt+C`** |
| **Apps & Web** | *"Buksan mo ang Chrome / VS Code / Notepad / Calculator"*, *"I-search mo ang Python tips"* |
| **System & Media** | *"Lakasan ang volume"*, *"I-pause ang music"*, *"Kamusta ang battery at RAM ko?"* |
| **Reminders** | *"Paalala mo ako after 10 minutes, mag-break na"* |
| **Screen Vision** | *"Tingnan mo 'tong error sa screen ko"* *(only captures when asked)* |
| **Memory** | *"Tandaan mo, favorite stack ko ay Python at Next.js"*, *"Anong tanda mo sa akin?"* |
| **Guest / Solo Mode** | *"Guest mode"* (allow others) / *"Solo mode"* or *"Focus mode"* (your voice only) |
| **Coding Agent** | *"Ipasa mo kay Claude sa project na my-app, ayusin ang login bug"* → confirm with **"go / oo"** |
| **Free Coding** | *"Ikaw na lang gumawa ng simpleng Python script"* *(handled by Cuotian's free brain)* |

---

## ⚡ Customizing Vocal Shortcuts (`shortcuts.json`)
Edit [shortcuts.json](shortcuts.json) to add your own instant codewords (no restart required):
```json
[
  {
    "phrases": ["activate mark 42", "code mode"],
    "reply": "Activating Mark 42. Ready to code, boss!",
    "steps": [
      { "tool": "open_app", "args": { "name": "vscode" } },
      { "tool": "open_app", "args": { "name": "terminal" } }
    ]
  }
]
```
Default shortcuts included:
- **"clip that"** → saves a timestamped screenshot to `Pictures\Cuotian Clips\`
- **"drop my needle"** / **"hold my needle"** → play / pause Spotify or media
- **"activate mark 42"** / **"code mode"** → opens VS Code + Terminal
- **"stealth mode"** → mutes volume + locks PC

---

## 🔒 Speaker Lock (Multi-Mic Voiceprint)
1. Right-click the orb → **🎙️ Enroll My Voice (mic/headset)** and speak naturally for 3–5 seconds.
2. If you also use a headset, put it on and click **Enroll My Voice** again — Cuotian stores multiple mic profiles locally in `cuotian_voiceprint.json` so it recognizes you on both laptop mic and headset.
3. While **Speaker Lock** is ON, background voices are ignored. Say **"guest mode"** (or **"open mic"**) to allow others, and **"solo mode"** (or **"focus mode"** / **"voice lock"**) to switch back to your voice only (also auto-reverts after 5 minutes).

---

## ⚙️ Key Configuration (`.env`)
| Setting | Default | Description |
|---|---|---|
| `ASSISTANT_NAME` | `Cuotian` | Rename your assistant |
| `USER_TITLE` | `boss` | What the assistant calls you |
| `LANGUAGE` | `taglish` | `taglish`, `tagalog`, or `english` |
| `ORB_COLOR` | `#22d3ee` | Default orb color hex |
| `PROVIDER_ORDER` | `gemini,groq,...` | Auto-switch priority order |
| `STT_LANGUAGE` | `tl` | `tl` (Tagalog/Taglish), `en`, or `auto` |
| `TTS_VOICE` | `fil-PH-AngeloNeural` | Free Microsoft Neural Voice (`edge-tts`) |
| `TTS_EFFECT` | `cyber` | `cyber` (Jarvis vibe), `robot`, or `off` |
| `WAKE_WORD` | `hey cuotian` | Custom wake word phrase |
| `CLAP_WAKE` | `true` | Double-clap (👏 👏) to wake |
| `HOTKEY` | `alt+c` | Global push-to-talk hotkey |
| `PROJECTS_DIR` | *(parent folder)* | Folder where your coding projects live |
| `DEFAULT_CODING_AGENT` | `claude` | `claude` (Claude Code CLI) or `codex` (Codex CLI) |

### Terminal Mode Commands (`.\cuotian --cli`)
`/providers` · `/models <provider>` · `/use <provider>` · `/auto` · `/update` · `/reset` · `/exit`

---

## 🔄 Updating & Vulnerability Checks
- **In-app update notice**: Cuotian automatically checks GitHub on launch and alerts you in the chat panel & system tray when a newer version is available (or right-click the tray icon → **🔄 Check for Updates**).
- **One-command update**:
  ```powershell
  .\update
  ```
- **Scan packages for vulnerabilities**: see [SECURITY.md](SECURITY.md) (`pip-audit`).

---

## 🛠️ Troubleshooting
- **First launch takes ~10 seconds before wake word activates**: `faster-whisper` downloads the local `base` model (~140MB) once and caches it locally.
- **Model 404 error**: run `.\cuotian --cli` and type `/models groq` or `/models gemini` to see active model IDs, then update `GROQ_MODEL` / `GEMINI_MODEL` in `.env`.
- **Hotkey not registering**: another app may already use `Alt+C`. Change `HOTKEY=ctrl+alt+c` in `.env`.

---

## 🔐 Privacy & Security
- **Never commit** `.env`, `cuotian_memory.json`, or `cuotian_voiceprint.json` — all three are already blocked in `.gitignore`.
- Screen Vision **only** captures your screen when you explicitly ask.
- If you ever accidentally push an API key, revoke it immediately on the provider's dashboard.

## 📄 License
MIT
