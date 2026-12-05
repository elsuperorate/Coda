# Coda 🤖

> **Right-click any folder → your AI coding agent opens right there.**

No more `cd ~/some/long/path && claude` every time. Coda adds **Call Coda** to the right-click menu of every folder, and a small **C** icon to your system tray (Linux, Windows) or menu bar (macOS). One click, and Claude Code, Codex, Cursor Agent, Gemini CLI, OpenCode or Aider is working in that folder.

---

## Features at a Glance

| Feature | Description |
|---|---|
| **Right-click → Call Coda** | Opens your coding agent in any folder from the file manager (Linux with GNOME Files, and Windows) |
| **History** | C → History lists your recent folders; pick one and press Enter to continue where you left off (or choose *New conversation*) |
| **Ctrl+Alt+C** | Opens Coda's window on your folders from anywhere: type to filter, ↑↓, Enter (Linux with GNOME, and Windows) |
| **Continue the last conversation** | Opening a recent folder continues your agent's last conversation there (`claude --continue`, `codex resume --last`, …) |
| **`coda` command** | Type `coda` in any terminal to start a session in that folder |
| **Your agent, your login** | Claude Code, Codex, Cursor Agent, Gemini CLI, OpenCode or Aider: switch from the tray in one click |
| **Folder agents** | Give a folder its own agent: e.g. OpenCode with a local Ollama model for one project, Claude Code for the rest |
| **Installs missing agents** | If a folder's agent isn't installed, Coda shows the command and installs it on Enter |
| **Session fill level** | The C icon fills green → yellow → red as coding sessions open (up to 10) |
| **Sessions started elsewhere** | Agents you opened in a normal terminal can join Coda when it starts, so every session is in one place (Linux, macOS) |
| **Quit without losing work** | Quitting Coda asks whether to keep your sessions running or close them |
| **Fully offline option** | OpenCode (or Aider) with a local Ollama model: nothing leaves your machine |
| **Clean install & uninstall** | One command installs, `coda update` updates, `coda uninstall` removes every trace |
| **System look** | Coda's windows use your desktop's own colours, font and light/dark mode |
| **Privacy** | Coda collects nothing: no accounts, no analytics, no servers |

---

## Screenshots

![Right-click → Call Coda in the file manager](Call%20Coda.png)

![Coda's window: pinned and recent folders, each with its agent](Coda%20window.png)

![Agent tab: default agent and folder agents](Folder%20agents.png)

---

## Coding agents

**Call Coda opens the coding agent you already use.** Pick the default in C → *Coding Agent* or in Coda's window → **Agent**. Under *Folder agents* you can give single folders their own agent (subfolders included): say OpenCode with your local Ollama for one project and Claude Code everywhere else.

| Agent | Notes |
|---|---|
| [Claude Code](https://claude.com/claude-code) | uses its own login |
| [Codex CLI](https://github.com/openai/codex) | uses its own login |
| [Cursor Agent](https://cursor.com/cli) | uses its own login |
| [Gemini CLI](https://github.com/google-gemini/gemini-cli) | uses its own login |
| [OpenCode](https://opencode.ai) | uses its own settings; **the best choice for local Ollama models**: it works agentically (reads, edits, runs commands) and calls tools reliably |
| [Aider](https://aider.chat) | simpler; works with local Ollama models or a Gemini / Claude / OpenAI key, set in Coda |

Coda never touches your agent's login: it just opens the agent, as published by its maker, in the folder you chose.

If the agent a folder needs isn't installed, Coda shows the install command and offers to run it right there. Aider goes into Coda's own Python environment.

Start a session in four ways:

- **Right-click any folder → Call Coda** in your file manager *(Linux and Windows; see the notes below)*
- **Ctrl+Alt+C** anywhere → your pinned and recent folders (or **C → Launch Coda**)
- **C → History → a folder** in the tray → a small window: **Continue** (Enter) or **New conversation**
- From the terminal:

```bash
cd ~/my-project
coda        # new conversation
coda -c     # continue the last conversation in this folder
```

### Coda's window (Ctrl+Alt+C)

One window with three tabs: **Folders** (opens first), **Agent** and **General**. C → Launch Coda and C → Preferences open it too.

On **Folders**:

| Key | Does |
|---|---|
| type | filter the list |
| ↑ ↓ | move |
| **Enter** | continue the agent's last conversation in that folder |
| **Ctrl+Enter** | start a new conversation there |
| Ctrl+1 … 9 | continue in folder 1 … 9 |
| **☆ / ★** (click) or **Ctrl+P** | pin / unpin: pinned folders stay at the top |
| right-click | continue, new, pin, or pick an agent for that folder |
| Delete | remove from the list |
| Ctrl+O | browse for another folder |
| Esc | close |

If there is nothing to continue yet, Coda starts a new conversation. The shortcut can be turned off under **General**. On macOS use **C → Launch Coda** (no global shortcut yet).

| Agent | "Continue" runs |
|---|---|
| Claude Code | `claude --continue` |
| Codex CLI | `codex resume --last` |
| Cursor Agent | `cursor-agent resume` |
| Gemini CLI | `gemini --resume latest` |
| OpenCode | `opencode --continue` |
| Aider | `aider --restore-chat-history` |

> **Windows 11 note:** Call Coda is in the classic right-click menu: right-click a folder → **Show more options** → **Call Coda** (or Shift + right-click). The short Windows 11 menu only shows apps with a signed app package.
>
> **macOS note:** Finder doesn't let apps add right-click actions without a signed App Extension, so on macOS use **C → Launch Coda** from the menu bar or the `coda` command.

### With a local model (OpenCode)

For a model running on your own computer or home server with [Ollama](https://ollama.com), pick **OpenCode**: it works like Claude Code (reads files, edits, runs commands) and handles tool calls much better than Aider. Install it with `coda install opencode`, then tell OpenCode where your Ollama runs in `~/.config/opencode/opencode.json`:

```json
{
  "$schema": "https://opencode.ai/config.json",
  "model": "ollama/qwen3:8b",
  "provider": {
    "ollama": {
      "npm": "@ai-sdk/openai-compatible",
      "name": "Ollama",
      "options": { "baseURL": "http://localhost:11434/v1" },
      "models": { "qwen3:8b": { "name": "Qwen3 8B", "tool_call": true } }
    }
  }
}
```

Use your server's address instead of `localhost` if Ollama runs on another machine. Agentic work needs a model that supports tool calls and a large context (32k or more); Ollama's default context is small, so raise `num_ctx` or use a model variant with a bigger one. More: [opencode.ai/docs/providers](https://opencode.ai/docs/providers).

### With Aider

When Aider is your agent (or a folder's agent), pick its AI in Coda's window → **Agent → Aider settings** (or **C → Aider Model** when Aider is the default):

| Provider | Free tier | Notes |
|---|---|---|
| Ollama (local) | ✓ free forever | Private: runs on your machine or your own server |
| Gemini | ✓ free tier | Key at [aistudio.google.com](https://aistudio.google.com/apikey) |
| Claude | paid | Key at [console.anthropic.com](https://console.anthropic.com/settings/keys) |
| OpenAI | paid | Key at [platform.openai.com](https://platform.openai.com/api-keys) |

Every change Aider makes is committed to git; `/undo` rolls back the last one. Other useful commands: `/add .`, `/diff`, `/ask`, `/exit`.

---

## Requirements

- **Linux:** Debian/Ubuntu based (tested on Zorin OS and Ubuntu); the right-click menu and Ctrl+Alt+C need GNOME (Files / Nautilus)
- **macOS:** Ventura or later, with [Homebrew](https://brew.sh). macOS support is new and not yet tested on a real Mac: please [report problems](https://github.com/sebamuhr/Coda/issues)
- **Windows:** 10 or 11 (tested on Windows 11; the installer sets up Python with winget if it is missing)
- Python 3.10+
- A coding agent (Claude Code, Codex, Cursor Agent, Gemini CLI, OpenCode or Aider). Coda can install it for you: `coda install <agent>`

---

## Install

```bash
bash <(curl -fsSL https://raw.githubusercontent.com/sebamuhr/Coda/main/install.sh)
```

**Windows** (in PowerShell; no administrator rights needed):

```powershell
irm https://raw.githubusercontent.com/sebamuhr/Coda/main/install.ps1 | iex
```

The installer asks which coding agent to open. It is **safe to run again**: it updates in place, keeps your settings, and removes any old duplicate copies of Coda it finds.

Useful options: `--yes` (no questions), `--engine claude`, `--reconfigure`, `--no-autostart`. Run with `--help` for the full list. On Windows: `-Yes`, `-Engine claude`, `-NoAutostart`, passed like this:

```powershell
& ([scriptblock]::Create((irm https://raw.githubusercontent.com/sebamuhr/Coda/main/install.ps1))) -Engine claude
```

**From source (developers):**

```bash
git clone https://github.com/sebamuhr/Coda.git
cd Coda && ./install.sh
```

Coda then runs straight from your checkout, so your edits take effect on the next restart.

### Where Coda keeps things

| Path | What |
|---|---|
| `~/.local/share/coda/` | the app, its Python environment and (if used) Aider |
| `~/.config/coda/` | your settings (only readable by you) |
| `~/.local/bin/coda` | the `coda` command |
| `~/.config/autostart/coda.desktop`, `~/.local/share/applications/coda.desktop` | start on login, app menu entry (Linux) |
| `~/Library/LaunchAgents/com.coda.plist`, `~/Applications/Coda.app` | the same on macOS |
| `%LOCALAPPDATA%\Coda` (app, Python environment, `coda.cmd`), `%APPDATA%\Coda` (settings) | Windows; plus the right-click entry, start on login and the `coda` PATH entry in your user registry, and a Start menu shortcut |

Nothing is written to your shell config, and API keys are never placed on a command line.

### Commands

```bash
coda                 # coding session in the current folder
coda -c              # continue the last conversation in this folder
coda open ~/project  # coding session in a new terminal window
coda launch          # Coda's window on Folders (same as Ctrl+Alt+C)
coda install opencode  # install a coding agent (claude, codex, cursor-agent, gemini, opencode, aider)
coda doctor          # check the install, find leftovers or duplicate copies
coda update          # update to the latest version
coda uninstall       # remove Coda completely
```

### Update

**C → Preferences → General → Update Coda**, or `coda update`.

### Uninstall

**C → Preferences → General → Uninstall Coda**, or `coda uninstall`. This removes the app, settings, launchers and the `coda` command. A git checkout of the source is never deleted.

If Coda is broken or half-removed:

```bash
bash <(curl -fsSL https://raw.githubusercontent.com/sebamuhr/Coda/main/uninstall.sh)
```

On Windows: `irm https://raw.githubusercontent.com/sebamuhr/Coda/main/uninstall.ps1 | iex`

---

## Use Coda from your AI agent (skill)

Coda also ships as an agent skill (`skill/SKILL.md`; build the zip with `./make-skill.sh`). Ask Claude Code, Codex or Cursor to "set up Call Coda" and it installs Coda, sets the right agent and fixes the right-click menu if it ever goes missing.

---

## How it all fits together

```
Your desktop
│
├── System tray  (C icon)
│   ├── Launch Coda  ──────────────► Coda's window on Folders (also Ctrl+Alt+C)
│   ├── History ▸  ────────────────► recent folders → Continue or New conversation
│   ├── Coding Agent  ─────────────► Claude Code, Codex, Cursor, Gemini, OpenCode or Aider
│   ├── Preferences  ──────────────► Coda's window: Folders · Agent · General
│   └── Quit  ─────────────────────► closes everything cleanly
│
├── File manager right-click  (Linux, Windows)
│   └── Call Coda  ────────────────► coding terminal in that folder
│
└── Terminal
    └── coda  ─────────────────────► coding session in current folder
```

---

## Tips

- On Linux, **Call Coda** only appears in the right-click menu while Coda is running; quit from the tray and it disappears (on Windows it is always there)
- The **fill level** on the C icon shows how many coding sessions are open
- **Quit** asks before touching your sessions: *Keep open* leaves them running (Coda counts them again on its next start), *Close sessions* ends them
- Something odd? Run `coda doctor`: it shows what is installed where and how to fix leftovers

---

## The Story

I'm a no-code developer. I started with Cursor AI and loved it, but I got tired of opening a terminal, typing the long path to a project and starting the agent, every single time. So I made the folder itself the button: right-click, Call Coda, and the agent is there.

Nothing fancy. Just works.

---

## Contributing

Pull requests welcome! Ideas:

- Support for other file managers (Dolphin, Thunar)
- A signed package so Call Coda shows in the short Windows 11 menu
- A Finder extension for macOS

---

## Support Coda

Coda is made by one person and stays free of ads and tracking. It is free to try: after 14 days, a small window asks once a week whether you'd like to support it.

**[Get Coda on Agensi](https://agensi.io/skills/coda-call-your-favorite-ai-coding-agent-from-any-folder)**: installs in one step through your AI agent, supports its developer, and turns the reminder off for good (your settings are kept). Thank you!

---

## License, terms and privacy

The code is MIT-licensed (see [LICENSE](LICENSE)).

Using Coda means you accept the [Terms of Use](TERMS.md). In short: Coda is a tool, you are responsible for how you use it and for what your AI agents do, and it comes with no warranty. Coda collects no data at all; see the [Privacy Policy](PRIVACY.md).

---

*Built with frustration, coffee, and a lot of help from Claude* ☕
