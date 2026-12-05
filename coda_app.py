"""Coda's one window, with three tabs:

    Folders   pinned (★) and recent folders: Enter continues the last
              conversation there, Ctrl+Enter starts a new one. Ctrl+Alt+C.
    Agent     the default coding agent, plus folders that open with their
              own agent (e.g. a local Ollama model for one project).
    General   shortcut, update, uninstall.

Only one Coda window is open at a time. Opening it again (Ctrl+Alt+C, the
tray) brings the open one to the front on the asked-for tab.
"""
import os
import subprocess
import sys
import threading
import time
import tkinter as tk
from tkinter import ttk, messagebox

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import coda_common as C
import coda_ui as UI

TABS = ('folders', 'agent', 'general')
LOCK = os.path.join(C.RUNTIME_DIR, 'window.lock')
REQUEST = os.path.join(C.RUNTIME_DIR, 'window.request')   # "bring to front on tab X"

STAR_ON, STAR_OFF = '★', '☆'
BROWSE = 'Browse for a folder…'

PROVIDERS = C.PROVIDERS
PROVIDER_MODELS = C.PROVIDER_MODELS
PROVIDER_KEY_LABEL = {"Ollama (local)": None, "Gemini": "Google AI Studio API Key",
                      "OpenAI": "OpenAI API Key", "Claude": "Anthropic API Key"}
PROVIDER_KEY_HELP = {
    "Gemini": ("Get a free key at aistudio.google.com", "https://aistudio.google.com/apikey"),
    "OpenAI": ("Get a key at platform.openai.com", "https://platform.openai.com/api-keys"),
    "Claude": ("Get a key at console.anthropic.com", "https://console.anthropic.com/settings/keys"),
}
STATUS_STYLE = {'gray': 'Dim.TLabel', 'green': 'Ok.TLabel', 'red': 'Error.TLabel'}
# Settings that the tray reads at start: changing them asks to restart Coda.
RESTART_KEYS = ('engine', 'provider', 'ollama_ip', 'model', 'api_key', 'hotkey')


def engine_label(key):
    return C.ENGINES.get(key, {}).get('label', key)


def set_link(label, text, url=None):
    """Turn a label into a clickable link (or back into plain grey text)."""
    import webbrowser
    label.unbind('<Button-1>')
    if url:
        label.config(text=text, style='Link.TLabel', cursor='hand2')
        label.bind('<Button-1>', lambda e: webbrowser.open(url))
    else:
        label.config(text=text, style='Dim.TLabel', cursor='')


# ── One window at a time ──────────────────────────────────────────────
_lock_fp = None


def _already_open():
    global _lock_fp
    C.ensure_private_dir(C.RUNTIME_DIR)
    _lock_fp = open(LOCK, 'a+')
    try:
        if C.WINDOWS:
            import msvcrt
            _lock_fp.seek(0)
            msvcrt.locking(_lock_fp.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(_lock_fp, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        return True
    return False


# ══════════════════════════════════════════════════════════════════════
class CodaWindow:
    def __init__(self, root, tab='folders'):
        self.root = root
        try:
            C.import_agent_history()   # first run: folders your agents already know
        except Exception:
            pass
        self.cfg = C.load_config()
        self.folder_engines = dict(self.cfg.get('folder_engines') or {})
        self.col = UI.apply(root)
        UI.set_icon(root)
        root.title('Coda')
        self.rows = []    # Folders tab: [(kind, folder, pinned)]

        ttk.Style(root).configure('Treeview', rowheight=UI.row_height(root))
        self._build()
        self._load_values()
        self.refresh_folders()
        self.refresh_folder_agents()
        self.select_tab(tab)
        UI.center(root)
        self._to_front()
        root.after(400, self._poll_requests)

    # ── frame ─────────────────────────────────────────────────────────
    def _build(self):
        r = self.root
        self.buttons = ttk.Frame(r)
        ttk.Button(self.buttons, text='Save', command=self._save, style='Accent.TButton',
                   width=12).pack(side='right')
        ttk.Button(self.buttons, text='Cancel', command=r.destroy, width=10).pack(side='right', padx=6)

        self.nb = ttk.Notebook(r)
        self.nb.pack(fill='both', expand=True, padx=UI.PAD, pady=(UI.PAD, 0))
        self.tab_folders = ttk.Frame(self.nb, padding=(12, 12, 12, 8))
        self.tab_agent = ttk.Frame(self.nb, padding=16)
        self.tab_general = ttk.Frame(self.nb, padding=16)
        self.nb.add(self.tab_folders, text='  Folders  ')
        self.nb.add(self.tab_agent, text='  Agent  ')
        self.nb.add(self.tab_general, text='  General  ')
        self._build_folders()
        self._build_agent()
        self._build_general()
        self.nb.bind('<<NotebookTabChanged>>', self._on_tab)
        r.bind('<Escape>', lambda e: r.destroy())
        r.minsize(620, 480)

    def select_tab(self, name):
        tab = {'folders': self.tab_folders, 'agent': self.tab_agent,
               'general': self.tab_general}.get(name, self.tab_folders)
        self.nb.select(tab)
        self._on_tab()

    def _on_tab(self, event=None):
        on_folders = self.nb.select() == str(self.tab_folders)
        # Folders act at once; Agent and General have Save / Cancel.
        if on_folders:
            self.buttons.pack_forget()
            self.root.after(10, self.entry.focus_set)
        else:
            self.buttons.pack(side='bottom', fill='x', padx=UI.PAD, pady=(10, 12), before=self.nb)

    def _to_front(self):
        r = self.root
        r.deiconify()
        r.attributes('-topmost', True)
        r.after(300, lambda: r.attributes('-topmost', False))
        r.lift()
        r.focus_force()

    def _poll_requests(self):
        """Another Ctrl+Alt+C / Preferences while open: come to the front."""
        try:
            with open(REQUEST) as f:
                tab = f.read().strip()
            os.remove(REQUEST)
            self.select_tab(tab)
            self.refresh_folders()
            self._to_front()
        except OSError:
            pass
        self.root.after(400, self._poll_requests)

    # ══ Folders tab ═══════════════════════════════════════════════════
    def _build_folders(self):
        f = self.tab_folders
        c = self.col
        self.var_filter = tk.StringVar()
        self.var_filter.trace_add('write', lambda *_: self.refresh_folders())
        self.entry = ttk.Entry(f, textvariable=self.var_filter, font=UI.FONT_LIST)
        self.entry.pack(fill='x')
        self.hint = tk.Label(self.entry, text='Type to filter…', bg=c['field'], fg=c['dim'],
                             font=UI.FONT)
        self.hint.place(x=7, rely=0.5, anchor='w')
        self.hint.bind('<Button-1>', lambda e: self.entry.focus_set())

        box = ttk.Frame(f)
        box.pack(fill='both', expand=True, pady=8)
        self.tree = ttk.Treeview(box, columns=('pin', 'name', 'agent'), show='', height=12,
                                 selectmode='browse')
        self.tree.column('pin', width=34, minwidth=34, stretch=False, anchor='center')
        self.tree.column('name', width=330, anchor='w')
        self.tree.column('agent', width=150, anchor='e')
        self.tree.tag_configure('browse', foreground=c['dim'])
        self.tree.pack(side='left', fill='both', expand=True)
        sb = ttk.Scrollbar(box, orient='vertical', command=self.tree.yview)
        sb.pack(side='right', fill='y')
        self.tree.config(yscrollcommand=sb.set)

        self.status = ttk.Label(f, text='', style='Dim.TLabel', anchor='w')
        self.status.pack(fill='x')
        ttk.Label(f, text='Enter continue   Ctrl+Enter new   Ctrl+1…9 open   ☆ or Ctrl+P pin   '
                          'Del remove   Ctrl+O browse   Esc close', style='Dim.TLabel').pack(fill='x', pady=(2, 0))

        for w in (self.entry, self.tree):
            w.bind('<Return>', lambda e: self.activate(resume=True))
            w.bind('<KP_Enter>', lambda e: self.activate(resume=True))
            w.bind('<Control-Return>', lambda e: self.activate(resume=False))
            w.bind('<Control-KP_Enter>', lambda e: self.activate(resume=False))
            w.bind('<Control-p>', lambda e: self.toggle_pin())
            w.bind('<Control-P>', lambda e: self.toggle_pin())
            w.bind('<Control-o>', lambda e: self.browse())
            w.bind('<Control-O>', lambda e: self.browse())
        self.entry.bind('<Down>', lambda e: self.move(1))
        self.entry.bind('<Up>', lambda e: self.move(-1))
        self.entry.bind('<Next>', lambda e: self.move(8))
        self.entry.bind('<Prior>', lambda e: self.move(-8))
        self.entry.bind('<Delete>', self._entry_delete)
        self.tree.bind('<Delete>', lambda e: self.forget())
        self.tree.bind('<Button-1>', self._on_click)
        self.tree.bind('<Double-Button-1>', lambda e: self.activate(resume=True))
        self.tree.bind('<Button-3>', self._context_menu)
        self.tree.bind('<Motion>', self._on_motion)
        self.tree.bind('<<TreeviewSelect>>', lambda e: self._show_path())
        for i in range(1, 10):   # Ctrl+1 … Ctrl+9: continue in the nth folder
            self.root.bind(f'<Control-Key-{i}>', lambda e, i=i: self.open_nth(i))

    def refresh_folders(self, keep=None):
        q = self.var_filter.get().strip().lower()
        if self.var_filter.get():
            self.hint.place_forget()
        else:
            self.hint.place(x=7, rely=0.5, anchor='w')
        cfg = dict(self.cfg, folder_engines=self.folder_engines)
        entries = C.history_entries()
        if q:
            entries = [(f, p) for f, p in entries if q in f.lower()]
        labels = C.folder_labels([f for f, _ in entries])
        self.tree.delete(*self.tree.get_children())
        self.rows = []
        for (folder, pinned), name in zip(entries, labels):
            iid = str(len(self.rows))
            self.tree.insert('', 'end', iid=iid, values=(
                STAR_ON if pinned else STAR_OFF, name, engine_label(C.engine_for(folder, cfg))))
            self.rows.append(('folder', folder, pinned))
        self.tree.insert('', 'end', iid=str(len(self.rows)), values=('', BROWSE, ''), tags=('browse',))
        self.rows.append(('browse', None, False))
        idx = 0
        if keep:
            idx = next((i for i, (_, f, _) in enumerate(self.rows)
                        if f and C._norm(f) == C._norm(keep)), 0)
        self.select(idx)

    def select(self, i):
        if not self.rows:
            return
        i = max(0, min(len(self.rows) - 1, i))
        self.tree.selection_set(str(i))
        self.tree.focus(str(i))
        self.tree.see(str(i))
        self._show_path()

    def current(self):
        sel = self.tree.selection()
        i = int(sel[0]) if sel else -1
        return self.rows[i] if 0 <= i < len(self.rows) else (None, None, False)

    def move(self, d):
        sel = self.tree.selection()
        self.select((int(sel[0]) if sel else 0) + d)
        return 'break'

    def _show_path(self):
        kind, folder, pinned = self.current()
        if kind == 'folder':
            agent = engine_label(C.engine_for(folder, dict(self.cfg, folder_engines=self.folder_engines)))
            self.status.config(text=f'{C.short_path(folder)}   ·  opens with {agent}')
        elif len(self.rows) <= 1:
            self.status.config(text='Folders you open with Coda will show up here.')
        else:
            self.status.config(text='Pick any folder on this computer')

    def _on_click(self, e):
        # A click on the star pins / unpins; anywhere else just selects.
        row = self.tree.identify_row(e.y)
        if row and self.tree.identify_column(e.x) == '#1':
            self.tree.selection_set(row)
            self.toggle_pin()
            return 'break'

    def _on_motion(self, e):
        on_star = self.tree.identify_column(e.x) == '#1' and self.tree.identify_row(e.y) and \
            self.rows[int(self.tree.identify_row(e.y))][0] == 'folder'
        self.tree.config(cursor='hand2' if on_star else '')

    def activate(self, resume=True):
        kind, folder, _ = self.current()
        if kind == 'folder':
            self.open(folder, resume)
        elif kind == 'browse':
            self.browse()
        return 'break'

    def open_nth(self, i):
        if self.nb.select() != str(self.tab_folders):
            return None
        folders = [r for r in self.rows if r[0] == 'folder']
        if i <= len(folders):
            self.open(folders[i - 1][1], resume=True)
        return 'break'

    def open(self, folder, resume=False):
        try:
            C.open_session_window(folder, resume=resume)
        except Exception as e:
            self.status.config(text=f'Could not open: {e}', style='Error.TLabel')
            return
        self.root.destroy()

    def browse(self):
        folder = UI.pick_folder(self.root)
        if folder:
            self.open(os.path.normpath(folder))
        else:
            self.entry.focus_set()
        return 'break'

    def toggle_pin(self):
        kind, folder, pinned = self.current()
        if kind == 'folder':
            C.set_pinned(folder, not pinned)
            self.refresh_folders(keep=folder)
        return 'break'

    def forget(self):
        kind, folder, _ = self.current()
        if kind == 'folder':
            i = int(self.tree.selection()[0])
            C.forget_folder(folder)
            self.refresh_folders()
            self.select(i)
        return 'break'

    def _entry_delete(self, e):
        # Delete edits the filter while there is text; otherwise removes the folder.
        return None if self.var_filter.get() else self.forget()

    def _context_menu(self, e):
        row = self.tree.identify_row(e.y)
        if not row:
            return
        self.tree.selection_set(row)
        kind, folder, pinned = self.current()
        if kind != 'folder':
            return
        m = tk.Menu(self.root, tearoff=0)
        m.add_command(label='Continue last conversation', command=lambda: self.open(folder, True))
        m.add_command(label='New conversation', command=lambda: self.open(folder, False))
        m.add_separator()
        m.add_command(label='Unpin' if pinned else 'Pin', command=self.toggle_pin)
        agents = tk.Menu(m, tearoff=0)
        self._menu_agent = tk.StringVar(value=self._own_engine(folder) or '')
        agents.add_radiobutton(label=f'Default ({engine_label(self._engine_key())})', value='',
                               variable=self._menu_agent,
                               command=lambda: self.set_folder_engine(folder, None))
        for key in C.ENGINES:
            agents.add_radiobutton(label=engine_label(key), value=key, variable=self._menu_agent,
                                   command=lambda k=key: self.set_folder_engine(folder, k))
        m.add_cascade(label='Agent for this folder', menu=agents)
        m.add_separator()
        m.add_command(label='Remove from list', command=self.forget)
        m.tk_popup(e.x_root, e.y_root)

    # ══ Agent tab ═════════════════════════════════════════════════════
    def _build_agent(self):
        f = self.tab_agent
        ttk.Label(f, text='Default agent', style='Section.TLabel').grid(
            row=0, column=0, columnspan=3, sticky='w')
        ttk.Label(f, text="Opens everywhere, unless a folder below has its own agent.",
                  style='Dim.TLabel').grid(row=1, column=0, columnspan=3, sticky='w', pady=(0, 8))
        ttk.Label(f, text='Agent:').grid(row=2, column=0, sticky='w', pady=4)
        self.var_engine = tk.StringVar()
        self._engine_labels = {v['label']: k for k, v in C.ENGINES.items()}
        self.cb_engine = ttk.Combobox(f, textvariable=self.var_engine, state='readonly', width=28,
                                      values=list(self._engine_labels))
        self.cb_engine.grid(row=2, column=1, columnspan=2, sticky='ew', pady=4, padx=(8, 0))
        self.cb_engine.bind('<<ComboboxSelected>>', self._on_engine_change)
        self.lbl_engine_status = ttk.Label(f, text='', style='Dim.TLabel', wraplength=520,
                                           justify='left')
        self.lbl_engine_status.grid(row=3, column=0, columnspan=2, sticky='w', pady=(0, 6))
        # Shown only when the chosen agent isn't installed: one click installs it.
        self.btn_install = ttk.Button(f, text='Install', style='Accent.TButton',
                                      command=self._install_engine)
        self.btn_install.grid(row=3, column=2, sticky='e', pady=(0, 6))
        self.btn_install.grid_remove()

        # Aider-only settings (other agents bring their own login and model)
        self.aider_box = ttk.LabelFrame(f, text=' Aider settings ', padding=10)
        self.aider_box.grid(row=4, column=0, columnspan=3, sticky='ew', pady=(0, 6))
        a = self.aider_box
        ttk.Label(a, text='Provider:').grid(row=1, column=0, sticky='w', pady=4)
        self.var_provider = tk.StringVar()
        self.cb_provider = ttk.Combobox(a, textvariable=self.var_provider, values=PROVIDERS,
                                        state='readonly', width=28)
        self.cb_provider.grid(row=1, column=1, sticky='ew', pady=4)
        self.cb_provider.bind('<<ComboboxSelected>>', self._on_provider_change)
        self.lbl_ip = ttk.Label(a, text='Ollama Server IP:')
        self.lbl_ip.grid(row=2, column=0, sticky='w', pady=4)
        self.var_ip = tk.StringVar()
        self.ent_ip = ttk.Entry(a, textvariable=self.var_ip, width=30)
        self.ent_ip.grid(row=2, column=1, sticky='ew', pady=4)
        ttk.Label(a, text='Model:').grid(row=3, column=0, sticky='w', pady=4)
        self.var_model = tk.StringVar()
        self.cb_model = ttk.Combobox(a, textvariable=self.var_model, width=28)
        self.cb_model.grid(row=3, column=1, sticky='ew', pady=4)
        self.lbl_key = ttk.Label(a, text='API Key:')
        self.lbl_key.grid(row=4, column=0, sticky='w', pady=4)
        self.var_key = tk.StringVar()
        self.ent_key = ttk.Entry(a, textvariable=self.var_key, show='*', width=30)
        self.ent_key.grid(row=4, column=1, sticky='ew', pady=4)
        self.lbl_key_help = ttk.Label(a, text='', style='Dim.TLabel')
        self.lbl_key_help.grid(row=5, column=0, columnspan=2, sticky='w', pady=(0, 6))
        a.columnconfigure(1, weight=1)

        ttk.Separator(f).grid(row=5, column=0, columnspan=3, sticky='ew', pady=12)
        ttk.Label(f, text='Folder agents', style='Section.TLabel').grid(
            row=6, column=0, columnspan=3, sticky='w')
        ttk.Label(f, text='These folders (and their subfolders) open with their own agent.',
                  style='Dim.TLabel').grid(row=7, column=0, columnspan=3, sticky='w', pady=(0, 6))
        box = ttk.Frame(f)
        box.grid(row=8, column=0, columnspan=3, sticky='nsew')
        self.fe_tree = ttk.Treeview(box, columns=('folder', 'agent'), show='headings', height=5,
                                    selectmode='browse')
        self.fe_tree.heading('folder', text='Folder', anchor='w')
        self.fe_tree.heading('agent', text='Agent', anchor='w')
        self.fe_tree.column('folder', width=340, anchor='w')
        self.fe_tree.column('agent', width=150, anchor='w')
        self.fe_tree.pack(side='left', fill='both', expand=True)
        sb = ttk.Scrollbar(box, orient='vertical', command=self.fe_tree.yview)
        sb.pack(side='right', fill='y')
        self.fe_tree.config(yscrollcommand=sb.set)
        self.fe_tree.bind('<<TreeviewSelect>>', self._on_fe_select)
        self.fe_tree.bind('<Delete>', lambda e: self._fe_remove())

        row = ttk.Frame(f)
        row.grid(row=9, column=0, columnspan=3, sticky='ew', pady=(8, 0))
        ttk.Button(row, text='Add folder…', command=self._fe_add).pack(side='left')
        self.btn_fe_remove = ttk.Button(row, text='Remove', command=self._fe_remove)
        self.btn_fe_remove.pack(side='left', padx=6)
        self.var_fe_engine = tk.StringVar()
        self.cb_fe_engine = ttk.Combobox(row, textvariable=self.var_fe_engine, state='readonly',
                                         width=18, values=list(self._engine_labels))
        self.cb_fe_engine.pack(side='right')
        self.cb_fe_engine.bind('<<ComboboxSelected>>', self._on_fe_engine)
        ttk.Label(row, text='Agent:').pack(side='right', padx=(0, 6))
        f.columnconfigure(2, weight=1)
        f.rowconfigure(8, weight=1)

    def _engine_key(self):
        return self._engine_labels.get(self.var_engine.get(), 'claude')

    def _on_engine_change(self, event=None):
        key = self._engine_key()
        if key == 'aider' or 'aider' in self.folder_engines.values():
            self.aider_box.grid()
        else:
            self.aider_box.grid_remove()
        self.lbl_engine_status.config(text='Checking…', style='Dim.TLabel')

        def _check():
            exe = C.find_engine(key)
            info = C.ENGINES[key]
            if exe:
                extra = ('' if key == 'aider' else
                         '  It uses its own settings: models and your Ollama server go in '
                         '~/.config/opencode/opencode.json (see opencode.ai/docs/providers).'
                         if key == 'opencode' else '  It uses its own login and model settings.')
                msg, color = f'✓ Found at {exe}.{extra}', 'green'
            else:
                msg, color = (f"✗ {info['label']} is not installed. Click Install, or run:  "
                              f"{C.install_command(key)}"), 'red'
            self.root.after(0, lambda: (self.btn_install.grid_remove() if exe
                                        else self.btn_install.grid()))
            self.root.after(0, lambda: self.lbl_engine_status.config(text=msg,
                                                                     style=STATUS_STYLE[color]))
        threading.Thread(target=_check, daemon=True).start()
        self.refresh_folders(keep=self.current()[1])

    def _install_engine(self):
        """Agent tab → Install: a terminal window installs the agent, then the
        status is checked again."""
        key = self._engine_key()
        try:
            C.open_install_window(key)
        except Exception as e:
            messagebox.showerror('Coda', str(e), parent=self.root)
            return
        self.lbl_engine_status.config(text=f"Installing {C.ENGINES[key]['label']} in a terminal window… "
                                           "This updates when it's done.", style='Dim.TLabel')
        self.btn_install.grid_remove()

        def _poll(tries=0):
            if self._engine_key() != key:
                return

            def _check():   # find_engine can take seconds: not on the UI thread
                found = C.find_engine(key)
                self.root.after(0, lambda: self._on_engine_change() if found or tries > 200
                                else self.root.after(3000, lambda: _poll(tries + 1)))
            threading.Thread(target=_check, daemon=True).start()
        self.root.after(3000, _poll)

    def _on_provider_change(self, event=None):
        provider = self.var_provider.get()
        models = PROVIDER_MODELS.get(provider, [])
        self.cb_model['values'] = models
        if models and self.var_model.get() not in models:
            self.var_model.set(models[0])
        if provider == 'Ollama (local)':
            self.lbl_ip.grid()
            self.ent_ip.grid()
            self.lbl_key.grid_remove()
            self.ent_key.grid_remove()
            set_link(self.lbl_key_help, '')
        else:
            self.lbl_ip.grid_remove()
            self.ent_ip.grid_remove()
            self.lbl_key.config(text=PROVIDER_KEY_LABEL.get(provider, 'API Key') + ':')
            self.lbl_key.grid()
            self.ent_key.grid()
            set_link(self.lbl_key_help, *(PROVIDER_KEY_HELP.get(provider) or ('',)))

    # folder agents ─────────────────────────────────────────────────────
    def _own_engine(self, folder):
        n = C._norm(folder)
        return next((v for k, v in self.folder_engines.items() if C._norm(k) == n), None)

    def set_folder_engine(self, folder, engine):
        """From the Folders tab (right-click): saved right away."""
        n = C._norm(folder)
        self.folder_engines = {k: v for k, v in self.folder_engines.items() if C._norm(k) != n}
        if engine:
            self.folder_engines[os.path.abspath(folder)] = engine
        cfg = C.load_config()
        cfg['folder_engines'] = self.folder_engines
        C.save_config(cfg)
        self.refresh_folder_agents()
        self.refresh_folders(keep=folder)

    def refresh_folder_agents(self, select=None):
        self.fe_tree.delete(*self.fe_tree.get_children())
        for folder in sorted(self.folder_engines, key=lambda p: C.short_path(p).lower()):
            self.fe_tree.insert('', 'end', iid=folder,
                                values=(C.short_path(folder), engine_label(self.folder_engines[folder])))
        if select and self.fe_tree.exists(select):
            self.fe_tree.selection_set(select)
            self.fe_tree.see(select)
        self._on_fe_select()

    def _on_fe_select(self, event=None):
        sel = self.fe_tree.selection()
        state = 'readonly' if sel else 'disabled'
        self.cb_fe_engine.config(state=state)
        self.btn_fe_remove.config(state='normal' if sel else 'disabled')
        self.var_fe_engine.set(engine_label(self.folder_engines[sel[0]]) if sel else '')

    def _on_fe_engine(self, event=None):
        sel = self.fe_tree.selection()
        if sel:
            self.folder_engines[sel[0]] = self._engine_labels[self.var_fe_engine.get()]
            self.refresh_folder_agents(select=sel[0])
            self._on_engine_change()

    def _fe_add(self):
        folder = UI.pick_folder(self.root, 'Choose a folder for its own agent')
        if not folder:
            return
        folder = os.path.abspath(folder)
        if not self._own_engine(folder):
            # Start with an agent other than the default: that's why you add one.
            default = self._engine_key()
            others = [e for e in C.installed_engines() if e != default] or \
                     [e for e in C.ENGINES if e != default]
            self.folder_engines[folder] = others[0]
        self.refresh_folder_agents(select=folder)
        self.cb_fe_engine.focus_set()

    def _fe_remove(self):
        sel = self.fe_tree.selection()
        if sel:
            self.folder_engines.pop(sel[0], None)
            self.refresh_folder_agents()

    # ══ General tab ═══════════════════════════════════════════════════
    def _build_general(self):
        f = self.tab_general
        ttk.Label(f, text='Terminal command:').grid(row=0, column=0, sticky='w', pady=4)
        ttk.Label(f, text='coda', style='Mono.TLabel').grid(row=0, column=1, sticky='w', pady=4)
        ttk.Label(f, text="Run 'coda' in any project folder to start a session, 'coda -c' to "
                          "continue the last one.", style='Dim.TLabel').grid(
            row=1, column=0, columnspan=2, sticky='w')

        ttk.Label(f, text='Shortcut:').grid(row=2, column=0, sticky='w', pady=(14, 4))
        self.var_hotkey = tk.BooleanVar()
        self.chk_hotkey = ttk.Checkbutton(f, text=f'{C.HOTKEY_LABEL} opens Coda on Folders',
                                          variable=self.var_hotkey)
        self.chk_hotkey.grid(row=2, column=1, sticky='w', pady=(14, 4))
        hint = 'Then: ↑↓ to move, Enter to continue, Ctrl+Enter for a new conversation.'
        if C.PLATFORM == 'Darwin':
            hint = 'Not available on macOS yet: use C → Launch Coda.'
            self.chk_hotkey.config(state='disabled')
        elif C.PLATFORM == 'Linux' and not C.gnome_hotkey_supported():
            hint = "Needs GNOME. Use C → Launch Coda, or bind 'coda launch' to a key yourself."
            self.chk_hotkey.config(state='disabled')
        ttk.Label(f, text=hint, style='Dim.TLabel').grid(row=3, column=0, columnspan=2, sticky='w')

        ttk.Separator(f).grid(row=4, column=0, columnspan=2, sticky='ew', pady=16)
        ttk.Label(f, text='Update', style='Section.TLabel').grid(row=5, column=0, columnspan=2,
                                                                 sticky='w', pady=(0, 6))
        upd = ttk.Frame(f)
        upd.grid(row=6, column=0, columnspan=2, sticky='w')
        self._update_btn = ttk.Button(upd, text='Update Coda', command=self._update_coda, width=16)
        self._update_btn.pack(side='left')
        self._update_status = ttk.Label(upd, text='', style='Dim.TLabel')
        self._update_status.pack(side='left', padx=10)
        ttk.Label(f, text=f'You have Coda {C.VERSION}. Updates come from GitHub.',
                  style='Dim.TLabel').grid(row=7, column=0, columnspan=2, sticky='w', pady=(4, 0))

        if C.is_supporter(self.cfg):
            ttk.Separator(f).grid(row=20, column=0, columnspan=2, sticky='ew', pady=16)
            ttk.Label(f, text='♥  Thank you for supporting Coda!', style='Section.TLabel').grid(
                row=21, column=0, columnspan=2, sticky='w')
        elif C.SUPPORT_URL:
            import webbrowser
            ttk.Separator(f).grid(row=20, column=0, columnspan=2, sticky='ew', pady=16)
            ttk.Label(f, text='Support Coda', style='Section.TLabel').grid(
                row=21, column=0, columnspan=2, sticky='w', pady=(0, 6))
            ttk.Button(f, text='Support Coda on Agensi', width=22,
                       command=lambda: webbrowser.open(C.SUPPORT_URL)).grid(row=22, column=0, sticky='w')
            ttk.Label(f, text='Coda is made by one person. Installing it from Agensi supports it '
                              'and stops the weekly reminder.', style='Dim.TLabel').grid(
                row=23, column=0, columnspan=2, sticky='w', pady=(4, 0))

        ttk.Separator(f).grid(row=8, column=0, columnspan=2, sticky='ew', pady=16)
        ttk.Label(f, text='Uninstall', style='Section.TLabel').grid(row=9, column=0, columnspan=2,
                                                                    sticky='w', pady=(0, 6))
        ttk.Button(f, text='Uninstall Coda', command=self._uninstall, width=18).grid(
            row=10, column=0, sticky='w')
        ttk.Label(f, text='Removes Coda, its settings and its shortcuts.', style='Dim.TLabel').grid(
            row=11, column=0, columnspan=2, sticky='w', pady=(4, 0))
        f.columnconfigure(1, weight=1)

    def _coda(self, *args):
        return [sys.executable, os.path.join(C.CODE_DIR, 'coda.py'), *args]

    def _update_coda(self):
        self._update_btn.config(state='disabled')
        self._update_status.config(text='Checking for updates…', style='Dim.TLabel')
        threading.Thread(target=self._do_update, daemon=True).start()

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
            # The update had to stop the tray on Windows: start the new one now.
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
                'Uninstall Coda',
                'This will permanently remove:\n\n'
                '  •  Your Coda settings\n'
                '  •  The app launcher, autostart and right-click menu\n'
                "  •  The 'coda' terminal command\n"
                + ('  •  Aider, which Coda installed for you\n' if os.path.isdir(C.AIDER_ENV) else '')
                + '\n'
                "A git checkout of Coda's source code is never deleted.\n\n"
                'This cannot be undone. Are you sure?',
                icon='warning', parent=self.root):
            return
        # The uninstaller stops every Coda process, this window included.
        C.detached_popen(self._coda('uninstall', '--yes'))
        self.root.destroy()

    # ── load / save ───────────────────────────────────────────────────
    def _load_values(self):
        c = self.cfg
        self.var_engine.set(engine_label(c.get('engine', C.DEFAULT_CONFIG['engine'])))
        self.var_provider.set(c.get('provider', 'Ollama (local)'))
        self.var_ip.set(c.get('ollama_ip', ''))
        self.var_key.set(c.get('api_key', ''))
        self._on_provider_change()
        self.var_model.set(c.get('model', ''))
        self.var_hotkey.set(bool(c.get('hotkey', True)))
        self._on_engine_change()

    def _save(self):
        before = {k: self.cfg.get(k) for k in RESTART_KEYS}
        cfg = C.load_config()   # keep anything changed meanwhile (pins, right-click agents)
        cfg.update({
            'engine': self._engine_key(),
            'provider': self.var_provider.get(),
            'ollama_ip': self.var_ip.get().strip(),
            'model': self.var_model.get().strip(),
            'api_key': self.var_key.get().strip(),
            'hotkey': bool(self.var_hotkey.get()),
            'folder_engines': self.folder_engines,
        })
        if C.PLATFORM == 'Linux' and C.gnome_hotkey_supported():
            C.set_gnome_hotkey(cfg['hotkey'])   # Windows: the tray picks it up on restart
        C.save_config(cfg)
        if any(cfg.get(k) != before[k] for k in RESTART_KEYS):
            self._ask_restart()
        else:
            self.root.destroy()

    def _ask_restart(self):
        if messagebox.askyesno('Restart Coda', 'Saved.\n\nRestart Coda now so the tray menu '
                               'shows the changes?', default='yes', parent=self.root):
            self._restart_coda()
        else:
            self.root.destroy()

    def _restart_coda(self):
        # Stop the running tray, wait until it is really gone (so its lock is
        # released), then start a fresh one. Never two trays at once.
        old_pid = C.read_tray_pid()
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


def main(tab='folders'):
    for i, a in enumerate(sys.argv):
        if a == '--tab' and i + 1 < len(sys.argv):
            tab = sys.argv[i + 1]
    if _already_open():
        # Ask the open window to come to the front on this tab.
        try:
            with open(REQUEST, 'w') as f:
                f.write(tab)
        except OSError:
            pass
        return
    root = tk.Tk()
    CodaWindow(root, tab)
    root.mainloop()


if __name__ == '__main__':
    main()
