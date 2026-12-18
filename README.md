# 🔵 Cuotian

**Your own voice AI assistant for Windows**, inspired by J.A.R.V.I.S. Free to use with free-tier AI providers, and it can get even smarter if you have paid plans.

> Status: **v2.0.0** — Floating 3D sun orb, voice STT/TTS + cyber filter & sci-fi SFX, local `"Hey Cuotian"` wake word, global hotkey (`Alt+C`), on-demand Screen Vision, long-term memory, PC/media controls, reminders, system tray + Start with Windows, and Claude Code / Codex CLI delegation.

## ✨ Features
- 🔵 **Floating 3D Cyan Sun Orb**: always-on-top, 100% transparent OpenGL shader orb with live voice reactivity + glassy dark chat panel
- 🧠 **Multi-provider brain** with Gemini, Groq, OpenRouter, OpenAI, and Anthropic + **automatic fallback**
- 🎤 **Voice STT & Cyber TTS + Sci-Fi SFX**: Groq `whisper-large-v3-turbo` (+ Gemini Audio fallback), free `edge-tts` with cyber/robot DSP voice filter, and synthesized futuristic sound effects
- 👂 **Hands-free local Wake Word + Global Hotkey**: say *"Hey Cuotian"* (adaptive mic sensitivity, 100% local `faster-whisper`) or press **`Alt+C`** from anywhere
- 👁️ **On-Demand Screen Vision**: say *"tingnan mo 'tong error sa screen ko"* — only captures when explicitly asked, analyzed via Gemini Vision
- 💾 **Long-Term Memory**: remembers your preferences, stack, and notes locally in `cuotian_memory.json` (gitignored)
- 🎛️ **PC Controls, Media, Reminders & System Tray**: volume, Spotify/YouTube play/pause/skip, battery/RAM/disk status, spoken timers/reminders, Windows tray icon, and optional **Start with Windows**
- 🛠️ **Coding Agent Delegation**: pass heavy coding tasks to **Claude Code** or **Codex CLI** (with safety confirmation)
- 🆓 **Works 100% free** with free-tier providers. No subscription needed.
- 🇵🇭 **Taglish personality** (configurable: Taglish / Tagalog / English)
- 🔑 **Bring your own keys**: your keys stay on your PC in `.env`

## 🗺️ Roadmap
- [x] Phase 1: Multi-provider brain + terminal chat
- [x] Phase 2: Floating 3D "cyan sun" orb + chat panel (always on top)
- [x] Phase 3: Voice (speech-to-text + text-to-speech + cyber voice effect)
- [x] Phase 4: "Hey Cuotian" hands-free local wake word
- [x] Phase 5: PC tools + delegate coding tasks to Claude Code / Codex CLI

## 🚀 Setup (Windows)

### 1. Install Python 3.12 and Git
```powershell
winget install -e --id Python.Python.3.12 --override "/quiet InstallAllUsers=0 PrependPath=1 Include_launcher=1"
winget install -e --id Git.Git
```
Restart your terminal (or VS Code) afterwards.

### 2. Clone and install
```powershell
git clone https://github.com/tiannzcris/cuotian-ai-assistant.git
cd cuotian-ai-assistant
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```
> If PowerShell blocks `Activate.ps1`, run once:
> `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`

### 3. Add your API key(s)
```powershell
copy .env.example .env
notepad .env
```
You only need **one** key to start. More keys give you more fallback options.

| Provider | Cost | Get a key |
|---|---|---|
| Google Gemini | Free tier | https://aistudio.google.com/apikey |
| Groq | Free tier | https://console.groq.com/keys |
| OpenRouter | Free models available | https://openrouter.ai/keys |
| OpenAI | Paid (pay-as-you-go) | https://platform.openai.com/api-keys |
| Anthropic | Paid (pay-as-you-go) | https://console.anthropic.com/ |

> Free-tier limits change over time. Check each provider's pricing page.
> **ChatGPT Plus / Claude Pro subscriptions do NOT include API keys.**

### 4. Run
```powershell
# Launch the floating 3D orb + chat panel (no terminal window!)
.\cuotian

# Or run in terminal chat mode
.\cuotian --cli
```
You can also **double-click `cuotian.bat`** in File Explorer to launch the floating orb directly.
- **Click** the orb to open/close the chat panel
- **Drag** the orb anywhere on your screen
- **Right-click** the orb to change color or quit

## 💬 Chat commands
| Command | Description |
|---|---|
| `/providers` | Show providers and their status |
| `/use groq` | Use only one provider |
| `/auto` | Back to auto-switch |
| `/reset` | Forget the conversation |
| `/exit` | Quit |

## ⚙️ Configuration (`.env`)
| Setting | Example | Description |
|---|---|---|
| `ASSISTANT_NAME` | `Cuotian` | Rename your assistant |
| `USER_TITLE` | `boss` | What the assistant calls you |
| `LANGUAGE` | `taglish` | `taglish`, `tagalog`, or `english` |
| `PROVIDER_ORDER` | `gemini,groq,openrouter` | Auto-switch order |
| `*_MODEL` | `gemini-3.5-flash-lite` | Model per provider |

## 🔒 Security
- **Never commit your `.env` file.** It is already in `.gitignore`.
- If you accidentally push a key, **revoke it immediately** on the provider's website.

## 📄 License
MIT
