#!/usr/bin/python3
"""Ctrl+Alt+C / C → Launch Coda / `coda launch`: Coda's window on Folders.

With --folder PATH (C → History → a folder): a small window asking
Continue (the default, Enter) or New conversation.
"""
import os
import sys
import tkinter as tk
from tkinter import ttk

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import coda_common as C
import coda_ui as UI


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
    import coda_app
    coda_app.main('folders')


if __name__ == '__main__':
    main()
