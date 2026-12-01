#!/usr/bin/python3
"""Coda's folder list: pinned and recent folders, all keyboard driven.

Opened by Ctrl+Alt+C, by "Launch Coda" in the tray, or by `coda launch`.

    type        filter the list
    ↑ ↓         move
    Enter       continue the last conversation in that folder
    Ctrl+Enter  start a new conversation there
    Ctrl+P      pin / unpin (pinned folders stay at the top)
    Delete      remove from the list
    Ctrl+O      browse for another folder
    Esc         close
"""
import os
import subprocess
import sys
import tkinter as tk
from tkinter import ttk, filedialog

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import coda_common as C
import coda_ui as UI

PIN = '★'          # plain text symbol: colour emoji crash Tk on some Linux setups
BROWSE = 'Browse for a folder…'
LOCK = os.path.join(C.RUNTIME_DIR, 'launcher.lock')

def _already_open():
    """One list at a time: a second Ctrl+Alt+C while it is open does nothing."""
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


class Launcher:
    def __init__(self, root):
        self.root = root
        try:
            C.import_agent_history()   # first run: folders your agents already know
        except Exception:
            pass
        self.col = UI.apply(root)
        UI.set_icon(root)
        self.rows = []          # [(kind, folder, pinned)] for what is shown
        root.title('Coda')
        root.resizable(False, False)
        self._build()
        self.refresh()
        self._center()
        root.attributes('-topmost', True)
        root.after(300, lambda: root.attributes('-topmost', False))
        root.lift()
        root.focus_force()
        self.entry.focus_set()

    # ── layout ─────────────────────────────────────────
    def _build(self):
        c = self.col
        r = self.root
        UI.header(r, 'Call Coda', UI.agent_label())

        self.var = tk.StringVar()
        self.var.trace_add('write', lambda *_: self.refresh())
        self.entry = ttk.Entry(r, textvariable=self.var, font=UI.FONT_LIST)
        self.entry.pack(fill='x', padx=UI.PAD)
        # grey hint inside the empty box
        self.hint = tk.Label(self.entry, text='Type to filter…', bg=c['field'], fg=c['dim'],
                             font=UI.FONT)
        self.hint.place(x=7, rely=0.5, anchor='w')
        self.hint.bind('<Button-1>', lambda e: self.entry.focus_set())

        box = ttk.Frame(r)
        box.pack(fill='both', expand=True, padx=UI.PAD, pady=8)
        self.lb = tk.Listbox(box, width=64, height=12, activestyle='none', relief='flat',
                             bg=c['field'], fg=c['fg'], selectbackground=c['sel'],
                             selectforeground=c['selfg'], highlightthickness=1,
                             highlightbackground=c['border'], highlightcolor=c['border'],
                             exportselection=False)
        self.lb.pack(side='left', fill='both', expand=True)
        sb = ttk.Scrollbar(box, orient='vertical', command=self.lb.yview)
        sb.pack(side='right', fill='y')
        self.lb.config(yscrollcommand=sb.set)

        self.status = ttk.Label(r, text='', style='Dim.TLabel', anchor='w')
        self.status.pack(fill='x', padx=UI.PAD)
        ttk.Label(r, text='Enter continue   Ctrl+Enter new   Ctrl+P pin   Del remove   '
                          'Ctrl+O browse   Esc close',
                  style='Dim.TLabel').pack(fill='x', padx=UI.PAD, pady=(2, 12))

        for w in (self.entry, self.lb):
            w.bind('<Down>', lambda e: self.move(1))
            w.bind('<Up>', lambda e: self.move(-1))
            w.bind('<Next>', lambda e: self.move(8))
            w.bind('<Prior>', lambda e: self.move(-8))
            w.bind('<Return>', lambda e: self.activate(resume=True))
            w.bind('<KP_Enter>', lambda e: self.activate(resume=True))
            w.bind('<Control-Return>', lambda e: self.activate(resume=False))
            w.bind('<Control-KP_Enter>', lambda e: self.activate(resume=False))
            w.bind('<Control-p>', lambda e: self.toggle_pin())
            w.bind('<Control-P>', lambda e: self.toggle_pin())
            w.bind('<Control-o>', lambda e: self.browse())
            w.bind('<Control-O>', lambda e: self.browse())
        self.entry.bind('<Delete>', self._entry_delete)
        self.lb.bind('<Delete>', lambda e: self.forget())
        self.lb.bind('<Double-Button-1>', lambda e: self.activate(resume=True))
        self.lb.bind('<Button-3>', self._context_menu)
        self.lb.bind('<<ListboxSelect>>', lambda e: self._show_path())
        r.bind('<Escape>', lambda e: r.destroy())
        for i in range(1, 10):   # Ctrl+1 … Ctrl+9 continue in the nth folder directly
            r.bind(f'<Control-Key-{i}>', lambda e, i=i: self.open_nth(i))

    def _center(self):
        r = self.root
        r.update_idletasks()
        w, h = r.winfo_reqwidth(), r.winfo_reqheight()
        x = (r.winfo_screenwidth() - w) // 2
        y = max(40, (r.winfo_screenheight() - h) // 3)
        r.geometry(f'+{x}+{y}')

    # ── list ───────────────────────────────────────────
    def refresh(self, keep=None):
        q = self.var.get().strip().lower()
        if self.var.get():
            self.hint.place_forget()
        else:
            self.hint.place(x=6, rely=0.5, anchor='w')
        entries = C.history_entries()
        if q:
            entries = [(f, p) for f, p in entries if q in f.lower()]
        self.rows = [('folder', f, p) for f, p in entries] + [('browse', None, False)]
        labels = C.folder_labels([f for f, _ in entries])
        self.lb.delete(0, 'end')
        for i, ((f, pinned), name) in enumerate(zip(entries, labels)):
            num = f'{i + 1}' if i < 9 else ' '
            self.lb.insert('end', f' {num}  {PIN if pinned else " "}  {name}')
            if pinned:
                self.lb.itemconfig(i, fg=self.col['pin'])
        self.lb.insert('end', f'    …  {BROWSE}')
        self.lb.itemconfig('end', fg=self.col['dim'])
        idx = 0
        if keep:
            for i, (_, f, _) in enumerate(self.rows):
                if f and C._norm(f) == C._norm(keep):
                    idx = i
        self.select(idx)

    def select(self, i):
        n = len(self.rows)
        if not n:
            return
        i = max(0, min(n - 1, i))
        self.lb.selection_clear(0, 'end')
        self.lb.selection_set(i)
        self.lb.activate(i)
        self.lb.see(i)
        self._show_path()

    def current(self):
        sel = self.lb.curselection()
        return self.rows[sel[0]] if sel and sel[0] < len(self.rows) else (None, None, False)

    def move(self, d):
        sel = self.lb.curselection()
        self.select((sel[0] if sel else 0) + d)
        return 'break'

    def _show_path(self):
        kind, folder, pinned = self.current()
        if kind == 'folder':
            self.status.config(text=C.short_path(folder) + ('   ·  pinned' if pinned else ''),
                               style='Dim.TLabel')
        elif not C.history_entries():
            self.status.config(text='Folders you open with Coda will show up here.')
        else:
            self.status.config(text='Pick any folder on this computer')

    # ── actions ────────────────────────────────────────
    def activate(self, resume=True):
        kind, folder, _ = self.current()
        if kind == 'folder':
            self.open(folder, resume)
        elif kind == 'browse':
            self.browse()
        return 'break'

    def open_nth(self, i):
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
            self.refresh(keep=folder)
        return 'break'

    def forget(self):
        kind, folder, _ = self.current()
        if kind == 'folder':
            sel = self.lb.curselection()[0]
            C.forget_folder(folder)
            self.refresh()
            self.select(sel)
        return 'break'

    def _entry_delete(self, e):
        # Delete edits the filter text while there is any; otherwise it removes
        # the selected folder from the list.
        if self.var.get():
            return None
        return self.forget()

    def _context_menu(self, e):
        i = self.lb.nearest(e.y)
        self.select(i)
        kind, folder, pinned = self.current()
        if kind != 'folder':
            return
        m = tk.Menu(self.root, tearoff=0)
        m.add_command(label=pad('Continue last conversation'), command=lambda: self.open(folder, True))
        m.add_command(label=pad('New conversation'), command=lambda: self.open(folder, False))
        m.add_separator()
        m.add_command(label=pad('Unpin' if pinned else 'Pin to top'), command=self.toggle_pin)
        m.add_command(label='Remove from list', command=self.forget)
        m.tk_popup(e.x_root, e.y_root)


QUESTION = 'Continue the last conversation in this folder, or start a new one?'


def _gtk_choice(folder):
    """Linux: a real GTK dialog, so it looks like the rest of the desktop.
    Returns True (continue), False (new) or None (closed)."""
    import html
    import gi
    gi.require_version('Gtk', '3.0')
    from gi.repository import Gtk
    d = Gtk.Dialog(title='Coda')
    d.set_position(Gtk.WindowPosition.CENTER)
    d.set_keep_above(True)
    d.set_resizable(False)
    icon = os.path.join(C.HOME, '.local', 'share', 'icons', 'coda.png')
    if os.path.exists(icon):
        d.set_icon_from_file(icon)
    d.add_button('New conversation', 2)
    cont = d.add_button('Continue', 1)
    cont.get_style_context().add_class('suggested-action')
    cont.set_can_default(True)
    d.set_default_response(1)

    box = d.get_content_area()
    box.set_spacing(6)
    box.set_border_width(18)
    title = Gtk.Label(xalign=0)
    title.set_markup(f'<b><big>{html.escape(C.folder_labels([folder])[0])}</big></b>')
    path = Gtk.Label(label=C.short_path(folder), xalign=0)
    path.get_style_context().add_class('dim-label')
    question = Gtk.Label(label=QUESTION, xalign=0)
    question.set_margin_top(10)
    question.set_margin_bottom(6)
    for w in (title, path, question):
        box.pack_start(w, False, False, 0)
    d.show_all()
    cont.grab_default()
    cont.grab_focus()
    d.present()
    r = d.run()
    d.destroy()
    return {1: True, 2: False}.get(r)


def _tk_choice(folder):
    """Windows / macOS: Tk with the native theme."""
    root = tk.Tk()
    root.title('Coda')
    root.resizable(False, False)
    UI.apply(root)
    UI.set_icon(root)
    result = [None]

    def choose(v):
        result[0] = v
        root.destroy()

    f = ttk.Frame(root, padding=(18, 16, 18, 14))
    f.pack(fill='both', expand=True)
    ttk.Label(f, text=C.folder_labels([folder])[0], style='Title.TLabel').pack(anchor='w')
    ttk.Label(f, text=C.short_path(folder), style='Dim.TLabel').pack(anchor='w')
    ttk.Label(f, text=QUESTION).pack(anchor='w', pady=(12, 14))
    row = ttk.Frame(f)
    row.pack(anchor='e')
    ttk.Button(row, text='New conversation', command=lambda: choose(False)).pack(side='left', padx=(0, 8))
    cont = ttk.Button(row, text='Continue', default='active', style='Accent.TButton',
                      command=lambda: choose(True))
    cont.pack(side='left')
    root.bind('<Return>', lambda e: choose(True))
    root.bind('<KP_Enter>', lambda e: choose(True))
    root.bind('<Escape>', lambda e: root.destroy())
    UI.center(root)
    root.attributes('-topmost', True)
    root.after(300, lambda: root.attributes('-topmost', False))
    root.lift()
    root.focus_force()
    cont.focus_set()
    root.mainloop()
    return result[0]


def folder_choice(folder):
    """C → History → a folder: Continue (default, Enter) or New conversation."""
    try:
        resume = _gtk_choice(folder) if C.PLATFORM == 'Linux' else _tk_choice(folder)
    except Exception:
        resume = _tk_choice(folder)   # no GTK available
    if resume is not None:
        C.open_session_window(folder, resume=resume)


def main():
    if len(sys.argv) > 2 and sys.argv[1] == '--folder':
        return folder_choice(sys.argv[2])
    if _already_open():
        return
    root = tk.Tk()
    Launcher(root)
    root.mainloop()


if __name__ == '__main__':
    main()
