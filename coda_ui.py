"""One look for every Coda window (folder list, Preferences, dialogs).

    import coda_ui as UI
    col = UI.apply(root)          # colours, fonts and ttk styles from the theme setting
    UI.header(parent, 'Title', 'subtitle on the right')
"""
import subprocess
import tkinter as tk
from tkinter import ttk

import coda_common as C

LIGHT = dict(bg='#f6f6f4', field='#ffffff', fg='#1d1d1b', dim='#7d7d79',
             sel='#2f6fdb', selfg='#ffffff', accent='#2f6fdb', pin='#c98a00',
             border='#d8d8d4', button='#ebebe8', button_hover='#e0e0dc',
             ok='#2e8b3d', error='#c0392b', link='#1a62c9')
DARK = dict(bg='#2b2b2b', field='#353535', fg='#e2e2e0', dim='#8f8f8c',
            sel='#3f74d0', selfg='#ffffff', accent='#5a8ff0', pin='#e0aa2b',
            border='#454545', button='#3a3a3a', button_hover='#474747',
            ok='#5cbf6a', error='#e06c5f', link='#7aa7f5')

FONT = ('', 10)
FONT_SMALL = ('', 9)
FONT_TITLE = ('', 12, 'bold')
FONT_SECTION = ('', 11, 'bold')
FONT_MONO = ('TkFixedFont', 10, 'bold')
FONT_LINK = ('', 9, 'underline')
FONT_LIST = ('', 11)
PAD = 14


def _set_fonts(root):
    """One font family for everything: Segoe UI on Windows, the desktop default
    elsewhere. The default Tk fonts are set too, so dialogs match."""
    global FONT, FONT_SMALL, FONT_TITLE, FONT_SECTION, FONT_LINK, FONT_LIST
    from tkinter import font as tkfont
    fam = 'Segoe UI' if C.WINDOWS else ''
    FONT = (fam, 10)
    FONT_SMALL = (fam, 9)
    FONT_TITLE = (fam, 12, 'bold')
    FONT_SECTION = (fam, 11, 'bold')
    FONT_LINK = (fam, 9, 'underline')
    FONT_LIST = (fam, 11)
    for name in ('TkDefaultFont', 'TkTextFont', 'TkMenuFont'):
        try:
            f = tkfont.nametofont(name, root=root)
            f.configure(size=10, **({'family': fam} if fam else {}))
        except Exception:
            pass


def theme_name(setting=None):
    t = setting or C.load_config().get('theme', 'light')
    if t == 'auto':
        try:
            r = subprocess.run(['gsettings', 'get', 'org.gnome.desktop.interface', 'color-scheme'],
                               capture_output=True, text=True, timeout=2)
            t = 'dark' if 'dark' in r.stdout.lower() else 'light'
        except Exception:
            t = 'light'
    return 'dark' if t == 'dark' else 'light'


def colors(setting=None):
    return DARK if theme_name(setting) == 'dark' else LIGHT


def apply(root, setting=None):
    """Style `root` and everything in it. Returns the colour palette."""
    c = colors(setting)
    _set_fonts(root)
    root.configure(bg=c['bg'])
    for k, v in (('*Background', c['bg']), ('*Foreground', c['fg']),
                 ('*selectBackground', c['sel']), ('*selectForeground', c['selfg']),
                 ('*insertBackground', c['fg']), ('*Entry.Background', c['field']),
                 ('*Text.Background', c['field']), ('*Listbox.Background', c['field']),
                 ('*Listbox.Font', FONT_LIST), ('*Canvas.Background', c['bg']),
                 ('*Menu.Background', c['field']), ('*Menu.activeBackground', c['sel']),
                 ('*Menu.activeForeground', c['selfg']),
                 ('*TCombobox*Listbox.Background', c['field']),
                 ('*TCombobox*Listbox.Foreground', c['fg'])):
        root.option_add(k, v, 'interactive')

    st = ttk.Style(root)
    st.theme_use('clam')
    s, m = st.configure, st.map
    s('.', background=c['bg'], foreground=c['fg'], font=FONT, bordercolor=c['border'],
      lightcolor=c['bg'], darkcolor=c['bg'], troughcolor=c['bg'], focuscolor=c['accent'],
      selectbackground=c['sel'], selectforeground=c['selfg'])
    s('TFrame', background=c['bg'])
    s('TLabel', background=c['bg'], foreground=c['fg'])
    s('Title.TLabel', font=FONT_TITLE)
    s('Section.TLabel', font=FONT_SECTION)
    s('Dim.TLabel', foreground=c['dim'], font=FONT_SMALL)
    s('Mono.TLabel', font=FONT_MONO)
    s('Ok.TLabel', foreground=c['ok'], font=FONT_SMALL)
    s('Error.TLabel', foreground=c['error'], font=FONT_SMALL)
    s('Link.TLabel', foreground=c['link'], font=FONT_LINK)
    s('TButton', background=c['button'], foreground=c['fg'], padding=(12, 5),
      bordercolor=c['border'], relief='flat')
    m('TButton', background=[('pressed', c['border']), ('active', c['button_hover'])])
    s('Accent.TButton', background=c['accent'], foreground='#ffffff', bordercolor=c['accent'])
    m('Accent.TButton', background=[('pressed', c['sel']), ('active', c['sel'])])
    s('TEntry', fieldbackground=c['field'], foreground=c['fg'], insertcolor=c['fg'],
      bordercolor=c['border'], padding=5)
    m('TEntry', bordercolor=[('focus', c['accent'])], lightcolor=[('focus', c['accent'])])
    s('TCombobox', fieldbackground=c['field'], foreground=c['fg'], background=c['button'],
      arrowcolor=c['fg'], bordercolor=c['border'], padding=4)
    m('TCombobox', fieldbackground=[('readonly', c['field'])], foreground=[('readonly', c['fg'])],
      bordercolor=[('focus', c['accent'])])
    s('TCheckbutton', background=c['bg'], foreground=c['fg'], indicatorbackground=c['field'],
      indicatorforeground=c['accent'])
    m('TCheckbutton', background=[('active', c['bg'])],
      indicatorbackground=[('selected', c['field']), ('disabled', c['bg'])])
    s('TNotebook', background=c['bg'], bordercolor=c['border'], tabmargins=(0, 0, 0, 0))
    s('TNotebook.Tab', background=c['button'], foreground=c['dim'], padding=(14, 6),
      bordercolor=c['border'])
    m('TNotebook.Tab', background=[('selected', c['bg'])], foreground=[('selected', c['fg'])])
    s('TLabelframe', background=c['bg'], bordercolor=c['border'])
    s('TLabelframe.Label', background=c['bg'], foreground=c['fg'], font=FONT_SECTION)
    s('TSeparator', background=c['border'])
    s('Vertical.TScrollbar', background=c['button'], troughcolor=c['field'],
      bordercolor=c['field'], arrowcolor=c['dim'], relief='flat')
    m('Vertical.TScrollbar', background=[('active', c['button_hover'])])
    return c


def header(parent, title, right=''):
    """The title row every Coda window starts with."""
    row = ttk.Frame(parent)
    row.pack(fill='x', padx=PAD, pady=(12, 6))
    ttk.Label(row, text=title, style='Title.TLabel').pack(side='left')
    if right:
        ttk.Label(row, text=right, style='Dim.TLabel').pack(side='right')
    return row


def agent_label():
    engine = C.load_config().get('engine', C.DEFAULT_CONFIG['engine'])
    return C.ENGINES.get(engine, {}).get('label', engine)


def set_icon(root):
    """The C icon in the window's title bar / taskbar."""
    try:
        from PIL import Image, ImageDraw, ImageTk
        img = Image.new('RGBA', (64, 64), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        d.ellipse([1, 1, 63, 63], fill='white', outline='black', width=2)
        d.arc([11.5, 11.5, 52.5, 52.5], start=40, end=320, fill='black', width=7)
        root._coda_icon = ImageTk.PhotoImage(img)
        root.iconphoto(True, root._coda_icon)
    except Exception:
        pass
