#!/usr/bin/env python3
"""Coda command-line entry point.

    coda                    start a coding session in the current folder
    coda code [FOLDER]      same, in FOLDER
    coda open [FOLDER]      open a new terminal window with a coding session
    coda tray | prefs       start the tray icon / Preferences
    coda doctor             show what is installed where, and any leftovers
    coda integrate          (re)create launcher, autostart, right-click menu
    coda update             update to the latest version
    coda uninstall          remove Coda completely
    coda version
"""
import argparse
import glob
import json
import os
import shutil
import signal
import subprocess
import sys
import tarfile
import tempfile
import time
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import coda_common as C  # noqa: E402

H = C.HOME

# Every file any version of Coda has ever created outside its own folders.
# Uninstall and the legacy cleanup both walk this list, so nothing is left behind.
# CURRENT_* are (re)written by `coda integrate`; LEGACY_* only older versions made.
CURRENT_LINUX = [
    '~/.config/autostart/coda.desktop',
    '~/.local/share/applications/coda.desktop',
    '~/.local/share/icons/coda.png',
    '~/.local/share/nautilus-python/extensions/coda_extension.py',
]
LEGACY_LINUX = [
    '~/.config/autostart/coda-tray.desktop',          # older manual setup
    '~/Desktop/coda.desktop',
    '~/.local/share/icons/coda.svg',
    '~/.local/share/nautilus/python-extensions/coda_extension.py',  # very old path
]
CURRENT_MAC = ['~/Library/LaunchAgents/com.coda.plist', '~/Applications/Coda.app']
LEGACY_MAC = ['~/Library/LaunchAgents/com.coda.ollama.plist']
LINUX_FILES = CURRENT_LINUX + LEGACY_LINUX
MAC_FILES = CURRENT_MAC + LEGACY_MAC
LEGACY_APP_DIRS = ['~/Coda', '~/coda-project']
LEGACY_RUNTIME = ['/tmp/coda-tray.lock', '/tmp/coda-running', '/tmp/coda_terminals']
SHELL_RCS = ['~/.bashrc', '~/.zshrc']


def ex(p):
    return os.path.expanduser(p)


def say(msg=''):
    print(msg, flush=True)


def confirm(question, default=False, assume=None):
    if assume is not None:
        return assume
    if not sys.stdin.isatty():
        return default
    hint = '[Y/n]' if default else '[y/N]'
    ans = input(f'  {question} {hint} ').strip().lower()
    return default if not ans else ans.startswith('y')


def remove_path(path):
    if os.path.islink(path) or os.path.isfile(path):
        os.remove(path)
        return True
    if os.path.isdir(path):
        shutil.rmtree(path)
        return True
    return False


# ── Processes ─────────────────────────────────────────────────────────
GUI_PATTERN = r'coda-(tray|email|preferences|launcher)\.py'


def coda_pids():
    """PIDs of running Coda GUI processes (any install location).

    Only Python processes count: a shell or an editor whose command line
    merely mentions coda-tray.py must never be stopped."""
    if C.WINDOWS:
        ps = ("Get-CimInstance Win32_Process | Where-Object { $_.Name -match '^pythonw?\\.exe$' "
              "-and $_.CommandLine -match '" + GUI_PATTERN + "' } | ForEach-Object { $_.ProcessId }")
        try:
            out = subprocess.run(['powershell', '-NoProfile', '-NonInteractive', '-Command', ps],
                                 capture_output=True, text=True, timeout=30,
                                 creationflags=0x08000000).stdout.split()
        except (OSError, subprocess.TimeoutExpired):
            out = []
        pids = [int(p) for p in out if p.isdigit()]
    else:
        out = subprocess.run(['pgrep', '-f', GUI_PATTERN],
                             capture_output=True, text=True).stdout.split()
        pids = []
        for p in out:
            if not p.isdigit():
                continue
            comm = subprocess.run(['ps', '-o', 'comm=', '-p', p],
                                  capture_output=True, text=True).stdout.strip()
            if 'python' in os.path.basename(comm).lower():
                pids.append(int(p))
    # Never ourselves, nor a Preferences window that started us (`coda update`).
    me = {os.getpid()}
    if os.environ.get('CODA_CALLER_PID', '').isdigit():
        me.add(int(os.environ['CODA_CALLER_PID']))
    return [p for p in pids if p not in me]


def stop_coda(wait=5.0):
    pids = coda_pids()
    for pid in pids:
        C.terminate(pid, tree=False)   # not the tree: open coding sessions stay open
    deadline = time.time() + wait
    while time.time() < deadline and any(C.pid_alive(p) for p in pids):
        time.sleep(0.2)
    for pid in pids:
        if C.pid_alive(pid):
            C.terminate(pid, tree=False, force=True)
    return pids


def spawn_gui(script):
    C.detached_popen([C.python_bin(gui=True), os.path.join(C.CODE_DIR, script)])


# ── coda code ─────────────────────────────────────────────────────────
def cmd_code(args):
    folder = os.path.abspath(os.path.expanduser(args.folder or os.getcwd()))
    if not os.path.isdir(folder):
        sys.exit(f'coda: not a folder: {folder}')
    C.repair_access()
    cfg = C.load_config()
    if not args.engine:
        replaced = C.fix_missing_engine(cfg)
        if replaced:
            say(f'coda: {C.ENGINES.get(replaced, {}).get("label", replaced)} is not installed, so Coda '
                f'now opens {C.ENGINES[cfg["engine"]]["label"]} (change it in Coda → Preferences).')
    engine = args.engine or C.engine_for(folder, cfg)   # a folder can have its own agent
    if engine not in C.ENGINES:
        sys.exit(f'coda: unknown coding agent "{engine}" (choose from: {", ".join(C.ENGINES)})')
    exe = C.find_engine(engine)
    extra_args, extra_env = [], {}
    if not exe:
        exe = _offer_install(args, engine)
    if engine == 'aider':
        provider = cfg.get('provider', 'Ollama (local)')
        if provider in C.PROVIDER_ENV and not cfg.get('api_key'):
            _fail(args, f'coda: no {provider} API key set — open Coda → Preferences.')
        extra_args, extra_env = C.aider_invocation(cfg)
    env = dict(os.environ, **extra_env)

    title = f'Coda · {C.session_label(dict(cfg, engine=engine))}'
    if C.WINDOWS:
        try:
            import ctypes
            ctypes.windll.kernel32.SetConsoleTitleW(title)
        except Exception:
            pass
    else:
        sys.stdout.write(f'\033]0;{title}\007')
        sys.stdout.flush()
    try:
        C.add_recent(folder)   # for the folder list (Ctrl+Alt+C) and the tray menu
    except Exception:
        pass
    # The marker only feeds the session count on the C icon: never let it
    # stop the agent from opening.
    marker = os.path.join(C.MARKER_DIR, f'term_{os.getpid()}_{int(time.time())}')
    try:
        os.makedirs(C.MARKER_DIR, exist_ok=True)
        open(marker, 'w').close()
    except OSError:
        pass

    child = None

    def _forward(signum, _frame):
        if child and child.poll() is None:
            child.send_signal(signum)
        if signum != signal.SIGINT:
            _cleanup()
            os._exit(0)

    def _cleanup():
        try:
            os.remove(marker)
        except OSError:
            pass

    for name in ('SIGHUP', 'SIGTERM'):   # Windows has no SIGHUP
        if hasattr(signal, name):
            signal.signal(getattr(signal, name), _forward)
    signal.signal(signal.SIGINT, signal.SIG_IGN)   # the agent handles Ctrl-C itself
    try:
        resume = C.ENGINES[engine].get('continue', []) if args.resume else []
        started = time.time()
        child = subprocess.Popen([exe] + resume + extra_args, cwd=folder, env=env)
        child.wait()
        # Nothing to continue in this folder yet? Agents then exit at once with
        # an error: start a fresh conversation instead.
        if resume and child.returncode != 0 and time.time() - started < 8:
            print('\ncoda: no earlier conversation to continue here, starting a new one…\n', flush=True)
            child = subprocess.Popen([exe] + extra_args, cwd=folder, env=env)
            child.wait()
    finally:
        _cleanup()
    if args.keep_open:
        # Keep the window open in the project folder, like a normal terminal.
        os.chdir(folder)
        if C.WINDOWS:
            shell = shutil.which('pwsh') or shutil.which('powershell')
            sys.exit(subprocess.call([shell, '-NoLogo'] if shell else
                                     [os.environ.get('COMSPEC', 'cmd.exe')]))
        shell = os.environ.get('SHELL') or '/bin/bash'
        os.execvp(shell, [shell, '-i'])


def _offer_install(args, engine):
    """The agent isn't installed: show how, offer to do it now, then go on."""
    info = C.ENGINES[engine]
    cmd = C.install_command(engine)
    say(f'coda: {info["label"]} is not installed yet.\n')
    if engine == 'aider':
        say('  Coda can install it for you, into its own folder (nothing else is changed):')
    else:
        say(f'  To install it, run:')
    say(f'\n      {cmd}\n')
    say(f'  More: {info["url"]}   ·   Or pick another agent in Coda → Agent.\n')
    interactive = getattr(args, 'keep_open', False) or sys.stdin.isatty()
    if not interactive:
        sys.exit(1)
    try:
        answer = input('Install it now? [Y/n] ').strip().lower()
    except EOFError:
        answer = 'n'
    if answer not in ('', 'y', 'yes', 's', 'si', 'sí'):
        _fail(args, f'coda: not installed. Run the command above when you are ready.')
    say('')
    if engine == 'aider':
        exe = C.install_aider(log=say)
    else:
        shell = ([shutil.which('pwsh') or 'powershell', '-NoProfile', '-Command', cmd] if C.WINDOWS
                 else [os.environ.get('SHELL') or '/bin/bash', '-lc', cmd])
        subprocess.run(shell)
        exe = C.find_engine(engine)
    if not exe:
        _fail(args, f'\ncoda: {info["label"]} still could not be found. See {info["url"]}')
    say(f'\n✓ {info["label"]} is installed. Starting it…\n')
    return exe


def _fail(args, msg):
    """Exit with a message — but in a window opened from the desktop, keep it
    on screen until the user has read it."""
    print(msg, file=sys.stderr)
    if getattr(args, 'keep_open', False):
        try:
            input('\nPress Enter to close…')
        except EOFError:
            pass
    sys.exit(1)


def cmd_open(args):
    C.open_session_window(args.folder or os.getcwd(), resume=args.resume)


def _write(path, text, mode=0o644):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w') as f:
        f.write(text)
    os.chmod(path, mode)


def write_launcher():
    py = C.python_bin()
    if C.WINDOWS:
        # cmd.exe reads .cmd files in the console code page, so a user name
        # like "José" would break a literal path. Environment variables don't.
        def winpath(p):
            for var in ('LOCALAPPDATA', 'APPDATA', 'USERPROFILE'):
                base = os.environ.get(var)
                if base and os.path.normcase(p).startswith(os.path.normcase(base) + os.sep):
                    return f'%{var}%' + p[len(base):]
            return p
        os.makedirs(C.BIN_DIR, exist_ok=True)
        with open(C.BIN_LAUNCHER, 'w', newline='\r\n', encoding='ascii', errors='replace') as f:
            f.write(f'@echo off\nrem {C.LAUNCHER_TAG} - created by the Coda installer; '
                    f'removed by "coda uninstall"\n'
                    f'"{winpath(py)}" "{winpath(os.path.join(C.CODE_DIR, "coda.py"))}" %*\n')
        return
    _write(C.BIN_LAUNCHER,
           f'#!/bin/sh\n{C.LAUNCHER_TAG} — created by the Coda installer; '
           f'removed by "coda uninstall"\nexec "{py}" "{os.path.join(C.CODE_DIR, "coda.py")}" "$@"\n',
           0o755)


# ── macOS login items (launchd) ───────────────────────────────────────
# `launchctl load/unload` are the old commands: run over SSH or from some
# shells they load into the wrong session, where a menu bar icon never
# shows. bootstrap/bootout into gui/<uid> is the user's own desktop session.
OLD_MAC_LABELS = ('com.coda.ollama',)   # Coda 1.x started Ollama with its own agent


def _mac_gui_domain():
    return f'gui/{os.getuid()}'


def mac_unload(plist=None, label=None):
    dom = _mac_gui_domain()
    if label:
        subprocess.run(['launchctl', 'bootout', f'{dom}/{label}'], capture_output=True)
    if plist:
        subprocess.run(['launchctl', 'bootout', dom, plist], capture_output=True)
        subprocess.run(['launchctl', 'unload', plist], capture_output=True)   # older macOS


def mac_load(plist):
    mac_unload(plist)
    if subprocess.run(['launchctl', 'bootstrap', _mac_gui_domain(), plist],
                      capture_output=True).returncode != 0:
        subprocess.run(['launchctl', 'load', plist], capture_output=True)


def write_icon_png(path):
    try:
        from PIL import Image, ImageDraw
    except ImportError:
        return False
    S = 256
    img = Image.new('RGBA', (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.ellipse([4, 4, S - 4, S - 4], fill='white', outline='black', width=8)
    r, lw = S * 0.32, int(S / 9)
    d.arc([S / 2 - r, S / 2 - r, S / 2 + r, S / 2 + r], start=40, end=320, fill='black', width=lw)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    if path.lower().endswith('.ico'):
        img.save(path, format='ICO', sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (256, 256)])
    else:
        img.save(path)
    return True


def cleanup_email_leftovers():
    """The Email Agent was removed: drop its settings (mail password!),
    contacts and working folder."""
    removed = []
    if os.path.exists(C.CONFIG_FILE):
        try:
            raw = json.load(open(C.CONFIG_FILE))
        except (OSError, ValueError):
            raw = {}
        if any(k in raw for k in C.LEGACY_CONFIG_KEYS):
            C.save_config(C.load_config())
            removed.append('email settings in ~/.config/coda/config.json')
    for f in C.LEGACY_CONFIG_FILES:
        if remove_path(f):
            removed.append(f.replace(H, '~'))
    if remove_path(os.path.join(C.DATA_DIR, 'email-desk')):
        removed.append('~/.local/share/coda/email-desk')
    return removed


def cleanup_legacy(remove_old_copies=None, verbose=True):
    """Remove launchers/aliases/locks left by older Coda versions and stray copies."""
    removed = []
    files = LEGACY_LINUX if C.PLATFORM == 'Linux' else LEGACY_MAC if C.PLATFORM == 'Darwin' else []
    if C.PLATFORM == 'Darwin':
        for label in OLD_MAC_LABELS:
            mac_unload(label=label)
    for p in files + LEGACY_RUNTIME:
        if remove_path(ex(p)):
            removed.append(p)
    removed += strip_shell_aliases()
    removed += cleanup_email_leftovers()
    for d in LEGACY_APP_DIRS:
        path = ex(d)
        if not os.path.isdir(path) or os.path.realpath(path) == os.path.realpath(C.CODE_DIR):
            continue
        if C.is_git_checkout(path):
            if verbose:
                say(f'  •  {d} is a git checkout of Coda — left alone (delete it yourself if unused)')
            continue
        if confirm(f'Remove old Coda copy {d}?', default=True, assume=remove_old_copies):
            shutil.rmtree(path)
            removed.append(d)
    if verbose:
        for r in removed:
            say(f'  ✓  removed {r}')
    return removed


def strip_shell_aliases():
    removed = []
    for rc in SHELL_RCS:
        path = ex(rc)
        try:
            with open(path) as f:
                lines = f.readlines()
        except OSError:
            continue
        keep = [l for l in lines if not (
            l.strip() == '# Coda - Local AI coding assistant'
            or l.lstrip().startswith(('alias coda=', 'alias coda-start=')))]
        if len(keep) != len(lines):
            with open(path, 'w') as f:
                f.writelines(keep)
            removed.append(f'{rc} (coda alias — it contained your API key in plain text)')
    return removed


def cmd_integrate(args):
    C.repair_access()
    if not args.no_cleanup:
        cleanup_legacy(remove_old_copies=args.yes or None)
    else:
        for r in cleanup_email_leftovers():
            say(f'  ✓  removed {r}')
    write_launcher()
    say(f'  ✓  command:     {C.BIN_LAUNCHER}')
    tray = f'"{C.python_bin()}" "{os.path.join(C.CODE_DIR, "coda-tray.py")}"'
    if C.WINDOWS:
        import coda_windows as W
        write_icon_png(W.ICON_FILE)
        W.install_context_menu()
        say('  ✓  right-click "Call Coda" on folders (Windows 11: under "Show more options")')
        W.set_autostart(not args.no_autostart)
        if not args.no_autostart:
            say('  ✓  start on login')
        if W.write_start_menu_shortcut():
            say('  ✓  Start menu shortcut')
        if W.add_to_path(C.BIN_DIR):
            say('  ✓  added the coda command to your PATH (open a new terminal to use it)')
    elif C.PLATFORM == 'Linux':
        icon = ex('~/.local/share/icons/coda.png')
        write_icon_png(icon)
        def desktop(exec_line):
            return ('[Desktop Entry]\nType=Application\nName=Coda\n'
                    'Comment=Open your AI coding agent in any folder\n'
                    f'Exec={exec_line}\nIcon={icon}\nTerminal=false\n'
                    'Categories=Development;Utility;\nStartupNotify=false\n')
        # From the app menu: open Coda's window (and start the C icon if needed).
        _write(ex('~/.local/share/applications/coda.desktop'), desktop(f'{tray} --open'), 0o755)
        say('  ✓  app launcher entry')
        if not args.no_autostart:   # at login: just the C icon, no window
            _write(ex('~/.config/autostart/coda.desktop'),
                   desktop(tray) + 'X-GNOME-Autostart-enabled=true\n')
            say('  ✓  start on login')
        ext_dst = ex('~/.local/share/nautilus-python/extensions/coda_extension.py')
        os.makedirs(os.path.dirname(ext_dst), exist_ok=True)
        shutil.copy(os.path.join(C.CODE_DIR, 'coda_extension.py'), ext_dst)
        subprocess.run(['nautilus', '-q'], capture_output=True)
        say('  ✓  right-click "Call Coda" in Files')
        subprocess.run(['update-desktop-database', ex('~/.local/share/applications')],
                       capture_output=True)
        if C.gnome_hotkey_supported():
            want = bool(C.load_config().get('hotkey', True))
            if C.set_gnome_hotkey(want) and want:
                say(f'  ✓  keyboard shortcut {C.HOTKEY_LABEL} opens Coda (your folders)')
    else:
        plist = ex('~/Library/LaunchAgents/com.coda.plist')
        _write(plist, f'''<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>Label</key><string>com.coda.tray</string>
  <key>ProgramArguments</key><array>
    <string>{C.python_bin()}</string><string>{os.path.join(C.CODE_DIR, "coda-tray.py")}</string>
  </array>
  <key>RunAtLoad</key><{"false" if args.no_autostart else "true"}/>
  <key>KeepAlive</key><dict><key>SuccessfulExit</key><false/></dict>
  <key>StandardErrorPath</key><string>{H}/.coda-error.log</string>
</dict></plist>
''')
        for label in OLD_MAC_LABELS:   # leftovers still running from old versions
            mac_unload(label=label)
        mac_load(plist)
        # ~/Applications/Coda.app (Spotlight, Launchpad): opens Coda's window
        # and starts the C icon if it isn't running. Built with osacompile so
        # macOS treats it as a real app (a bare shell-script bundle can open
        # in Script Editor instead).
        import shlex
        app_root = ex('~/Applications/Coda.app')
        shutil.rmtree(app_root, ignore_errors=True)
        cmd = (f'nohup {shlex.quote(C.python_bin())} '
               f'{shlex.quote(os.path.join(C.CODE_DIR, "coda-tray.py"))} --open >/dev/null 2>&1 &')
        script = 'do shell script "' + cmd.replace('\\', '\\\\').replace('"', '\\"') + '"'
        built = subprocess.run(['osacompile', '-o', app_root, '-e', script],
                               capture_output=True).returncode == 0
        if built:
            subprocess.run(['plutil', '-replace', 'LSUIElement', '-bool', 'YES',
                            os.path.join(app_root, 'Contents', 'Info.plist')], capture_output=True)
            subprocess.run(['plutil', '-replace', 'CFBundleIdentifier', '-string', 'com.sebamuhr.coda',
                            os.path.join(app_root, 'Contents', 'Info.plist')], capture_output=True)
            icns = os.path.join(app_root, 'Contents', 'Resources', 'applet.icns')
            png = os.path.join(app_root, 'Contents', 'Resources', 'coda.png')
            try:   # the C as the app icon
                write_icon_png(png)
                subprocess.run(['sips', '-s', 'format', 'icns', png, '--out', icns], capture_output=True)
                os.remove(png)
            except Exception:
                pass
        else:   # no osacompile (shouldn't happen): the old shell-script bundle
            app = os.path.join(app_root, 'Contents')
            _write(os.path.join(app, 'MacOS', 'Coda'), f'#!/bin/bash\nexec {tray} --open\n', 0o755)
            _write(os.path.join(app, 'Info.plist'), '''<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>CFBundleName</key><string>Coda</string>
  <key>CFBundleIdentifier</key><string>com.sebamuhr.coda</string>
  <key>CFBundleExecutable</key><string>Coda</string>
  <key>CFBundlePackageType</key><string>APPL</string>
  <key>LSUIElement</key><true/>
</dict></plist>
''')
        subprocess.run(['/System/Library/Frameworks/CoreServices.framework/Frameworks/'
                        'LaunchServices.framework/Support/lsregister', '-f', app_root], capture_output=True)
        say('  ✓  login item and ~/Applications/Coda.app')
    if C.claim_supporter():
        say('  ✓  thank you for supporting Coda ♥')
    C.write_install(C.CODE_DIR, managed=os.path.realpath(C.CODE_DIR) == os.path.realpath(C.MANAGED_APP_DIR))
    path_dirs = os.environ.get('PATH', '').split(os.pathsep)
    if not C.WINDOWS and C.BIN_DIR not in path_dirs:
        if C.PLATFORM == 'Darwin':   # logging out doesn't help on a Mac
            say('  ⚠  ~/.local/bin is not on your PATH yet, so `coda` only works with its full path.\n'
                '     To fix it for good, run:\n'
                "       echo 'export PATH=\"$HOME/.local/bin:$PATH\"' >> ~/.zprofile && source ~/.zprofile")
        else:
            say('  ⚠  ~/.local/bin is not on your PATH yet — log out and in, or add it to your shell rc.')


def cmd_install(args):
    exe = C.find_engine(args.agent)
    label = C.ENGINES[args.agent]["label"]
    if exe:
        say(f'{label} is already installed: {exe}')
    else:
        if args.agent == 'aider':
            exe = C.install_aider(log=say)
        else:
            cmd = C.install_command(args.agent)
            say(f'Installing {label}…\nRunning: {cmd}\n')
            shell = ([shutil.which('pwsh') or 'powershell', '-NoProfile', '-Command', cmd] if C.WINDOWS
                     else [os.environ.get('SHELL') or '/bin/bash', '-lc', cmd])
            subprocess.run(shell)
            exe = C.find_engine(args.agent)
        if exe:
            say(f'\n✓ {label} installed: {exe}')
        else:
            say(f'\ncoda: {label} could not be installed. See {C.ENGINES[args.agent]["url"]}')
    if getattr(args, 'wait', False):   # opened from Coda's window: let the user read it
        try:
            input('\nPress Enter to close this window. ')
        except EOFError:
            pass
    if not exe:
        sys.exit(1)


# ── coda doctor ───────────────────────────────────────────────────────
def cmd_doctor(_args):
    inst = C.read_install()
    say(f'Coda {C.VERSION}')
    say(f'  code      : {C.CODE_DIR}' + ('  (git checkout)' if C.is_git_checkout(C.CODE_DIR) else ''))
    say(f'  installed : {inst.get("code_dir", "— (not installed)")}')
    say(f'  config    : {C.CONFIG_FILE}' + ('' if os.path.exists(C.CONFIG_FILE) else '  (missing)'))
    say(f'  python    : {C.python_bin()}')
    cfg = C.load_config()
    eng = cfg.get('engine', C.DEFAULT_CONFIG['engine'])
    say(f'  agent     : {C.ENGINES.get(eng, {}).get("label", eng)} → {C.find_engine(eng) or "NOT FOUND"}')
    say(f'  available : {", ".join(C.ENGINES[e]["label"] for e in C.installed_engines()) or "none"}')
    say(f'  command   : {C.BIN_LAUNCHER if os.path.exists(C.BIN_LAUNCHER) else "not installed"}')
    pids = coda_pids()
    say(f'  running   : {", ".join(map(str, pids)) if pids else "no"}')
    log = os.path.join(C.HOME, '.coda-error.log')
    if os.path.exists(log):
        try:
            with open(log, errors='replace') as f:
                tail = f.read().rstrip().splitlines()[-8:]
            say(f'  last error ({log}):')
            for line in tail:
                say(f'      {line}')
        except OSError:
            pass
    problems = []
    if inst.get('code_dir') and os.path.realpath(inst['code_dir']) != os.path.realpath(C.CODE_DIR):
        problems.append(f'this copy ({C.CODE_DIR}) is not the installed one ({inst["code_dir"]})')
    for d in LEGACY_APP_DIRS:
        if os.path.isdir(ex(d)) and os.path.realpath(ex(d)) != os.path.realpath(C.CODE_DIR):
            problems.append(f'extra copy of Coda at {d}')
    for p in (LEGACY_LINUX if C.PLATFORM == 'Linux' else LEGACY_MAC if C.PLATFORM == 'Darwin' else []):
        if os.path.exists(ex(p)):
            problems.append(f'leftover from an old version: {p}')
    if C.WINDOWS and inst.get('code_dir'):
        import coda_windows as W
        if not W.context_menu_installed():
            problems.append('the right-click "Call Coda" entry is missing')
        if not W.on_path(C.BIN_DIR):
            problems.append('the coda command is not on your PATH')
    for rc in SHELL_RCS:
        try:
            if any(l.lstrip().startswith('alias coda=') for l in open(ex(rc))):
                problems.append(f'old "coda" alias in {rc} (stores your API key in plain text)')
        except OSError:
            pass
    for p in LEGACY_RUNTIME:
        if os.path.exists(p):
            problems.append(f'stale lock/marker from an old version: {p}')
    if problems:
        say('\nProblems:')
        for p in problems:
            say(f'  ✗  {p}')
        say('\nFix with:  coda integrate   (removes leftovers and duplicates)')
    else:
        say('\n✓ No problems found.')


# ── coda update ───────────────────────────────────────────────────────
def cmd_update(args):
    if C.is_git_checkout(C.CODE_DIR):
        r = subprocess.run(['git', 'pull', '--ff-only'], cwd=C.CODE_DIR,
                           capture_output=True, text=True)
        say((r.stdout + r.stderr).strip())
        if r.returncode:
            sys.exit(1)
    else:
        url = f'https://github.com/{C.REPO}/archive/refs/heads/{args.branch}.tar.gz'
        say(f'Downloading {url} …')
        tmp = tempfile.mkdtemp(prefix='coda-update-')
        try:
            tgz = os.path.join(tmp, 'coda.tar.gz')
            urllib.request.urlretrieve(url, tgz)
            with tarfile.open(tgz) as t:
                t.extractall(tmp, filter='data')
            src = next(p for p in glob.glob(os.path.join(tmp, '*')) if os.path.isdir(p))
            if not os.path.exists(os.path.join(src, 'coda.py')):
                sys.exit('coda: download does not look like Coda — update aborted')
            if C.WINDOWS:
                # Windows often refuses to rename a folder (antivirus or the
                # search indexer has a file open), so copy the new files over
                # the old ones instead. The tray is stopped first, and started
                # again whatever happens, so Coda never stays gone.
                stop_coda()
                try:
                    _copy_over(src, C.CODE_DIR)
                except Exception:
                    spawn_gui('coda-tray.py')
                    raise
            else:
                old = C.CODE_DIR + '.old'
                shutil.rmtree(old, ignore_errors=True)
                os.rename(C.CODE_DIR, old)
                shutil.move(src, C.CODE_DIR)
                shutil.rmtree(old, ignore_errors=True)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    # Re-run integration from the *new* code, then restart the tray.
    r = subprocess.run(C.coda_command() + ['integrate', '--no-cleanup'], check=False,
                       capture_output=True, text=True,
                       creationflags=0x08000000 if C.WINDOWS else 0)   # no console window
    if (r.stdout or r.stderr).strip():
        say((r.stdout + r.stderr).rstrip())
    if args.restart and (stop_coda() or C.WINDOWS):
        spawn_gui('coda-tray.py')
    say('✓ Coda is up to date.')


def _copy_over(src, dst):
    """Make dst hold exactly src's files, overwriting in place."""
    keep = set()
    for root, _dirs, files in os.walk(src):
        rel = os.path.relpath(root, src)
        os.makedirs(os.path.join(dst, rel), exist_ok=True)
        for f in files:
            shutil.copy2(os.path.join(root, f), os.path.join(dst, rel, f))
            keep.add(os.path.normcase(os.path.normpath(os.path.join(rel, f))))
    for root, _dirs, files in os.walk(dst):
        if '__pycache__' in root.split(os.sep):
            continue
        rel = os.path.relpath(root, dst)
        for f in files:
            if os.path.normcase(os.path.normpath(os.path.join(rel, f))) not in keep:
                try:
                    os.remove(os.path.join(root, f))
                except OSError:
                    pass


# ── coda uninstall ────────────────────────────────────────────────────
def cmd_uninstall(args):
    yes = True if args.yes else None
    say('Uninstalling Coda…')
    stopped = stop_coda()
    if stopped:
        say(f'  ✓  stopped running Coda ({len(stopped)} process{"es" if len(stopped) != 1 else ""})')

    if C.WINDOWS:
        import coda_windows as W
        if W.remove_context_menu():
            say('  ✓  removed the right-click "Call Coda" entry')
        if W.set_autostart(False):
            say('  ✓  removed start on login')
        if W.remove_start_menu_shortcut():
            say('  ✓  removed the Start menu shortcut')
        if W.remove_from_path(C.BIN_DIR):
            say('  ✓  removed the coda command from your PATH')
    for p in (LINUX_FILES if C.PLATFORM == 'Linux' else MAC_FILES if C.PLATFORM == 'Darwin' else []):
        if C.PLATFORM == 'Darwin' and p.endswith('.plist'):
            mac_unload(ex(p), label='com.coda.tray')
        if remove_path(ex(p)):
            say(f'  ✓  removed {p}')
    if C.PLATFORM == 'Linux':
        subprocess.run(['nautilus', '-q'], capture_output=True)
        if C.gnome_hotkey_installed() and C.set_gnome_hotkey(False):
            say(f'  ✓  removed the {C.HOTKEY_LABEL} keyboard shortcut')
    for r in strip_shell_aliases():
        say(f'  ✓  cleaned {r}')
    try:
        if C.LAUNCHER_TAG in open(C.BIN_LAUNCHER).read():
            os.remove(C.BIN_LAUNCHER)
            say(f'  ✓  removed {C.BIN_LAUNCHER.replace(H, "~")}')
    except OSError:
        pass

    if not args.keep_config and confirm(
            f'Remove your settings ({C.CONFIG_DIR.replace(H, "~")})?', default=True, assume=yes):
        if remove_path(C.CONFIG_DIR):
            say(f'  ✓  removed {C.CONFIG_DIR.replace(H, "~")}')

    legacy_aider = ex('~/aider-env')
    if os.path.isdir(legacy_aider) and confirm(
            'Remove ~/aider-env (the coding engine from older Coda versions)?',
            default=True, assume=yes):
        shutil.rmtree(legacy_aider)
        say('  ✓  removed ~/aider-env')

    for p in LEGACY_RUNTIME + [C.RUNTIME_DIR]:
        remove_path(p)

    for d in LEGACY_APP_DIRS:
        path = ex(d)
        if os.path.isdir(path) and not C.is_git_checkout(path):
            shutil.rmtree(path)
            say(f'  ✓  removed {d}')

    # The data dir holds the venvs and (for normal installs) the app itself.
    # A developer's git checkout is never deleted.
    code_is_managed = os.path.realpath(C.CODE_DIR).startswith(os.path.realpath(C.DATA_DIR) + os.sep)
    if C.WINDOWS and os.path.isdir(C.DATA_DIR):
        # We are running from inside it; it is deleted a few seconds after we exit.
        import coda_windows as W
        W.remove_dir_after_exit(C.DATA_DIR)
        say(f'  ✓  removing {C.DATA_DIR.replace(H, "~")} (finishes a few seconds after this window closes)')
    elif remove_path(C.DATA_DIR):
        say(f'  ✓  removed {C.DATA_DIR.replace(H, "~")}')
    kept = [d for d in [C.CODE_DIR] + [ex(x) for x in LEGACY_APP_DIRS]
            if not code_is_managed or d != C.CODE_DIR]
    for d in kept:
        if os.path.isdir(d) and C.is_git_checkout(d):
            say(f'  •  kept your git checkout {d} — delete it yourself if you no longer need it')
    say('\n✓ Coda has been uninstalled.')


def main():
    if C.WINDOWS:
        # Windows pipes use an old code page that has no ✓; never crash on it.
        for stream in (sys.stdout, sys.stderr):
            try:
                stream.reconfigure(errors='replace')
            except (AttributeError, ValueError):
                pass
    ap = argparse.ArgumentParser(prog='coda', description='Coda — open your AI coding agent in any folder')
    sub = ap.add_subparsers(dest='cmd')
    p = sub.add_parser('code', help='coding session in this terminal')
    p.add_argument('folder', nargs='?')
    p.add_argument('--engine', help='coding agent for this session: ' + ', '.join(C.ENGINES))
    p.add_argument('--keep-open', action='store_true', help=argparse.SUPPRESS)
    p.add_argument('-c', '--continue', dest='resume', action='store_true',
                   help="continue the agent's last conversation in this folder")
    p.set_defaults(fn=cmd_code)
    p = sub.add_parser('open', help='coding session in a new terminal window')
    p.add_argument('folder', nargs='?')
    p.add_argument('-c', '--continue', dest='resume', action='store_true',
                   help="continue the agent's last conversation in that folder")
    p.set_defaults(fn=cmd_open)
    for name, script, text in (('tray', 'coda-tray.py', 'start the tray icon'),
                               ('prefs', 'coda-preferences.py', 'open Preferences'),
                               ('launch', 'coda-launcher.py',
                                'pinned and recent folders (same as Ctrl+Alt+C)')):
        sub.add_parser(name, help=text).set_defaults(fn=lambda a, s=script: spawn_gui(s))
    p = sub.add_parser('install', help='install a coding agent (e.g. coda install aider)')
    p.add_argument('agent', choices=list(C.ENGINES))
    p.add_argument('--wait', action='store_true', help=argparse.SUPPRESS)
    p.set_defaults(fn=cmd_install)
    p = sub.add_parser('integrate', help='create launcher, autostart and right-click menu')
    p.add_argument('--yes', action='store_true')
    p.add_argument('--no-autostart', action='store_true')
    p.add_argument('--no-cleanup', action='store_true')
    p.set_defaults(fn=cmd_integrate)
    sub.add_parser('doctor', help='check the installation').set_defaults(fn=cmd_doctor)
    p = sub.add_parser('update', help='update Coda')
    p.add_argument('--branch', default='main')
    p.add_argument('--no-restart', dest='restart', action='store_false')
    p.set_defaults(fn=cmd_update)
    p = sub.add_parser('uninstall', help='remove Coda completely')
    p.add_argument('--yes', action='store_true', help='do not ask')
    p.add_argument('--keep-config', action='store_true')
    p.set_defaults(fn=cmd_uninstall)
    sub.add_parser('version').set_defaults(fn=lambda a: say(f'Coda {C.VERSION}'))
    argv = sys.argv[1:]
    if argv and argv[0] in ('-c', '--continue'):   # `coda -c` = continue right here
        argv = ['code'] + argv
    args = ap.parse_args(argv)
    if not args.cmd:
        args = ap.parse_args(['code'])
    args.fn(args)


if __name__ == '__main__':
    try:
        main()
    except Exception:
        # Call Coda runs without a window on Windows, so an error would vanish:
        # keep it where `coda doctor` and the user can find it.
        import datetime
        import traceback
        try:
            with open(os.path.join(C.HOME, '.coda-error.log'), 'a') as f:
                f.write(f'\n--- {datetime.datetime.now()}  coda {" ".join(sys.argv[1:])} ---\n')
                traceback.print_exc(file=f)
        except OSError:
            pass
        raise
