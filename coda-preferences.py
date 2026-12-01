#!/usr/bin/python3
import tkinter as tk
from tkinter import ttk, messagebox
import os
import time
import subprocess
import threading

import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import coda_common as C
import coda_ui as UI

PROVIDERS       = C.PROVIDERS
PROVIDER_MODELS = C.PROVIDER_MODELS

PROVIDER_KEY_LABEL = {
    "Ollama (local)": None,
    "Gemini":         "Google AI Studio API Key",
    "OpenAI":         "OpenAI API Key",
    "Claude":         "Anthropic API Key",
}

PROVIDER_KEY_HELP = {
    "Gemini": ("Get a free key at aistudio.google.com", "https://aistudio.google.com/apikey"),
    "OpenAI": ("Get a key at platform.openai.com",      "https://platform.openai.com/api-keys"),
    "Claude": ("Get a key at console.anthropic.com",    "https://console.anthropic.com/settings/keys"),
}

def set_link(label, text, url=None):
    """Turn a label into a clickable link (or back into plain grey text)."""
    import webbrowser
    label.unbind('<Button-1>')
    if url:
        label.config(text=text, style='Link.TLabel', cursor='hand2')
        label.bind('<Button-1>', lambda e: webbrowser.open(url))
    else:
        label.config(text=text, style='Dim.TLabel', cursor='')



STATUS_STYLE = {'gray': 'Dim.TLabel', 'green': 'Ok.TLabel', 'red': 'Error.TLabel'}

load_config = C.load_config
save_config = C.save_config

# ─────────────────────────────────────────────
class PreferencesApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Coda — Preferences")
        self.root.resizable(True, True)
        self.cfg = load_config()
        self.col = UI.apply(root, self.cfg.get('theme', 'light'))
        UI.set_icon(root)
        self._build_ui()
        self._load_values()
        self.root.after(50, self._fit_window)

    def _fit_window(self):
        """Grow the window so every tab's content is fully visible (never shrink
        it below what the user chose, never taller than the screen)."""
        self.root.update_idletasks()
        need_w = self.root.winfo_reqwidth()
        need_h = self.root.winfo_reqheight()
        max_h = self.root.winfo_screenheight() - 80
        w = max(self.root.winfo_width(), need_w, 560)
        h = min(max(self.root.winfo_height(), need_h), max_h)
        if (w, h) != (self.root.winfo_width(), self.root.winfo_height()):
            self.root.geometry(f"{w}x{h}")
        self.root.minsize(min(need_w, w), min(need_h, max_h))

    def _build_ui(self):
        # Pack button bar first so it's always anchored to the bottom
        btn_frame = ttk.Frame(self.root)
        btn_frame.pack(side='bottom', fill='x', padx=UI.PAD, pady=(10, 12))
        ttk.Button(btn_frame, text='Save', command=self._save, style='Accent.TButton',
                   width=12).pack(side='right')
        ttk.Button(btn_frame, text='Cancel', command=self.root.destroy, width=10).pack(side='right', padx=6)

        UI.header(self.root, 'Preferences', f'Coda {C.VERSION}')
        nb = ttk.Notebook(self.root)
        nb.pack(fill='both', expand=True, padx=UI.PAD, pady=(4, 0))

        self.tab_ai    = ttk.Frame(nb, padding=16)
        self.tab_gen   = ttk.Frame(nb, padding=16)

        nb.add(self.tab_ai,    text='  Call Coda  ')
        nb.add(self.tab_gen,   text='  General  ')

        self._build_ai_tab()
        self._build_general_tab()

    # ── AI Provider tab ──────────────────────────────
    def _build_ai_tab(self):
        f = self.tab_ai

        ttk.Label(f, text="Coding agent", style='Section.TLabel').grid(row=0, column=0, columnspan=2, sticky='w', pady=(0, 6))
        ttk.Label(f, text="Opens when you right-click a folder → Call Coda, or run 'coda'.",
                  style='Dim.TLabel').grid(row=1, column=0, columnspan=2, sticky='w', pady=(0, 8))

        ttk.Label(f, text="Agent:").grid(row=2, column=0, sticky='w', pady=4)
        self.var_engine = tk.StringVar()
        self._engine_labels = {v['label']: k for k, v in C.ENGINES.items()}
        self.cb_engine = ttk.Combobox(f, textvariable=self.var_engine, state='readonly', width=28,
                                      values=list(self._engine_labels))
        self.cb_engine.grid(row=2, column=1, sticky='ew', pady=4)
        self.cb_engine.bind('<<ComboboxSelected>>', self._on_engine_change)
        self.lbl_engine_status = ttk.Label(f, text="", style='Dim.TLabel', wraplength=440, justify='left')
        self.lbl_engine_status.grid(row=3, column=0, columnspan=2, sticky='w', pady=(0, 8))

        # Aider-only settings (other agents handle their own login and model)
        self.aider_box = ttk.LabelFrame(f, text=" Aider settings ", padding=10)
        self.aider_box.grid(row=4, column=0, columnspan=2, sticky='ew')
        a = self.aider_box

        ttk.Label(a, text="Provider:").grid(row=1, column=0, sticky='w', pady=4)
        self.var_provider = tk.StringVar()
        self.cb_provider = ttk.Combobox(a, textvariable=self.var_provider, values=PROVIDERS, state='readonly', width=28)
        self.cb_provider.grid(row=1, column=1, sticky='ew', pady=4)
        self.cb_provider.bind('<<ComboboxSelected>>', self._on_provider_change)

        self.lbl_ip = ttk.Label(a, text="Ollama Server IP:")
        self.lbl_ip.grid(row=2, column=0, sticky='w', pady=4)
        self.var_ip = tk.StringVar()
        self.ent_ip = ttk.Entry(a, textvariable=self.var_ip, width=30)
        self.ent_ip.grid(row=2, column=1, sticky='ew', pady=4)

        ttk.Label(a, text="Model:").grid(row=3, column=0, sticky='w', pady=4)
        self.var_model = tk.StringVar()
        self.cb_model = ttk.Combobox(a, textvariable=self.var_model, width=28)
        self.cb_model.grid(row=3, column=1, sticky='ew', pady=4)

        self.lbl_key = ttk.Label(a, text="API Key:")
        self.lbl_key.grid(row=4, column=0, sticky='w', pady=4)
        self.var_key = tk.StringVar()
        self.ent_key = ttk.Entry(a, textvariable=self.var_key, show='*', width=30)
        self.ent_key.grid(row=4, column=1, sticky='ew', pady=4)

        self.lbl_key_help = ttk.Label(a, text="", style='Dim.TLabel')
        self.lbl_key_help.grid(row=5, column=0, columnspan=2, sticky='w', pady=(0, 6))
        a.columnconfigure(1, weight=1)
        f.columnconfigure(1, weight=1)

    def _engine_key(self):
        return self._engine_labels.get(self.var_engine.get(), 'claude')

    def _on_engine_change(self, event=None):
        key = self._engine_key()
        if key == 'aider':
            self.aider_box.grid()
        else:
            self.aider_box.grid_remove()
        self.lbl_engine_status.config(text="Checking…", style='Dim.TLabel')

        def _check():
            exe = C.find_engine(key)
            info = C.ENGINES[key]
            if exe:
                extra = '' if key == 'aider' else '  It uses its own login and model settings.'
                msg, color = f"✓ Found at {exe}.{extra}", 'green'
            else:
                msg, color = f"✗ {info['label']} is not installed — get it at {info['url']}", 'red'
            self.root.after(0, lambda: self.lbl_engine_status.config(text=msg, style=STATUS_STYLE[color]))
        threading.Thread(target=_check, daemon=True).start()

    def _on_provider_change(self, event=None):
        provider = self.var_provider.get()
        models = PROVIDER_MODELS.get(provider, [])
        self.cb_model['values'] = models
        if models and self.var_model.get() not in models:
            self.var_model.set(models[0])

        key_label = PROVIDER_KEY_LABEL.get(provider)
        key_help  = PROVIDER_KEY_HELP.get(provider, "")

        if provider == "Ollama (local)":
            self.lbl_ip.grid()
            self.ent_ip.grid()
            self.lbl_key.grid_remove()
            self.ent_key.grid_remove()
            set_link(self.lbl_key_help, "")
        else:
            self.lbl_ip.grid_remove()
            self.ent_ip.grid_remove()
            self.lbl_key.config(text=key_label + ":")
            self.lbl_key.grid()
            self.ent_key.grid()
            set_link(self.lbl_key_help, *(key_help or ("",)))

    def _build_general_tab(self):
        f = self.tab_gen

        ttk.Label(f, text="General Settings", style='Section.TLabel').grid(row=0, column=0, columnspan=2, sticky='w', pady=(0,10))

        ttk.Label(f, text="Terminal command:").grid(row=2, column=0, sticky='w', pady=4)
        ttk.Label(f, text="coda", style='Mono.TLabel').grid(row=2, column=1, sticky='w', pady=4)
        ttk.Label(f, text="Run 'coda' in any project folder to start a coding session.",
                  style='Dim.TLabel').grid(row=3, column=0, columnspan=2, sticky='w')

        ttk.Label(f, text="Theme:").grid(row=4, column=0, sticky='w', pady=10)
        self.var_theme = tk.StringVar()
        ttk.Combobox(f, textvariable=self.var_theme, values=['Light', 'Dark', 'Auto'],
                     state='readonly', width=14).grid(row=4, column=1, sticky='w', pady=10)
        ttk.Label(f, text="Restart Coda to apply a theme change", style='Dim.TLabel').grid(
            row=5, column=0, columnspan=2, sticky='w')

        ttk.Label(f, text="Shortcut:").grid(row=6, column=0, sticky='w', pady=(14, 4))
        self.var_hotkey = tk.BooleanVar()
        self.chk_hotkey = ttk.Checkbutton(f, text=f"{C.HOTKEY_LABEL} opens your pinned and recent folders",
                                          variable=self.var_hotkey)
        self.chk_hotkey.grid(row=6, column=1, sticky='w', pady=(14, 4))
        hint = "Then: ↑↓ to move, Enter to continue, Ctrl+Enter for a new chat, Ctrl+P to pin."
        if C.PLATFORM == 'Darwin':
            hint = "Not available on macOS yet: use C → Launch Coda."
            self.chk_hotkey.config(state='disabled')
        elif C.PLATFORM == 'Linux' and not C.gnome_hotkey_supported():
            hint = "Needs GNOME. Use C → Launch Coda, or bind 'coda launch' to a key yourself."
            self.chk_hotkey.config(state='disabled')
        ttk.Label(f, text=hint, style='Dim.TLabel').grid(
            row=7, column=0, columnspan=2, sticky='w')

        ttk.Separator(f).grid(row=9, column=0, columnspan=2, sticky='ew', pady=16)

        ttk.Label(f, text="Update", style='Section.TLabel').grid(row=10, column=0, columnspan=2, sticky='w', pady=(0, 6))
        upd_row = ttk.Frame(f)
        upd_row.grid(row=11, column=0, columnspan=2, sticky='w')
        self._update_btn = ttk.Button(upd_row, text='Update Coda', command=self._update_coda, width=16)
        self._update_btn.pack(side='left')
        self._update_status = ttk.Label(upd_row, text='', style='Dim.TLabel')
        self._update_status.pack(side='left', padx=10)
        ttk.Label(f, text="Downloads the latest version from GitHub and restarts.",
                  style='Dim.TLabel').grid(row=12, column=0, columnspan=2, sticky='w', pady=(4, 0))

        ttk.Separator(f).grid(row=13, column=0, columnspan=2, sticky='ew', pady=16)

        ttk.Label(f, text="Uninstall", style='Section.TLabel').grid(row=14, column=0, columnspan=2, sticky='w', pady=(0, 6))
        ttk.Button(f, text='🗑  Uninstall Coda', command=self._uninstall,
                   width=20).grid(row=15, column=0, sticky='w')
        ttk.Label(f, text="Removes Coda, its settings and its shortcuts.",
                  style='Dim.TLabel').grid(row=16, column=0, columnspan=2, sticky='w', pady=(4, 0))

        f.columnconfigure(1, weight=1)

    def _update_coda(self):
        self._update_btn.config(state='disabled')
        self._update_status.config(text='Checking for updates…', style='Dim.TLabel')
        threading.Thread(target=self._do_update, daemon=True).start()

    def _coda(self, *args):
        return [sys.executable, os.path.join(C.CODE_DIR, 'coda.py'), *args]

    def _do_update(self):
        def _ui(text, color):
            self.root.after(0, lambda: self._update_status.config(text=text, style=STATUS_STYLE[color]))
            self.root.after(0, lambda: self._update_btn.config(state='normal'))
        try:
            r = subprocess.run(self._coda('update', '--no-restart'),
                               capture_output=True, text=True, timeout=180,
                               env=dict(os.environ, CODA_CALLER_PID=str(os.getpid())),
                               creationflags=0x08000000 if C.WINDOWS else 0)   # no console window
        except Exception as e:
            return _ui(f'Error: {str(e)[:100]}', 'red')
        out = (r.stdout + r.stderr).strip()
        if r.returncode != 0:
            if C.WINDOWS:   # the update stopped the tray; make sure it is back
                self.root.after(0, self._ensure_tray)
            return _ui(f'Error: {out.splitlines()[-1][:100] if out else "update failed"}', 'red')
        if 'Already up to date' in out:
            return _ui('Already up to date.', 'gray')
        if C.WINDOWS:
            # On Windows the update had to stop the tray, so start the new one
            # now instead of asking (saying "no" would leave Coda closed).
            _ui('Updated! Restarting Coda…', 'green')
            self.root.after(800, self._restart_coda)
            return
        _ui('Updated!', 'green')
        self.root.after(200, self._ask_restart)

    def _ensure_tray(self):
        pid = C.read_tray_pid()
        if not (pid and C.pid_alive(pid) and C.pid_is_python(pid)):
            C.detached_popen([C.python_bin(gui=True), os.path.join(C.CODE_DIR, 'coda-tray.py')])

    def _uninstall(self):
        if not messagebox.askyesno(
                "Uninstall Coda",
                "This will permanently remove:\n\n"
                "  •  Your Coda settings\n"
                "  •  The app launcher, autostart and right-click menu\n"
                "  •  The 'coda' terminal command\n"
                + ("  •  Aider, which Coda installed for you\n" if os.path.isdir(C.AIDER_ENV) else "")
                + "\n"
                "A git checkout of Coda's source code is never deleted.\n\n"
                "This cannot be undone. Are you sure?",
                icon='warning'):
            return
        # The uninstaller stops every Coda process — including this window —
        # so it runs detached and reports back with a desktop notification.
        C.detached_popen(self._coda('uninstall', '--yes'))
        self.root.destroy()

    # ── Load values ───────────────────────────────────
    def _load_values(self):
        c = self.cfg
        engine = c.get('engine', C.DEFAULT_CONFIG['engine'])
        self.var_engine.set(C.ENGINES.get(engine, C.ENGINES['claude'])['label'])
        self._on_engine_change()
        self.var_provider.set(c.get('provider', 'Ollama (local)'))
        self.var_ip.set(c.get('ollama_ip', ''))
        self.var_key.set(c.get('api_key', ''))
        self._on_provider_change()
        self.var_model.set(c.get('model', ''))

        self.var_theme.set(c.get('theme', 'light').capitalize())
        self.var_hotkey.set(bool(c.get('hotkey', True)))

    # ── Save ──────────────────────────────────────────
    def _save(self):
        self.cfg.update({
            "engine":            self._engine_key(),
            "provider":          self.var_provider.get(),
            "ollama_ip":         self.var_ip.get().strip(),
            "model":             self.var_model.get().strip(),
            "api_key":           self.var_key.get().strip(),
            "theme":             self.var_theme.get().lower(),
            "hotkey":            bool(self.var_hotkey.get()),
        })
        if C.PLATFORM == 'Linux' and C.gnome_hotkey_supported():
            C.set_gnome_hotkey(self.cfg['hotkey'])   # Windows: the tray picks it up on restart

        save_config(self.cfg)

        self._ask_restart()

    def _ask_restart(self):
        if messagebox.askyesno(
            "Restart Now",
            "Settings saved.\n\nRestart Coda now to load the changes?",
            default='yes'
        ):
            self._restart_coda()
        else:
            self.root.destroy()

    def _restart_coda(self):
        # Stop the running tray, wait until it has really gone (so its lock is
        # released), then start a fresh one. Never two trays at once.
        old_pid = C.read_tray_pid()
        if old_pid is None and not C.WINDOWS:
            try:   # trays from before 2.0.1 kept their PID in the lock file
                with open(C.LOCK_FILE) as f:
                    old_pid = int(f.read().strip())
            except (OSError, ValueError):
                pass
        if old_pid and not (C.pid_alive(old_pid) and C.pid_is_python(old_pid)):
            old_pid = None   # stale: that number may belong to another program now
        if old_pid:
            C.terminate(old_pid, tree=False)
            for _ in range(50):
                if not C.pid_alive(old_pid):
                    break
                time.sleep(0.1)
            else:
                C.terminate(old_pid, tree=False, force=True)
                time.sleep(0.5)
        C.detached_popen([C.python_bin(gui=True), os.path.join(C.CODE_DIR, 'coda-tray.py')])
        self.root.destroy()


def main():
    root = tk.Tk()
    app = PreferencesApp(root)
    root.mainloop()

if __name__ == '__main__':
    main()
