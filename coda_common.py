"""Shared paths, config and helpers for every part of Coda.

Everything that needs to know *where* Coda lives, *how* it is configured or
*how* to start a coding session goes through this module, so the tray, the
Preferences window, the right-click extension, the installer and the
uninstaller can never disagree with each other again.
"""
import json
import os
import platform
import shutil
import subprocess
import time
import tempfile


# ── A clean start for every agent ─────────────────────────────────────
# If Coda (the tray, or `coda`) was started from inside a Claude Code
# session, it inherits that session's variables, and every agent opened
# later believes it is a sub-session: Claude Code then stops saving
# conversations, so "Continue" finds nothing. Drop them here: every part
# of Coda imports this module first, so nothing it starts inherits them.
# User settings such as CLAUDE_CODE_USE_BEDROCK are kept.
_SESSION_VARS = ('CLAUDECODE', 'CLAUDE_PID', 'CLAUDE_EFFORT')
_SESSION_PREFIXES = ('CLAUDE_CODE_SESSION', 'CLAUDE_CODE_CHILD', 'CLAUDE_CODE_MESSAGING',
                     'CLAUDE_CODE_ENTRYPOINT', 'CLAUDE_CODE_EXECPATH', 'CLAUDE_CODE_SSE_PORT')
for _k in list(os.environ):
    if _k in _SESSION_VARS or _k.startswith(_SESSION_PREFIXES):
        os.environ.pop(_k, None)

VERSION  = '2.6.7'
REPO     = 'sebamuhr/Coda'
PLATFORM = platform.system()          # 'Linux', 'Darwin' or 'Windows'
WINDOWS  = PLATFORM == 'Windows'
HOME     = os.path.expanduser('~')

# ── Paths ─────────────────────────────────────────────────────────────
# Code     : wherever coda.py lives (a managed copy in DATA_DIR/app, or a
#            git checkout for developers).
# Config   : settings — the user's data.
# Data     : everything the installer creates (venvs, managed app copy).
# Runtime  : lock + session markers; per-user and wiped on reboot.
CODE_DIR    = os.path.dirname(os.path.abspath(__file__))
if WINDOWS:
    # %APPDATA%\Coda for settings, %LOCALAPPDATA%\Coda for everything else.
    _appdata = os.environ.get('APPDATA') or os.path.join(HOME, 'AppData', 'Roaming')
    _local   = os.environ.get('LOCALAPPDATA') or os.path.join(HOME, 'AppData', 'Local')
    CONFIG_DIR = os.path.join(_appdata, 'Coda')
    DATA_DIR   = os.path.join(_local, 'Coda')
    BIN_DIR    = os.path.join(DATA_DIR, 'bin')
    BIN_LAUNCHER = os.path.join(BIN_DIR, 'coda.cmd')
    RUNTIME_DIR = os.path.join(tempfile.gettempdir(), 'coda')   # %TEMP% is per user
else:
    CONFIG_DIR = os.path.join(os.environ.get('XDG_CONFIG_HOME') or os.path.join(HOME, '.config'), 'coda')
    DATA_DIR   = os.path.join(os.environ.get('XDG_DATA_HOME') or os.path.join(HOME, '.local', 'share'), 'coda')
    BIN_DIR    = os.path.join(HOME, '.local', 'bin')
    BIN_LAUNCHER = os.path.join(BIN_DIR, 'coda')
    _rt = os.environ.get('XDG_RUNTIME_DIR')
    RUNTIME_DIR = os.path.join(_rt, 'coda') if _rt and os.path.isdir(_rt) \
        else os.path.join(tempfile.gettempdir(), f'coda-{os.getuid()}')
CONFIG_FILE = os.path.join(CONFIG_DIR, 'config.json')
LEGACY_CONFIG_FILES = [os.path.join(CONFIG_DIR, n) for n in
                       ('email.conf', 'contacts.json', 'window.json')]
INSTALL_FILE = os.path.join(DATA_DIR, 'install.json')
HISTORY_FILE = os.path.join(CONFIG_DIR, 'history.json')   # recent + pinned folders
MANAGED_APP_DIR = os.path.join(DATA_DIR, 'app')
VENV_DIR    = os.path.join(DATA_DIR, 'venv')
AIDER_ENV   = os.path.join(DATA_DIR, 'aider-env')
LAUNCHER_TAG = '# coda-launcher'   # marks the 'coda' command as ours

LOCK_FILE    = os.path.join(RUNTIME_DIR, 'tray.lock')
PID_FILE     = os.path.join(RUNTIME_DIR, 'tray.pid')
RUNNING_FILE = os.path.join(RUNTIME_DIR, 'running')
MARKER_DIR   = os.path.join(RUNTIME_DIR, 'sessions')   # one file per coding session

PROVIDERS = ['Ollama (local)', 'Gemini', 'OpenAI', 'Claude']
PROVIDER_MODELS = {
    'Ollama (local)': ['qwen2.5-coder:7b', 'qwen2.5-coder:3b'],
    'Gemini':         ['gemini-2.5-flash', 'gemini-2.5-pro'],
    'OpenAI':         ['gpt-4o', 'gpt-4o-mini'],
    'Claude':         ['claude-sonnet-5-5', 'claude-opus-5-5', 'claude-haiku-5-5'],
}
PROVIDER_ENV = {'Gemini': 'GEMINI_API_KEY', 'OpenAI': 'OPENAI_API_KEY', 'Claude': 'ANTHROPIC_API_KEY'}

# Which coding agent "Call Coda" opens. Everything except aider brings its
# own login and model choice, so Coda only passes the folder. OpenCode is the
# recommended agent for local models (Ollama): it calls tools far more
# reliably than Aider. Its model and server live in its own opencode.json.
ENGINES = {
    'claude':       {'label': 'Claude Code',  'cmd': 'claude',       'url': 'https://claude.com/claude-code',
                     'continue': ['--continue']},
    'codex':        {'label': 'Codex CLI',    'cmd': 'codex',        'url': 'https://github.com/openai/codex',
                     'continue': ['resume', '--last']},
    'cursor-agent': {'label': 'Cursor Agent', 'cmd': 'cursor-agent', 'url': 'https://cursor.com/cli',
                     'continue': ['resume']},
    'gemini':       {'label': 'Gemini CLI',   'cmd': 'gemini',       'url': 'https://github.com/google-gemini/gemini-cli',
                     'continue': ['--resume', 'latest']},
    'opencode':     {'label': 'OpenCode',     'cmd': 'opencode',     'url': 'https://opencode.ai',
                     'continue': ['--continue']},
    'aider':        {'label': 'Aider',        'cmd': 'aider',        'url': 'https://aider.chat',
                     'continue': ['--restore-chat-history']},
}

DEFAULT_CONFIG = {
    'engine':           'claude',
    'provider':         'Ollama (local)',
    'ollama_ip':        'localhost',
    'model':            '',
    'api_key':          '',
    'theme':            'light',
    'hotkey':           True,      # Ctrl+Alt+C opens the folder list
}

HOTKEY_LABEL = 'Ctrl+Alt+C'
RECENT_MAX = 15

# ── Supporting Coda ───────────────────────────────────────────────────
# Coda is free to try. After TRIAL_DAYS, a small window asks once a week to
# support it on Agensi. The copy sold there carries a SUPPORTER file, which
# switches the reminder off for good. Nothing is ever sent anywhere: the
# dates live in the user's own config file.
SUPPORT_URL = 'https://agensi.io/skills/coda-call-your-favorite-ai-coding-agent-from-any-folder'   # the Agensi listing; empty = no reminders
TRIAL_DAYS = 14
REMIND_EVERY_DAYS = 7
SUPPORTER_FILE = 'SUPPORTER'   # shipped only inside the Agensi zip

# Settings from the Email Agent (removed in 2.0). Dropped from config.json on
# the next save, so no mail password is left behind on disk.
LEGACY_CONFIG_KEYS = (
    'email_provider', 'email', 'app_password', 'imap_server', 'smtp_server',
    'refresh_minutes', 'email_sync_count', 'user_name', 'email_ollama_ip',
    'email_enabled', 'email_ai', 'email_ai_model', 'email_ai_key',
    'alias', 'learning_mode', 'email_ai_provider', 'custom_url')


def ensure_private_dir(path):
    if WINDOWS:
        # Folders under %APPDATA% / %TEMP% are already private to the user.
        # Don't pass mode=0o700 here: since Python 3.12.4 that makes Windows
        # lock the folder to its creator, and a folder made from a PowerShell
        # run "as administrator" then belongs to Administrators, so normal
        # Coda (right-click, tray) can't open it.
        os.makedirs(path, exist_ok=True)
        repair_dir_access(path)
    else:
        os.makedirs(path, mode=0o700, exist_ok=True)


def _writable(path):
    probe = os.path.join(path, f'.coda-probe-{os.getpid()}')
    try:
        open(probe, 'w').close()
        os.remove(probe)
        return True
    except OSError:
        return False


def repair_dir_access(path):
    """Windows: fix a Coda folder that this user can't write to (locked by an
    older Coda run as administrator). First reset its permissions; if that
    isn't allowed, move it aside and start a fresh one. Returns True if fine."""
    if not WINDOWS or not os.path.isdir(path) or _writable(path):
        return True
    subprocess.run(['icacls', path, '/reset', '/T', '/C', '/Q'], capture_output=True,
                   creationflags=0x08000000)
    if _writable(path):
        return True
    try:
        os.rename(path, f'{path}.locked-{int(time.time())}')
        os.makedirs(path, exist_ok=True)
    except OSError:
        return False
    return _writable(path)


def repair_access():
    """Make sure Coda can use its settings and session folders."""
    for d in (CONFIG_DIR, RUNTIME_DIR):
        try:
            repair_dir_access(d)
        except Exception:
            pass


# ── Config ────────────────────────────────────────────────────────────

def load_config():
    cfg = dict(DEFAULT_CONFIG)
    try:
        with open(CONFIG_FILE) as f:
            cfg.update(json.load(f))
    except (OSError, ValueError):
        pass
    for k in LEGACY_CONFIG_KEYS:
        cfg.pop(k, None)
    return cfg


def save_config(cfg):
    """Atomic write, readable only by the user (it holds API keys/passwords)."""
    ensure_private_dir(CONFIG_DIR)
    cfg = {k: v for k, v in cfg.items() if k not in LEGACY_CONFIG_KEYS}
    tmp = CONFIG_FILE + '.tmp'
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, 'w') as f:
        json.dump(cfg, f, indent=2)
    os.replace(tmp, CONFIG_FILE)
    for old in LEGACY_CONFIG_FILES:   # Email Agent leftovers (passwords, contacts)
        try:
            os.remove(old)
        except OSError:
            pass



def normalize_host(raw):
    """Accept an IP, hostname or URL — return just the host."""
    h = (raw or '').strip().replace('https://', '').replace('http://', '')
    return h.split('/')[0].split(':')[0] or 'localhost'


def ollama_url(host):
    return f'http://{normalize_host(host)}:11434'


# ── Install state ─────────────────────────────────────────────────────
def read_install():
    try:
        with open(INSTALL_FILE) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def write_install(code_dir, managed):
    os.makedirs(DATA_DIR, exist_ok=True)
    with open(INSTALL_FILE, 'w') as f:
        json.dump({'version': VERSION, 'code_dir': code_dir, 'managed': managed}, f, indent=2)


def is_git_checkout(path):
    return os.path.isdir(os.path.join(path, '.git'))


def venv_bin(venv, name):
    """Path of an executable inside a virtualenv (bin/ or Scripts\\)."""
    if WINDOWS:
        return os.path.join(venv, 'Scripts', name + '.exe')
    return os.path.join(venv, 'bin', name)


def python_bin(gui=False):
    """The interpreter Coda runs with. On Windows, gui=True gives pythonw.exe
    (no console window) for the tray and Preferences."""
    venv_py = venv_bin(VENV_DIR, 'pythonw' if (gui and WINDOWS) else 'python' if WINDOWS else 'python3')
    if os.path.exists(venv_py):
        return venv_py
    import sys
    if WINDOWS and gui:
        w = os.path.join(os.path.dirname(sys.executable), 'pythonw.exe')
        if os.path.exists(w):
            return w
    return sys.executable or shutil.which('python3') or '/usr/bin/python3'


def coda_command():
    """argv prefix that runs the Coda CLI."""
    if not WINDOWS and os.access(BIN_LAUNCHER, os.X_OK):
        return [BIN_LAUNCHER]
    return [python_bin(), os.path.join(CODE_DIR, 'coda.py')]


# ── Processes (portable) ──────────────────────────────────────────────
def pid_alive(pid):
    """True if a process with this PID exists. (Never use os.kill(pid, 0) for
    this on Windows: there it *terminates* the process.)"""
    if pid <= 0:
        return False
    if WINDOWS:
        import ctypes
        k32 = ctypes.windll.kernel32
        h = k32.OpenProcess(0x1000, False, pid)   # PROCESS_QUERY_LIMITED_INFORMATION
        if not h:
            return False
        code = ctypes.c_ulong()
        ok = k32.GetExitCodeProcess(h, ctypes.byref(code))
        k32.CloseHandle(h)
        return bool(ok) and code.value == 259     # STILL_ACTIVE
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True


def terminate(pid, tree=True, force=False):
    """Stop a process (and, on Windows, everything it started)."""
    if WINDOWS:
        subprocess.run(['taskkill', '/PID', str(pid)] + (['/T'] if tree else []) + (['/F'] if force else []),
                       capture_output=True, creationflags=0x08000000)   # CREATE_NO_WINDOW
        return
    import signal
    try:
        os.kill(pid, signal.SIGKILL if force else signal.SIGTERM)
    except OSError:
        pass


def pid_is_python(pid):
    """True if `pid` is a Python process (a stale PID file can point at an
    unrelated program once Windows reuses the number)."""
    try:
        if WINDOWS:
            import ctypes
            from ctypes import wintypes
            k32 = ctypes.windll.kernel32
            h = k32.OpenProcess(0x1000, False, int(pid))   # PROCESS_QUERY_LIMITED_INFORMATION
            if not h:
                return False
            try:
                buf = ctypes.create_unicode_buffer(1024)
                size = wintypes.DWORD(len(buf))
                if not k32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(size)):
                    return False
                return 'python' in os.path.basename(buf.value).lower()
            finally:
                k32.CloseHandle(h)
        out = subprocess.run(['ps', '-o', 'comm=', '-p', str(int(pid))],
                             capture_output=True, text=True).stdout
        return 'python' in out.lower()
    except Exception:
        return False


def detached_popen(argv, **kw):
    """Start a program that outlives us, without a console window."""
    if WINDOWS:
        kw.setdefault('creationflags', 0x00000008 | 0x00000200)   # DETACHED_PROCESS | NEW_PROCESS_GROUP
    else:
        kw.setdefault('start_new_session', True)
    # Errors go to ~/.coda-error.log (shown by `coda doctor`), so a window
    # that fails to open leaves a trace instead of vanishing silently.
    if 'stderr' in kw:
        err = kw.pop('stderr')
    else:
        try:
            err = open(os.path.join(HOME, '.coda-error.log'), 'a')
        except OSError:
            err = subprocess.DEVNULL
    try:
        return subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                stderr=err, **kw)
    finally:
        if hasattr(err, 'close'):
            err.close()


def read_tray_pid():
    try:
        with open(PID_FILE) as f:
            return int(f.read().strip())
    except (OSError, ValueError):
        return None


def is_supporter(cfg=None):
    cfg = cfg if cfg is not None else load_config()
    return bool(cfg.get('supporter')) or os.path.exists(os.path.join(CODE_DIR, SUPPORTER_FILE))


def claim_supporter():
    """Installed from the Agensi zip: remember it in the settings, so updates
    (which replace the app folder) keep the reminder off. True if new."""
    if not os.path.exists(os.path.join(CODE_DIR, SUPPORTER_FILE)):
        return False
    cfg = load_config()
    if cfg.get('supporter'):
        return False
    cfg['supporter'] = True
    save_config(cfg)
    return True


def support_reminder_due(now=None):
    """True when the weekly 'support Coda' window should show."""
    now = now or time.time()
    cfg = load_config()
    if not SUPPORT_URL or is_supporter(cfg):
        return False
    if not cfg.get('first_seen'):
        cfg['first_seen'] = int(now)   # the trial starts now
        save_config(cfg)
        return False
    day = 86400
    return (now - cfg['first_seen'] >= TRIAL_DAYS * day and
            now - cfg.get('last_reminder', 0) >= REMIND_EVERY_DAYS * day)


def mark_reminded(now=None):
    cfg = load_config()
    cfg['last_reminder'] = int(now or time.time())
    save_config(cfg)


def trial_days_used(cfg=None):
    cfg = cfg if cfg is not None else load_config()
    first = cfg.get('first_seen')
    return int((time.time() - first) // 86400) if first else 0


# ── Recent and pinned folders ─────────────────────────────────────────
def _norm(path):
    return os.path.normcase(os.path.abspath(path))


def load_history():
    try:
        with open(HISTORY_FILE, encoding='utf-8') as f:
            h = json.load(f)
        return {'pinned': [p for p in h.get('pinned', []) if isinstance(p, str)],
                'recent': [p for p in h.get('recent', []) if isinstance(p, str)],
                'imported': bool(h.get('imported'))}
    except (OSError, ValueError, AttributeError):
        return {'pinned': [], 'recent': [], 'imported': False}


def save_history(h):
    ensure_private_dir(CONFIG_DIR)
    tmp = f'{HISTORY_FILE}.{os.getpid()}.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(h, f, indent=2, ensure_ascii=False)
    os.replace(tmp, HISTORY_FILE)


def _without(paths, folder):
    n = _norm(folder)
    return [p for p in paths if _norm(p) != n]


def add_recent(folder):
    """Remember a folder a session was opened in (newest first)."""
    folder = os.path.abspath(folder)
    h = load_history()
    h['recent'] = ([folder] + _without(h['recent'], folder))[:RECENT_MAX]
    save_history(h)


def is_pinned(folder, h=None):
    h = h or load_history()
    return any(_norm(p) == _norm(folder) for p in h['pinned'])


def set_pinned(folder, pinned):
    folder = os.path.abspath(folder)
    h = load_history()
    h['pinned'] = _without(h['pinned'], folder) + ([folder] if pinned else [])
    if not pinned:   # keep it in the recent list so it doesn't just vanish
        h['recent'] = ([folder] + _without(h['recent'], folder))[:RECENT_MAX]
    save_history(h)


def forget_folder(folder):
    h = load_history()
    h['pinned'] = _without(h['pinned'], folder)
    h['recent'] = _without(h['recent'], folder)
    save_history(h)


def clear_recent():
    h = load_history()
    h['recent'] = []
    save_history(h)


def _claude_folders():
    """[(last used, folder)] from Claude Code's own list of projects."""
    import glob
    import re
    try:
        with open(os.path.join(HOME, '.claude.json'), encoding='utf-8') as f:
            projects = json.load(f).get('projects') or {}
    except (OSError, ValueError, AttributeError):
        return []
    out = []
    for path in projects:
        if not isinstance(path, str) or not os.path.isdir(path):
            continue
        # Claude keeps each project's conversations in ~/.claude/projects/<path with - for symbols>
        enc = re.sub(r'[^A-Za-z0-9]', '-', path)
        times = [os.path.getmtime(p) for p in
                 glob.glob(os.path.join(HOME, '.claude', 'projects', enc, '*.jsonl'))]
        if times:
            out.append((max(times), os.path.normpath(path)))
    return out


def _codex_folders(max_files=300):
    """[(last used, folder)] from Codex's session files (their first line names the folder)."""
    root = os.path.join(HOME, '.codex', 'sessions')
    files = []
    for d, _dirs, names in os.walk(root):
        files += [os.path.join(d, n) for n in names if n.endswith('.jsonl')]
    files.sort(key=lambda p: os.path.getmtime(p), reverse=True)
    out = {}
    for p in files[:max_files]:
        try:
            with open(p, encoding='utf-8') as f:
                first = json.loads(f.readline() or '{}')
        except (OSError, ValueError):
            continue
        cwd = (first.get('payload') or {}).get('cwd') or first.get('cwd')
        if isinstance(cwd, str) and os.path.isdir(cwd) and cwd not in out:
            out[cwd] = os.path.getmtime(p)
    return [(t, os.path.normpath(c)) for c, t in out.items()]


def import_agent_history():
    """Once: fill the recent list from the folders your agents already know,
    so it isn't empty on the first day. Returns how many were added."""
    h = load_history()
    if h.get('imported'):
        return 0
    found = []
    for source in (_claude_folders, _codex_folders):
        try:
            found += source()
        except Exception:
            pass
    skip = {_norm(HOME), _norm(os.path.dirname(HOME)), _norm(os.sep)}
    have = {_norm(p) for p in h['pinned'] + h['recent']}
    added = []
    for _t, folder in sorted(found, reverse=True):
        n = _norm(folder)
        if n in skip or n in have:
            continue
        have.add(n)
        added.append(folder)
    h['recent'] = (h['recent'] + added)[:RECENT_MAX]
    h['imported'] = True
    save_history(h)
    return len(added)


def engine_for(folder, cfg=None):
    """The agent for `folder`: its own (Preferences → Agent → Folder agents,
    also covering subfolders), else the default one."""
    cfg = cfg if cfg is not None else load_config()
    fe = {_norm(k): v for k, v in (cfg.get('folder_engines') or {}).items() if v in ENGINES}
    p = os.path.abspath(folder)
    while fe:
        if _norm(p) in fe:
            return fe[_norm(p)]
        parent = os.path.dirname(p)
        if parent == p:
            break
        p = parent
    return cfg.get('engine') or DEFAULT_CONFIG['engine']


def history_entries(limit=None):
    """[(folder, pinned)]: pinned first (in the order they were pinned), then
    recent ones, newest first. Folders that no longer exist are left out."""
    h = load_history()
    out, seen = [], set()
    for pinned, paths in ((True, h['pinned']), (False, h['recent'])):
        for p in paths:
            if _norm(p) in seen or not os.path.isdir(p):
                continue
            seen.add(_norm(p))
            out.append((p, pinned))
    return out[:limit] if limit else out


def folder_labels(folders):
    """Short names for menus: the folder name, plus its parent when two share it."""
    names = [os.path.basename(f.rstrip('\\/')) or f for f in folders]
    out = []
    for f, n in zip(folders, names):
        if names.count(n) > 1:
            parent = os.path.basename(os.path.dirname(f.rstrip('\\/')))
            n = f'{n}  ({parent})' if parent else n
        out.append(n)
    return out


def short_path(path):
    if path == HOME or path.startswith(HOME + os.sep):
        return '~' + path[len(HOME):]
    return path


# ── Keyboard shortcut (Linux, GNOME) ──────────────────────────────────
# Windows: the tray registers Ctrl+Alt+C itself (RegisterHotKey).
_KB_LIST_SCHEMA = 'org.gnome.settings-daemon.plugins.media-keys'
_KB_SCHEMA = 'org.gnome.settings-daemon.plugins.media-keys.custom-keybinding'
_KB_PATH = '/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/coda/'


def _gsettings(*args):
    try:
        r = subprocess.run(['gsettings', *args], capture_output=True, text=True, timeout=5)
        return r.stdout.strip() if r.returncode == 0 else None
    except (OSError, subprocess.TimeoutExpired):
        return None


def _kb_list():
    import ast
    raw = _gsettings('get', _KB_LIST_SCHEMA, 'custom-keybindings')
    if raw is None:
        return None
    raw = raw.replace('@as ', '')
    try:
        return list(ast.literal_eval(raw))
    except (ValueError, SyntaxError):
        return None


def gnome_hotkey_supported():
    return PLATFORM == 'Linux' and _kb_list() is not None


def set_gnome_hotkey(enabled):
    """Add or remove Coda's Ctrl+Alt+C in GNOME's custom shortcuts.
    Returns True if the shortcut is now in the wanted state."""
    paths = _kb_list()
    if paths is None:
        return False
    if enabled:
        rel = f'{_KB_SCHEMA}:{_KB_PATH}'
        cmd = f'"{BIN_LAUNCHER}" launch' if ' ' in BIN_LAUNCHER else f'{BIN_LAUNCHER} launch'
        gv = lambda v: "'" + v.replace('\\', '\\\\').replace("'", "\\'") + "'"   # GVariant string
        ok = all(_gsettings('set', rel, k, gv(v)) is not None for k, v in
                 (('name', 'Coda'), ('command', cmd), ('binding', '<Control><Alt>c')))
        if _KB_PATH not in paths:
            paths.append(_KB_PATH)
            ok = _gsettings('set', _KB_LIST_SCHEMA, 'custom-keybindings', str(paths)) is not None and ok
        return ok
    if _KB_PATH in paths:
        paths.remove(_KB_PATH)
        _gsettings('set', _KB_LIST_SCHEMA, 'custom-keybindings', str(paths))
    for k in ('name', 'command', 'binding'):
        _gsettings('reset', f'{_KB_SCHEMA}:{_KB_PATH}', k)
    return True


def gnome_hotkey_installed():
    paths = _kb_list()
    return bool(paths) and _KB_PATH in paths


# ── Coding sessions (aider) ───────────────────────────────────────────
def find_aider(cfg=None):
    cfg = cfg or load_config()
    for env in (cfg.get('aider_env'), AIDER_ENV, os.path.join(HOME, 'aider-env')):
        if env:
            exe = venv_bin(env, 'aider')
            if os.path.exists(exe):
                return exe
    for exe in (os.path.join(HOME, '.local', 'bin', 'aider' + ('.exe' if WINDOWS else '')),):
        if os.path.exists(exe):   # aider-install puts it here
            return exe
    return shutil.which('aider')


# How each agent is installed (from its maker's docs). Aider is installed by
# Coda itself, into its own Python environment (install_aider below).
INSTALL_COMMANDS = {
    'claude':       {'posix': 'curl -fsSL https://claude.ai/install.sh | bash',
                     'windows': 'irm https://claude.ai/install.ps1 | iex'},
    'codex':        {'posix': 'npm install -g @openai/codex',
                     'windows': 'npm install -g @openai/codex'},
    'cursor-agent': {'posix': 'curl https://cursor.com/install -fsS | bash',
                     'windows': "irm 'https://cursor.com/install?win32=true' | iex"},
    'gemini':       {'posix': 'npm install -g @google/gemini-cli',
                     'windows': 'npm install -g @google/gemini-cli'},
    'opencode':     {'posix': 'curl -fsSL https://opencode.ai/install | bash',
                     'windows': 'npm install -g opencode-ai'},
}


def install_command(engine):
    if engine == 'aider':
        return 'coda install aider'
    cmds = INSTALL_COMMANDS.get(engine, {})
    return cmds.get('windows' if WINDOWS else 'posix', '')


def _aider_python():
    """A Python aider supports (3.10 – 3.12)."""
    import sys
    if (3, 10) <= sys.version_info[:2] <= (3, 12):
        return [python_bin()]
    if WINDOWS:
        for v in ('3.12', '3.11', '3.10'):
            try:
                if subprocess.run(['py', f'-{v}', '-c', ''], capture_output=True).returncode == 0:
                    return ['py', f'-{v}']
            except OSError:
                break
        return None
    for name in ('python3.12', 'python3.11', 'python3.10'):
        exe = shutil.which(name)
        if exe:
            return [exe]
    return None


def install_aider(log=print):
    """Install aider into Coda's own environment (DATA_DIR/aider-env).
    Shows pip's progress. Returns the aider path, or None."""
    py = _aider_python()
    if not py:
        log('coda: aider needs Python 3.10, 3.11 or 3.12, and none was found.')
        return None
    log(f'Installing aider into {AIDER_ENV} — this takes a few minutes…\n')
    if subprocess.run(py + ['-m', 'venv', AIDER_ENV]).returncode != 0:
        return None
    pip = [venv_bin(AIDER_ENV, 'python'), '-m', 'pip', 'install', '--disable-pip-version-check']
    subprocess.run(pip + ['-q', '--upgrade', 'pip'])
    if subprocess.run(pip + ['--prefer-binary', 'aider-chat']).returncode != 0:
        return None
    return find_aider()


def find_engine(name):
    """Path to an agent CLI. Desktop launches often have a shorter PATH than
    your terminal, so common install dirs and a login shell are tried too."""
    if name == 'aider':
        return find_aider()
    cmd = ENGINES.get(name, {}).get('cmd', name)
    exe = shutil.which(cmd)
    if exe:
        return exe
    if WINDOWS:
        dirs = [os.path.join(HOME, '.local', 'bin'),                     # Claude Code's installer
                os.path.join(os.environ.get('APPDATA', ''), 'npm'),      # npm install -g
                os.path.join(os.environ.get('LOCALAPPDATA', ''), 'Programs', cmd),
                os.path.join(os.environ.get('LOCALAPPDATA', ''), 'Microsoft', 'WinGet', 'Links'),
                os.path.join(HOME, '.bun', 'bin'), os.path.join(HOME, '.cargo', 'bin'),
                os.path.join(HOME, '.opencode', 'bin')]                  # OpenCode's installer
        for d in dirs:
            for ext in ('.exe', '.cmd', '.bat', ''):
                p = os.path.join(d, cmd + ext)
                if ext and os.path.isfile(p):
                    return p
        return None
    for d in ('~/.local/bin', '~/.npm-global/bin', '~/.bun/bin', '~/.cargo/bin',
              '/usr/local/bin', '/opt/homebrew/bin', '~/.claude/local', '~/.opencode/bin'):
        p = os.path.join(os.path.expanduser(d), cmd)
        if os.access(p, os.X_OK):
            return p
    shell = os.environ.get('SHELL') or '/bin/bash'
    try:
        out = subprocess.run([shell, '-lic', f'command -v {cmd}'], capture_output=True,
                             text=True, timeout=5, stdin=subprocess.DEVNULL).stdout.strip().splitlines()
        if out and os.access(out[-1], os.X_OK):
            return out[-1]
    except Exception:
        pass
    return None


def installed_engines():
    return [k for k in ENGINES if find_engine(k)]


def fix_missing_engine(cfg=None):
    """Older Coda versions defaulted to Aider, so someone with only Claude Code
    could be stuck on an Aider that was never installed. Only that case is
    repaired: if the agent is Aider, Aider is missing and another agent is
    installed, switch to it. An agent the user picked (e.g. Claude Code, not
    installed yet) is never changed: Coda offers to install it instead.
    Returns the agent that was replaced, or None if nothing changed."""
    cfg = cfg if cfg is not None else load_config()
    engine = cfg.get('engine') or DEFAULT_CONFIG['engine']
    if engine != 'aider' or find_engine('aider'):
        return None
    others = [e for e in installed_engines() if e != engine]
    if not others:
        return None
    cfg['engine'] = others[0]
    save_config(cfg)
    return engine


def session_label(cfg):
    engine = cfg.get('engine', DEFAULT_CONFIG['engine'])
    if engine == 'aider':
        return cfg.get('provider', 'Ollama (local)')
    return ENGINES.get(engine, {}).get('label', engine)


def aider_invocation(cfg):
    """Return (argv-after-aider, extra-env). Keys go in the env, never on a command line."""
    provider = cfg.get('provider', 'Ollama (local)')
    model    = (cfg.get('model') or '').strip()
    env = {}
    if provider == 'Gemini':
        env['GEMINI_API_KEY'] = cfg.get('api_key', '')
        model_arg = f"gemini/{model or PROVIDER_MODELS['Gemini'][0]}"
    elif provider == 'OpenAI':
        env['OPENAI_API_KEY'] = cfg.get('api_key', '')
        model_arg = f"openai/{model or PROVIDER_MODELS['OpenAI'][0]}"
    elif provider == 'Claude':
        env['ANTHROPIC_API_KEY'] = cfg.get('api_key', '')
        model_arg = f"anthropic/{model or PROVIDER_MODELS['Claude'][0]}"
    else:
        env['OLLAMA_API_BASE'] = ollama_url(cfg.get('ollama_ip'))
        model_arg = f"ollama_chat/{model or PROVIDER_MODELS['Ollama (local)'][0]}"
    return ['--model', model_arg], env


def live_sessions():
    """Session marker files whose process is still alive; prunes dead ones."""
    alive = []
    try:
        names = os.listdir(MARKER_DIR)
    except OSError:
        return alive
    for name in names:
        path = os.path.join(MARKER_DIR, name)
        try:
            pid = int(name.split('_')[1])
        except (IndexError, ValueError):
            pid = -1
        if pid_alive(pid):
            alive.append((pid, path))
        else:
            try:
                os.remove(path)
            except OSError:
                pass
    return alive


# ── Sessions started outside Coda ─────────────────────────────────────
# An agent opened in a plain terminal (e.g. `claude` typed by hand) is not
# counted on the C icon and isn't asked about on Quit. Coda can "adopt" it:
# it then gets a marker like Coda's own sessions (ext_<pid>_<time>) and its
# folder goes into the history.
IGNORED_FILE = os.path.join(RUNTIME_DIR, 'ignored-sessions')   # "Not now" answers


def _proc_table():
    """{pid: (ppid, argv, has_tty, cwd)} for this user's processes (Linux, macOS)."""
    procs = {}
    if PLATFORM == 'Linux':
        for name in os.listdir('/proc'):
            if not name.isdigit():
                continue
            p = f'/proc/{name}'
            try:
                with open(f'{p}/stat') as f:
                    ppid = int(f.read().rsplit(')', 1)[1].split()[1])
                with open(f'{p}/cmdline', 'rb') as f:
                    argv = [a.decode(errors='replace') for a in f.read().split(b'\0') if a]
                tty = os.readlink(f'{p}/fd/0').startswith(('/dev/pts/', '/dev/tty'))
                cwd = os.readlink(f'{p}/cwd')
            except (OSError, ValueError, IndexError):
                continue   # gone, or not ours
            procs[int(name)] = (ppid, argv, tty, cwd)
    elif PLATFORM == 'Darwin':
        try:
            out = subprocess.run(['ps', '-U', str(os.getuid()), '-o', 'pid=,ppid=,tty=,command='],
                                 capture_output=True, text=True, timeout=5).stdout
        except Exception:
            return procs
        for line in out.splitlines():
            parts = line.split(None, 3)
            if len(parts) == 4 and parts[0].isdigit():
                procs[int(parts[0])] = (int(parts[1]), parts[3].split(), parts[2] not in ('??', '-'), None)
    return procs


def _agent_of(argv):
    """Which agent a command line runs (None if none). Handles `node codex.js`, `python …/aider`."""
    names = [os.path.splitext(os.path.basename(a))[0] for a in argv[:2]]
    if not names:
        return None
    first = names[0]
    if (first in ('node', 'bun') or first.startswith('python')) and len(names) > 1:
        first = names[1]
    return next((k for k, v in ENGINES.items() if v['cmd'] == first), None)


def _mac_cwd(pid):
    try:
        out = subprocess.run(['lsof', '-a', '-p', str(pid), '-d', 'cwd', '-Fn'],
                             capture_output=True, text=True, timeout=5).stdout
        return next((l[1:] for l in out.splitlines() if l.startswith('n')), None)
    except Exception:
        return None


def _read_ignored():
    try:
        with open(IGNORED_FILE) as f:
            return {int(x) for x in f.read().split() if x.isdigit()}
    except OSError:
        return set()


def external_sessions(include_ignored=False):
    """Interactive agent sessions running in a terminal that Coda didn't start.
    Returns [(pid, engine, folder)]. Linux and macOS (empty on Windows)."""
    if WINDOWS:
        return []
    procs = _proc_table()
    owned = {pid for pid, _ in live_sessions()}            # Coda's own + adopted
    skip = set() if include_ignored else _read_ignored()
    found = []
    for pid, (ppid, argv, tty, cwd) in procs.items():
        engine = _agent_of(argv)
        if not engine or not tty or pid in owned or pid in skip:
            continue
        # Started by Coda, or a helper of another agent (e.g. Claude's sub-agents)?
        p, inside = ppid, False
        for _ in range(12):
            if p in owned or p not in procs:
                inside = p in owned
                break
            if _agent_of(procs[p][1]):
                inside = True
                break
            p = procs[p][0]
        if inside:
            continue
        folder = cwd or _mac_cwd(pid)
        if folder:
            found.append((pid, engine, folder))
    return sorted(found, key=lambda s: s[2].lower())


def adopt_sessions(sessions):
    """Count these sessions as Coda's (icon, Quit) and remember their folders."""
    os.makedirs(MARKER_DIR, exist_ok=True)
    for pid, _engine, folder in sessions:
        try:
            open(os.path.join(MARKER_DIR, f'ext_{pid}_{int(time.time())}'), 'w').close()
        except OSError:
            pass
        try:
            add_recent(folder)
        except Exception:
            pass


def ignore_sessions(sessions):
    """'Not now': don't ask about these again (until they end; pids are reused rarely)."""
    pids = _read_ignored() | {pid for pid, _e, _f in sessions}
    try:
        os.makedirs(RUNTIME_DIR, exist_ok=True)
        with open(IGNORED_FILE, 'w') as f:
            f.write(' '.join(str(p) for p in sorted(pids)))
    except OSError:
        pass


def open_session_window(folder, resume=False):
    """Open a new terminal window running a Coda coding session in `folder`.
    resume=True continues the agent's last conversation in that folder."""
    folder = os.path.abspath(os.path.expanduser(folder))
    cfg = load_config()
    title = f'Coda · {session_label(dict(cfg, engine=engine_for(folder, cfg)))}'
    argv = coda_command() + ['code', '--keep-open'] + (['--continue'] if resume else []) + [folder]
    open_terminal(argv, folder, title)


def open_install_window(engine):
    """A terminal window that installs `engine` (Agent tab → Install)."""
    label = ENGINES.get(engine, {}).get('label', engine)
    argv = coda_command() + ['install', engine, '--wait']
    open_terminal(argv, HOME, f'Coda · installing {label}')


def open_terminal(argv, folder, title):
    """Run argv in a new terminal window in `folder`."""
    if WINDOWS:
        wt = shutil.which('wt') or shutil.which('wt.exe')
        if wt:   # Windows Terminal, when installed (standard on Windows 11)
            subprocess.Popen([wt, '-w', 'new', 'new-tab', '--title', title, '-d', folder] + argv,
                             creationflags=0x08000000)
        else:    # the classic console window
            subprocess.Popen(argv, cwd=folder, creationflags=0x00000010)   # CREATE_NEW_CONSOLE
        return
    if PLATFORM == 'Darwin':
        # Not `osascript … tell application "Terminal" to do script`: that needs
        # the Automation permission, and without it macOS launches Terminal but
        # silently drops the command (an empty window, no agent). Opening a
        # .command file needs no permission: Terminal just runs it.
        import shlex
        import tempfile
        os.makedirs(RUNTIME_DIR, exist_ok=True)
        fd, script = tempfile.mkstemp(prefix='session-', suffix='.command', dir=RUNTIME_DIR)
        safe_title = title.replace('\033', '').replace('\007', '')
        with os.fdopen(fd, 'w') as f:
            f.write('#!/bin/sh\n'
                    'rm -f "$0"\n'
                    f"printf '\\033]0;%s\\007' {shlex.quote(safe_title)}\n"
                    f'cd {shlex.quote(folder)} || exit 1\n'
                    f'exec {" ".join(shlex.quote(a) for a in argv)}\n')
        os.chmod(script, 0o700)
        subprocess.Popen(['open', '-a', 'Terminal', script])
        return
    for term in (['gnome-terminal', f'--title={title}', '--'],
                 ['kgx', f'--title={title}', '--'],
                 ['konsole', '-p', f'tabtitle={title}', '-e'],
                 ['xfce4-terminal', f'--title={title}', '-x'],
                 ['x-terminal-emulator', '-T', title, '-e'],
                 ['xterm', '-T', title, '-e']):
        if shutil.which(term[0]):
            subprocess.Popen(term + argv, start_new_session=True)
            return
    raise RuntimeError('No terminal emulator found (tried gnome-terminal, konsole, xterm…)')
