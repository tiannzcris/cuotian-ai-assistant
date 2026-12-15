# 🔵 Naitou

**Your own voice AI assistant for Windows**, inspired by J.A.R.V.I.S. Free to use with free-tier AI providers, and it can get even smarter if you have paid plans.

> Status: **v1.0.0** — All 5 phases complete! Floating 3D sun orb, voice STT/TTS, local `"Hey Naitou"` wake word, PC tools, and Claude Code / Codex CLI delegation.

## ✨ Features
- 🔵 **Floating 3D Cyan Sun Orb**: always-on-top, 100% transparent OpenGL shader orb with live voice reactivity + glassy dark chat panel
- 🧠 **Multi-provider brain** with Gemini, Groq, OpenRouter, OpenAI, and Anthropic
- 🔁 **Auto-switch**: if one provider hits its free limit or fails, Naitou moves to the next one
- 🎤 **Voice STT & Cyber TTS**: Groq `whisper-large-v3-turbo` (+ Gemini Audio fallback) & free `edge-tts` with customizable cyber/robot voice filter
- 👂 **Hands-free local Wake Word**: say *"Hey Naitou"* anytime (100% local via `faster-whisper`, zero cloud API usage while waiting)
- 🛠️ **PC Tools & Coding Agent Delegation**: open apps, search Google, check time/projects, or delegate coding tasks to **Claude Code** / **Codex CLI** (with safety confirmation)
- 🆓 **Works 100% free** with free-tier providers. No subscription needed — optional Claude/Codex CLI for heavy coding tasks.
- 🇵🇭 **Taglish personality** (configurable: Taglish / Tagalog / English)
- 🔑 **Bring your own keys**: your keys stay on your PC in `.env`

## 🗺️ Roadmap
- [x] Phase 1: Multi-provider brain + terminal chat
- [x] Phase 2: Floating 3D "cyan sun" orb + chat panel (always on top)
- [x] Phase 3: Voice (speech-to-text + text-to-speech + cyber voice effect)
- [x] Phase 4: "Hey Naitou" hands-free local wake word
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
git clone https://github.com/tiannzcris/naitou.git
cd naitou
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
.\naitou

# Or run in terminal chat mode
.\naitou --cli
```
You can also **double-click `naitou.bat`** in File Explorer to launch the floating orb directly.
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
| `ASSISTANT_NAME` | `Naitou` | Rename your assistant |
| `USER_TITLE` | `boss` | What the assistant calls you |
| `LANGUAGE` | `taglish` | `taglish`, `tagalog`, or `english` |
| `PROVIDER_ORDER` | `gemini,groq,openrouter` | Auto-switch order |
| `*_MODEL` | `gemini-3.5-flash-lite` | Model per provider |

## 🔒 Security
- **Never commit your `.env` file.** It is already in `.gitignore`.
- If you accidentally push a key, **revoke it immediately** on the provider's website.

## 📄 License
MIT
