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


SUPPORT_TITLE = 'Enjoying Coda?'


def _support_text():
    days = C.trial_days_used()
    used = f"You've been using Coda for {days} days. " if days else ''
    return (f"{used}Coda is made by one person, and it stays free of ads and tracking.\n\n"
            "If it saves you time, please support it on Agensi.\n"
            "Install it from there and this reminder goes away for good, "
            "with all your settings kept.")


def _gtk_support():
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
    d.add_button('Later', 2)
    buy = d.add_button('Support Coda', 1)
    buy.get_style_context().add_class('suggested-action')
    buy.set_can_default(True)
    d.set_default_response(1)
    box = d.get_content_area()
    box.set_spacing(10)
    box.set_border_width(18)
    title = Gtk.Label(xalign=0)
    title.set_markup(f'<b><big>{SUPPORT_TITLE}</big></b>')
    text = Gtk.Label(label=_support_text(), xalign=0)
    text.set_line_wrap(True)
    text.set_max_width_chars(52)
    box.pack_start(title, False, False, 0)
    box.pack_start(text, False, False, 0)
    d.show_all()
    buy.grab_default()
    buy.grab_focus()
    d.present()
    r = d.run()
    d.destroy()
    return r == 1


def _tk_support():
    root = tk.Tk()
    root.title('Coda')
    root.resizable(False, False)
    UI.apply(root)
    UI.set_icon(root)
    result = [False]

    def done(v):
        result[0] = v
        root.destroy()

    f = ttk.Frame(root, padding=(18, 16, 18, 14))
    f.pack(fill='both', expand=True)
    ttk.Label(f, text=SUPPORT_TITLE, style='Title.TLabel').pack(anchor='w')
    ttk.Label(f, text=_support_text(), wraplength=420, justify='left').pack(anchor='w', pady=(10, 14))
    row = ttk.Frame(f)
    row.pack(anchor='e')
    ttk.Button(row, text='Later', command=lambda: done(False)).pack(side='left', padx=(0, 8))
    buy = ttk.Button(row, text='Support Coda', default='active', style='Accent.TButton',
                     command=lambda: done(True))
    buy.pack(side='left')
    root.bind('<Return>', lambda e: done(True))
    root.bind('<Escape>', lambda e: done(False))
    UI.center(root)
    root.attributes('-topmost', True)
    root.after(300, lambda: root.attributes('-topmost', False))
    root.lift()
    root.focus_force()
    buy.focus_set()
    root.mainloop()
    return result[0]


def support_reminder():
    """The weekly 'support Coda' window (after the 14-day trial)."""
    if not C.SUPPORT_URL:
        return
    try:
        buy = _gtk_support() if C.PLATFORM == 'Linux' else _tk_support()
    except Exception:
        buy = _tk_support()
    if buy:
        import webbrowser
        webbrowser.open(C.SUPPORT_URL)


# ── A small question window: title, text, buttons ─────────────────────
def _gtk_ask(title, text, buttons, default):
    """buttons: [(label, value)], left to right; default: the value Enter picks."""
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
    values = {}
    default_btn = None
    for i, (label, value) in enumerate(buttons, 1):
        b = d.add_button(label, i)
        values[i] = value
        if value == default:
            b.get_style_context().add_class('suggested-action')
            b.set_can_default(True)
            d.set_default_response(i)
            default_btn = b
    box = d.get_content_area()
    box.set_spacing(10)
    box.set_border_width(18)
    t = Gtk.Label(xalign=0)
    t.set_markup(f'<b><big>{html.escape(title)}</big></b>')
    body = Gtk.Label(label=text, xalign=0)
    body.set_line_wrap(True)
    body.set_max_width_chars(60)
    box.pack_start(t, False, False, 0)
    box.pack_start(body, False, False, 0)
    d.show_all()
    if default_btn:
        default_btn.grab_default()
        default_btn.grab_focus()
    d.present()
    r = d.run()
    d.destroy()
    return values.get(r)


def _tk_ask(title, text, buttons, default):
    root = tk.Tk()
    root.title('Coda')
    root.resizable(False, False)
    UI.apply(root)
    UI.set_icon(root)
    result = [None]

    def done(v):
        result[0] = v
        root.destroy()

    f = ttk.Frame(root, padding=(18, 16, 18, 14))
    f.pack(fill='both', expand=True)
    ttk.Label(f, text=title, style='Title.TLabel').pack(anchor='w')
    ttk.Label(f, text=text, wraplength=460, justify='left').pack(anchor='w', pady=(10, 14))
    row = ttk.Frame(f)
    row.pack(anchor='e')
    focus = None
    for label, value in buttons:
        b = ttk.Button(row, text=label, command=lambda v=value: done(v),
                       **({'default': 'active', 'style': 'Accent.TButton'} if value == default else {}))
        b.pack(side='left', padx=(8, 0))
        if value == default:
            focus = b
    root.bind('<Return>', lambda e: done(default))
    root.bind('<KP_Enter>', lambda e: done(default))
    root.bind('<Escape>', lambda e: root.destroy())
    UI.center(root)
    root.attributes('-topmost', True)
    root.after(300, lambda: root.attributes('-topmost', False))
    root.lift()
    root.focus_force()
    if focus:
        focus.focus_set()
    root.mainloop()
    return result[0]


def ask(title, text, buttons, default):
    try:
        return (_gtk_ask if C.PLATFORM == 'Linux' else _tk_ask)(title, text, buttons, default)
    except Exception:
        return _tk_ask(title, text, buttons, default)


def quit_question(n):
    """Tray → Quit with sessions open. Exit code: 10 keep them, 11 close them, 12 cancel.
    (Distinct codes, so a crash — exit 1 — can never be read as "close".)"""
    s = 's' if n != 1 else ''
    answer = ask('Quit Coda',
                 f'You have {n} coding session{s} open.\n\n'
                 f'Keep {"them" if n != 1 else "it"} running after Coda quits, or close '
                 f'{"them" if n != 1 else "it"}? Kept sessions show up again the next time Coda starts.',
                 [('Cancel', 'cancel'), (f'Close session{s}', 'close'), ('Keep open', 'keep')],
                 'keep')
    sys.exit({'keep': 10, 'close': 11}.get(answer, 12))


def adopt_question():
    """Coda started while agents run in other terminals: add them to Coda?"""
    found = C.external_sessions()
    if not found:
        return
    lines = '\n'.join(f'  •  {C.ENGINES[e]["label"]}  in  {C.short_path(folder)}'
                      for _pid, e, folder in found[:8])
    if len(found) > 8:
        lines += f'\n  •  … and {len(found) - 8} more'
    s = 's' if len(found) != 1 else ''
    answer = ask(f'Add {len(found)} open session{s} to Coda?',
                 f'These coding sessions were started outside Coda:\n\n{lines}\n\n'
                 'Added sessions count on the C icon, their folders go into your list, '
                 'and Coda asks about them when you quit.',
                 [('Not now', 'no'), ('Add to Coda', 'yes')], 'yes')
    if answer == 'yes':
        C.adopt_sessions(found)
    else:
        C.ignore_sessions(found)


def main():
    if len(sys.argv) > 2 and sys.argv[1] == '--folder':
        return folder_choice(sys.argv[2])
    if len(sys.argv) > 1 and sys.argv[1] == '--support':
        return support_reminder()
    if len(sys.argv) > 2 and sys.argv[1] == '--quit':
        return quit_question(int(sys.argv[2]))
    if len(sys.argv) > 1 and sys.argv[1] == '--adopt':
        return adopt_question()
    import coda_app
    coda_app.main('folders')


if __name__ == '__main__':
    main()
