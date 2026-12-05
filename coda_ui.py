"""The system look for every Coda window (folder list, Preferences, dialogs).

- Windows and macOS: Tk's native themes ('vista', 'aqua'), so Coda's windows
  look like any other app there.
- Linux: Tk has no GTK theme, so Coda reads the desktop's GTK theme (colours,
  font, light or dark) and dresses its widgets in it. Small dialogs and the
  folder picker are real GTK windows (see coda_dialogs.py).

    import coda_ui as UI
    col = UI.apply(root)          # returns the colour palette
    UI.header(parent, 'Title', 'subtitle on the right')
"""
import tkinter as tk
from tkinter import ttk

import coda_common as C

PAD = 14

# Overwritten by apply() with the system font.
FONT = ('', 10)
FONT_SMALL = ('', 9)
FONT_TITLE = ('', 12, 'bold')
FONT_SECTION = ('', 10, 'bold')
FONT_MONO = ('TkFixedFont', 10, 'bold')
FONT_LINK = ('', 9, 'underline')
FONT_LIST = ('', 10)

# Used when the desktop's theme can't be read.
_FALLBACK = dict(bg='#f2f2f2', field='#ffffff', fg='#1e1e1e', dim='#7a7a7a', sel='#3584e4',
                 selfg='#ffffff', border='#d0d0d0')


# ── Reading the desktop theme (Linux) ─────────────────────────────────
def _hex(rgba):
    return '#%02x%02x%02x' % (round(rgba.red * 255), round(rgba.green * 255), round(rgba.blue * 255))


def _mix(a, b, t):
    """Blend colour a towards b by t (0..1)."""
    if not (a.startswith('#') and b.startswith('#')):
        return a   # a system colour name (macOS, Windows): use it as it is
    a, b = a.lstrip('#'), b.lstrip('#')
    ca = [int(a[i:i + 2], 16) for i in (0, 2, 4)]
    cb = [int(b[i:i + 2], 16) for i in (0, 2, 4)]
    return '#%02x%02x%02x' % tuple(round(x + (y - x) * t) for x, y in zip(ca, cb))


def _gtk_theme():
    """(palette, (family, size)) from the GTK theme, or None."""
    try:
        import gi
        gi.require_version('Gtk', '3.0')
        from gi.repository import Gtk
        settings = Gtk.Settings.get_default()
        if settings is None:
            return None
        ctx = Gtk.Window().get_style_context()

        def col(name, default):
            ok, c = ctx.lookup_color(name)
            return _hex(c) if ok else default

        p = dict(bg=col('theme_bg_color', _FALLBACK['bg']),
                 field=col('theme_base_color', _FALLBACK['field']),
                 fg=col('theme_fg_color', _FALLBACK['fg']),
                 sel=col('theme_selected_bg_color', _FALLBACK['sel']),
                 selfg=col('theme_selected_fg_color', _FALLBACK['selfg']))
        p['dim'] = col('insensitive_fg_color', _mix(p['fg'], p['bg'], 0.45))
        p['border'] = col('borders', _mix(p['bg'], p['fg'], 0.15))
        font = settings.props.gtk_font_name or ''          # e.g. "Inter 10"
        fam, _, size = font.rpartition(' ')
        try:
            size = int(float(size))
        except ValueError:
            fam, size = font, 10
        return p, (fam, size)
    except Exception:
        return None


def _is_dark(color, root=None):
    """True for a dark background. Works for '#rrggbb' and for system colour
    names (macOS 'systemWindowBackgroundColor', Windows 'SystemButtonFace')."""
    try:
        if color.startswith('#'):
            return sum(int(color[i:i + 2], 16) for i in (1, 3, 5)) < 3 * 128
        if root is not None:
            return sum(v >> 8 for v in root.winfo_rgb(color)) < 3 * 128
    except Exception:
        pass
    return False


def _finish(p, root=None):
    """Colours every window uses, derived from the base palette."""
    dark = _is_dark(p['bg'], root)
    # Only fill in what's missing (setdefault would compute every default).
    defaults = (('button', lambda: _mix(p['bg'], p['fg'], 0.06)),
                ('button_hover', lambda: _mix(p['bg'], p['fg'], 0.12)),
                ('accent', lambda: p['sel']),
                ('ok', lambda: '#57c26a' if dark else '#26843a'),
                ('error', lambda: '#ee6b5f' if dark else '#c0392b'),
                ('link', lambda: p['sel']),
                ('pin', lambda: p['fg']))
    for key, make in defaults:
        if key not in p:
            p[key] = make()
    return p


def _set_fonts(root, fam, size):
    global FONT, FONT_SMALL, FONT_TITLE, FONT_SECTION, FONT_LINK, FONT_LIST
    from tkinter import font as tkfont
    FONT = (fam, size)
    FONT_SMALL = (fam, max(size - 1, 8))
    FONT_TITLE = (fam, size + 2, 'bold')
    FONT_SECTION = (fam, size, 'bold')
    FONT_LINK = (fam, max(size - 1, 8), 'underline')
    FONT_LIST = (fam, size + 1)
    for name in ('TkDefaultFont', 'TkTextFont', 'TkMenuFont', 'TkHeadingFont', 'TkCaptionFont'):
        try:
            f = tkfont.nametofont(name, root=root)
            f.configure(size=size, **({'family': fam} if fam else {}))
        except Exception:
            pass


def _named_styles(st, c):
    s = st.configure
    s('Title.TLabel', font=FONT_TITLE)
    s('Section.TLabel', font=FONT_SECTION)
    s('Dim.TLabel', foreground=c['dim'], font=FONT_SMALL)
    s('Mono.TLabel', font=FONT_MONO)
    s('Ok.TLabel', foreground=c['ok'], font=FONT_SMALL)
    s('Error.TLabel', foreground=c['error'], font=FONT_SMALL)
    s('Link.TLabel', foreground=c['link'], font=FONT_LINK)


def apply(root, setting=None):
    """Give `root` and everything in it the system look. Returns the palette."""
    st = ttk.Style(root)

    if C.WINDOWS or C.PLATFORM == 'Darwin':
        native = 'vista' if C.WINDOWS else 'aqua'
        if native in st.theme_names():
            st.theme_use(native)
        if C.WINDOWS:
            c = _finish(dict(bg='SystemButtonFace', field='SystemWindow', fg='SystemWindowText',
                             dim='SystemGrayText', sel='SystemHighlight',
                             selfg='SystemHighlightText', border='SystemButtonShadow',
                             button='SystemButtonFace', button_hover='SystemButtonFace',
                             accent='SystemHighlight', ok='#107c10', error='#c42b1c',
                             link='#0067c0', pin='SystemWindowText'), root)
            _set_fonts(root, 'Segoe UI', 9)
        else:
            c = _finish(dict(bg='systemWindowBackgroundColor', field='systemTextBackgroundColor',
                             fg='systemTextColor', dim='systemSecondaryLabelColor',
                             sel='systemSelectedTextBackgroundColor', selfg='systemSelectedTextColor',
                             border='systemSeparatorColor', button='systemWindowBackgroundColor',
                             button_hover='systemWindowBackgroundColor', accent='systemLinkColor',
                             ok='systemGreenColor', error='systemRedColor', link='systemLinkColor',
                             pin='systemTextColor'), root)
            _set_fonts(root, 'system', 13)
        _named_styles(st, c)
        s, m = st.configure, st.map
        s('Accent.TButton')
        return c

    # Linux: the desktop's GTK theme
    theme = _gtk_theme()
    c = _finish(dict(theme[0]) if theme else dict(_FALLBACK))
    fam, size = theme[1] if theme else ('', 10)
    _set_fonts(root, fam, size)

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

    st.theme_use('clam')
    s, m = st.configure, st.map
    s('.', background=c['bg'], foreground=c['fg'], font=FONT, bordercolor=c['border'],
      lightcolor=c['bg'], darkcolor=c['bg'], troughcolor=c['bg'], focuscolor=c['sel'],
      selectbackground=c['sel'], selectforeground=c['selfg'])
    s('TFrame', background=c['bg'])
    s('TLabel', background=c['bg'], foreground=c['fg'])
    _named_styles(st, c)
    s('TButton', background=c['button'], foreground=c['fg'], padding=(12, 5),
      bordercolor=c['border'], lightcolor=c['button'], darkcolor=c['button'])
    m('TButton', background=[('pressed', c['border']), ('active', c['button_hover'])],
      lightcolor=[('active', c['button_hover'])], darkcolor=[('active', c['button_hover'])])
    s('Accent.TButton', background=c['sel'], foreground=c['selfg'], bordercolor=c['sel'],
      lightcolor=c['sel'], darkcolor=c['sel'])
    m('Accent.TButton', background=[('pressed', _mix(c['sel'], '#000000', 0.15)),
                                    ('active', _mix(c['sel'], '#ffffff', 0.12))],
      lightcolor=[('active', _mix(c['sel'], '#ffffff', 0.12))],
      darkcolor=[('active', _mix(c['sel'], '#ffffff', 0.12))])
    s('TEntry', fieldbackground=c['field'], foreground=c['fg'], insertcolor=c['fg'],
      bordercolor=c['border'], lightcolor=c['field'], darkcolor=c['field'], padding=5)
    m('TEntry', bordercolor=[('focus', c['sel'])])
    s('TCombobox', fieldbackground=c['field'], foreground=c['fg'], background=c['button'],
      arrowcolor=c['fg'], bordercolor=c['border'], lightcolor=c['field'], darkcolor=c['field'],
      padding=4)
    m('TCombobox', fieldbackground=[('readonly', c['field'])], foreground=[('readonly', c['fg'])],
      bordercolor=[('focus', c['sel'])])
    s('TCheckbutton', background=c['bg'], foreground=c['fg'], indicatorbackground=c['field'],
      indicatorforeground=c['sel'])
    m('TCheckbutton', background=[('active', c['bg'])],
      indicatorbackground=[('selected', c['field']), ('disabled', c['bg'])])
    s('TNotebook', background=c['bg'], bordercolor=c['border'], lightcolor=c['bg'],
      darkcolor=c['bg'], tabmargins=(0, 0, 0, 0))
    s('TNotebook.Tab', background=c['bg'], foreground=c['dim'], padding=(14, 6),
      bordercolor=c['border'], lightcolor=c['bg'], darkcolor=c['bg'])
    m('TNotebook.Tab', background=[('selected', c['field'])], foreground=[('selected', c['fg'])],
      lightcolor=[('selected', c['field'])])
    s('TLabelframe', background=c['bg'], bordercolor=c['border'])
    s('TLabelframe.Label', background=c['bg'], foreground=c['fg'], font=FONT_SECTION)
    s('TSeparator', background=c['border'])
    s('Treeview', background=c['field'], fieldbackground=c['field'], foreground=c['fg'],
      bordercolor=c['border'], lightcolor=c['field'], darkcolor=c['field'], font=FONT_LIST)
    m('Treeview', background=[('selected', c['sel'])], foreground=[('selected', c['selfg'])])
    s('Treeview.Heading', background=c['bg'], foreground=c['dim'], font=FONT_SMALL,
      bordercolor=c['border'], lightcolor=c['bg'], darkcolor=c['bg'], relief='flat')
    m('Treeview.Heading', background=[('active', c['bg'])])
    s('Vertical.TScrollbar', background=c['button'], troughcolor=c['field'],
      bordercolor=c['field'], arrowcolor=c['dim'], lightcolor=c['button'], darkcolor=c['button'])
    m('Vertical.TScrollbar', background=[('active', c['button_hover'])])
    return c


def row_height(root):
    from tkinter import font as tkfont
    try:
        return tkfont.Font(root=root, font=FONT_LIST).metrics('linespace') + 10
    except Exception:
        return 26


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


def center(win):
    """Put a window in the middle of the screen (a little above centre)."""
    win.update_idletasks()
    w, h = win.winfo_reqwidth(), win.winfo_reqheight()
    x = (win.winfo_screenwidth() - w) // 2
    y = max(40, (win.winfo_screenheight() - h) // 3)
    win.geometry(f'+{x}+{y}')


_GTK_PICKER = r"""
import sys, gi
gi.require_version('Gtk', '3.0')
from gi.repository import Gtk
d = Gtk.FileChooserDialog(title=sys.argv[1], action=Gtk.FileChooserAction.SELECT_FOLDER)
d.add_buttons('Cancel', Gtk.ResponseType.CANCEL, 'Open', Gtk.ResponseType.ACCEPT)
d.set_default_response(Gtk.ResponseType.ACCEPT)
d.set_current_folder(sys.argv[2])
d.set_keep_above(True)
if d.run() == Gtk.ResponseType.ACCEPT:
    print(d.get_filename() or '')
"""


def pick_folder(parent=None, title='Choose your project folder'):
    """The system's own folder picker. Returns a path or ''."""
    import subprocess
    import sys
    if C.PLATFORM == 'Darwin':
        r = subprocess.run(['osascript', '-e',
                            f'set f to choose folder with prompt "{title}:"\nreturn POSIX path of f'],
                           capture_output=True, text=True)
        return r.stdout.strip().rstrip('/') if r.returncode == 0 else ''
    if C.PLATFORM == 'Linux':
        try:   # GTK's chooser, in its own process so it can't upset Tk
            r = subprocess.run([sys.executable, '-c', _GTK_PICKER, f'Coda — {title}', C.HOME],
                               capture_output=True, text=True)
            if r.returncode == 0:
                return r.stdout.strip()
        except OSError:
            pass
    from tkinter import filedialog   # Windows: this is the native dialog
    return filedialog.askdirectory(title=f'Coda — {title}', initialdir=C.HOME, parent=parent) or ''
