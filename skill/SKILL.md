---
name: coda
description: Installs and manages Coda (Linux, Windows, macOS), which adds "Call Coda" to the right-click menu of every folder so the user's coding agent (Claude Code, Codex, Cursor Agent, Gemini CLI, OpenCode or Aider) opens there in one click. Also a tray icon with folder history (continue the last conversation in one click), a Ctrl+Alt+C folder window with pinning, per-folder agents (e.g. a local Ollama model for one project, Claude for the rest) and a `coda` terminal command. Use when the user wants to open their coding agent from the file manager or a folder, continue earlier conversations, give folders different agents, set up or fix the right-click menu, or update or uninstall Coda.
---

# Coda

Coda lets the user right-click a folder in Files and choose **Call Coda**. A terminal opens there running their coding agent. This replaces typing `cd /long/path && claude` every time. Coda also has a tray icon (C) and a `coda` command that does the same from a terminal.

Everything runs on the user's own computer. Coda doesn't collect data and doesn't touch the agent's login: it only opens the agent in a folder.

The app's files are in `app/`, next to this file.

## Is Coda installed?

Run `coda doctor`.

- **Command not found:** Coda is not installed. Follow "Install" below.
- **It lists problems** (duplicates, leftovers): run `coda integrate`.
- **`agent … NOT FOUND`:** the chosen coding agent isn't installed. Tell the user, or switch agents (see "Switching the agent").

## Install

Ask the user which coding agent Call Coda should open. Suggest the one you're running in: `claude`, `codex`, `cursor-agent`, `gemini` or `opencode`. For local Ollama models, recommend `opencode`.

The installer needs every file in `app/` side by side. Write all of them, exactly as shipped and with the same names, into one new temporary folder (for example `/tmp/coda-setup`, or `%TEMP%\coda-setup` on Windows). Then run the installer from that folder:

```bash
bash /tmp/coda-setup/install.sh --yes --engine claude
```

On **Windows** (PowerShell; no administrator rights needed):

```powershell
powershell -ExecutionPolicy Bypass -File "$env:TEMP\coda-setup\install.ps1" -Yes -Engine claude
```

The installer copies Coda into the user's own folders (`~/.local/share/coda`, or `%LOCALAPPDATA%\Coda`), so delete the temporary folder afterwards.

- `--yes` asks nothing.
- The installer needs `sudo apt-get` for a few system packages on Ubuntu/Debian. If you can't enter a password, add `--skip-system` and tell the user to run `sudo apt install python3-venv python3-tk python3-nautilus gir1.2-ayatanaappindicator3-0.1`.
- Running it again is safe: it updates in place, keeps settings and removes old duplicate copies.
- Supports Linux (GNOME Files for the right-click menu), Windows 10/11 (Explorer right-click; on Windows 11 under "Show more options") and macOS (menu bar icon plus the `coda` command; Finder has no right-click entry).
- On Windows the `coda` command works in terminals opened after the install.

After installing, tell the user:
- Right-click any folder in Files → **Call Coda**. The menu item only appears while the C icon is in the tray.
- **Ctrl+Alt+C** (Linux with GNOME, Windows) opens Coda's window on Folders (pinned ★ and recent folders): Enter continues the last conversation there, Ctrl+Enter starts a new one, clicking ☆ pins a folder to the top. The window's Agent tab sets the default agent and per-folder agents.
- `coda` in any terminal starts a session in that folder; `coda -c` continues the last conversation.
- C icon → **Coding Agent** switches which agent opens.

## Switching the agent

The user can switch in the tray (C icon → *Coding Agent*) or in Coda's window (`coda prefs`, *Agent* tab). The same tab has *Folder agents*: a folder (and its subfolders) can open with its own agent, e.g. OpenCode with a local Ollama model for one project. For one session only:

```bash
coda code --engine codex /path/to/folder
```

## Commands

| Command | What it does |
|---|---|
| `coda` / `coda code [folder]` | start a session with the agent in this terminal |
| `coda -c` | continue the agent's last conversation in this folder |
| `coda install <agent>` | install a coding agent (claude, codex, cursor-agent, gemini, opencode, aider; aider goes into Coda's own environment) |
| `coda launch` | the pinned/recent folder list (same as Ctrl+Alt+C) |
| `coda open <folder>` | open a new terminal window with the agent in that folder |
| `coda tray` / `coda prefs` | start the tray icon / Coda's window |
| `coda doctor` | show what is installed where and find problems |
| `coda integrate` | recreate the right-click menu, launcher and autostart |
| `coda update` | update Coda |
| `coda uninstall` | remove Coda completely (asks first; add `--yes` to skip the questions, `--keep-config` to keep settings) |

## Troubleshooting

- **No "Call Coda" in the right-click menu:**
  - Is the C icon in the tray? If not, run `coda tray`.
  - Run `coda integrate`, which reinstalls the menu entry and restarts Files.
  - On Ubuntu the `python3-nautilus` package must be installed.
  - On Windows 11 it is under right-click → **Show more options**. On Windows, Call Coda works even when the tray icon isn't running.
- **Ctrl+Alt+C does nothing:** check Coda's window → General → Shortcut, then run `coda integrate` (Linux: needs GNOME; Windows: the C icon must be running).
- **A terminal opens and says the agent isn't installed:** it offers to install it (Enter); or run `coda install <agent>`, or pick another agent in Coda's window → Agent.
- **OpenCode can't reach the local model:** its Ollama server and models are set in `~/.config/opencode/opencode.json` (provider with `baseURL` `http://<host>:11434/v1`, models with `"tool_call": true`). See https://opencode.ai/docs/providers.
- **Aider says an API key is missing:** the user adds it in Coda's window → Agent → Aider settings. Never ask for keys in chat.

## Terms

Coda's [Terms of Use](app/TERMS.md) and [Privacy Policy](app/PRIVACY.md) are in `app/`. If the user asks about them, point them there. In short: Coda collects no data, and the user is responsible for how they use their agents.
