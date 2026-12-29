# -*- coding: utf-8 -*-
"""
SimplySports on DreamOS (Dreambox, OE 2.5 / OE 2.6, Python 2.7).

plugin.py is ONE file for every receiver. It is written for Python 3 and the enigma2 of
OpenATV / OpenPLi / OpenViX. Dreambox's own system differs in three ways:

  1. the language: Python 2.7 (byte strings and unicode, no Python 3 library names)
  2. enigma2 itself: timers and other signals are connected in another way, texts must be
     UTF-8 byte strings, pictures and list cells have other flags, one key group is missing
  3. Arabic: enigma2 5.0 (the "AIO" image of the Dreambox One and Two) neither joins the
     letters nor writes them from right to left; the older versions do both

This file closes these gaps. plugin.py and themes/ load it only when they run on Python 2;
on every other image it is never read.

If you change plugin.py, keep in mind for DreamOS:
  * no f-strings  (use "...".format(...)), no "nonlocal", no keyword-only arguments
  * system classes: use the names imported at the top of plugin.py instead of importing
    them again inside a function (those names are the adapted ones on DreamOS)
"""
from __future__ import absolute_import, division, print_function

import __builtin__
import collections
import _strptime                # noqa: F401  (Python 2.7: the first strptime() must not happen in two threads at once)
import io
import itertools
import json as _json
import os as _os
import re as _re
import sys
import threading
import traceback
import zlib

import enigma as _e

if not hasattr(_e.eTimer().timeout, "connect"):         # Python 2.7, but not DreamOS: an old OpenATV / OpenPLi
    raise ImportError("SimplySports needs an image with Python 3, or DreamOS on a Dreambox")

_bytes = __builtin__.str
_unicode = __builtin__.unicode


# =============================================================================
# 1. TEXT
# =============================================================================
DAYS = (u"Monday", u"Tuesday", u"Wednesday", u"Thursday", u"Friday", u"Saturday", u"Sunday")
MONTHS = (u"January", u"February", u"March", u"April", u"May", u"June", u"July", u"August", u"September", u"October",
          u"November", u"December")


def ss_strftime(when, fmt):
    """when.strftime(fmt) with English day and month names: DreamOS sets the locale of the menu language,
    and the plugin translates the English names itself."""
    fmt = fmt.replace("%A", DAYS[when.weekday()]).replace("%a", DAYS[when.weekday()][:3])
    fmt = fmt.replace("%B", MONTHS[when.month - 1]).replace("%b", MONTHS[when.month - 1][:3])
    return when.strftime(u8(fmt)).decode("utf-8")


def quote(text, safe="/"):
    """urllib.parse.quote() of Python 3: any text in, text out."""
    import urllib
    return uni(urllib.quote(u8(text), u8(safe)))


def quote_plus(text, safe=""):
    import urllib
    return uni(urllib.quote_plus(u8(text), u8(safe)))


def unquote(text):
    """urllib.parse.unquote() of Python 3: %D8%A7 is UTF-8 (Python 2.7 makes two wrong letters of it)."""
    import urllib
    return urllib.unquote(u8(text)).decode("utf-8", "replace")


def ss_keep_order(parent, key, text):
    """Put parent[key] into the order its names have in the JSON text (a dict of Python 2.7 has none)."""
    d = parent.get(key) if isinstance(parent, dict) else None
    if isinstance(d, dict):
        def place(name):
            for form in (u'"%s":' % uni(name), json.dumps(name) + u":"):
                at = text.find(form)
                if at >= 0:
                    return at
            return len(text)
        parent[key] = collections.OrderedDict(sorted(d.items(), key=lambda kv: place(kv[0])))


def html_unescape(text):
    from HTMLParser import HTMLParser
    return HTMLParser().unescape(uni(text))


def ss_strptime(text, fmt):
    """datetime.strptime() that knows the English month names whatever the locale is."""
    import datetime
    if "%b" in fmt:
        text = _re.sub(r"[A-Za-z]{3,9}", lambda m: ("%02d" % ([x[:3].lower() for x in MONTHS].index(m.group(0)[:3].lower()) + 1)), text)
        fmt = fmt.replace("%b", "%m")
    return datetime.datetime.strptime(u8(text), u8(fmt))


def u8(x):
    """Text for enigma2: a UTF-8 byte string. Anything that is not text is returned as it is."""
    return x.encode("utf-8") if isinstance(x, _unicode) else x


def uni(x):
    """Text from enigma2 or the system as unicode; bad bytes never raise."""
    return x.decode("utf-8", "replace") if isinstance(x, _bytes) else x


def _deep8(x):
    """u8() for lists, tuples and dicts of arguments."""
    t = type(x)
    if t is _unicode:
        return x.encode("utf-8")
    if t is tuple:
        return tuple([_deep8(i) for i in x])
    if t is list:
        return [_deep8(i) for i in x]
    if t is dict:
        return dict((_deep8(k), _deep8(v)) for k, v in x.iteritems())
    return x


def _deepu(x):
    """uni() for results."""
    t = type(x)
    if t is _bytes:
        return x.decode("utf-8", "replace")
    if t is tuple:
        return tuple([_deepu(i) for i in x])
    if t is list:
        return [_deepu(i) for i in x]
    return x


class _StrType(type):
    def __instancecheck__(cls, obj):
        return isinstance(obj, _unicode)

    def __subclasscheck__(cls, sub):
        return issubclass(sub, _unicode)


class str(_unicode):                                    # noqa: A001
    """Python 3's str: str(x) gives text, isinstance(x, str) is true for text."""
    __metaclass__ = _StrType

    def __new__(cls, obj=u"", encoding=None, errors=None):
        if isinstance(obj, _unicode):
            return obj
        if isinstance(obj, (_bytes, bytearray)):
            return _bytes(obj).decode(encoding or "utf-8", errors or "replace")
        try:
            return _unicode(obj)
        except UnicodeError:
            try:
                return _bytes(obj).decode("utf-8", "replace")
            except Exception:
                return repr(obj).decode("utf-8", "replace")


def chr(n):                                             # noqa: A001
    if n < 0x10000:
        return unichr(n)
    return ("\\U%08x" % n).decode("unicode-escape")


def print(*args, **kw):                                 # noqa: A001
    """print() that never fails on Arabic text, whatever the console's encoding is."""
    kw.pop("flush", None)
    try:
        _print(*[a.encode("utf-8") if isinstance(a, _unicode) else a for a in args],
               **dict((k, u8(v)) for k, v in kw.items()))
    except Exception:
        pass


_print = getattr(__builtin__, "print")


def round(x, n=None):                                   # noqa: A001
    """Python 3 rounding: an int without n, and halves go to the even neighbour."""
    if n is not None:
        return __builtin__.round(x, n)
    r = __builtin__.round(x)
    if abs(x - int(x)) == 0.5:
        r = 2.0 * __builtin__.round(x / 2.0)
    return int(r)


range = xrange                                          # noqa: A001
map = itertools.imap                                    # noqa: A001
filter = itertools.ifilter                              # noqa: A001
zip = itertools.izip                                    # noqa: A001


class _Json(object):
    """The json module; dumps() gives text as in Python 3 (Python 2.7 gives a byte string)."""

    def dumps(self, *args, **kw):
        return uni(_json.dumps(*args, **kw))

    def __getattr__(self, name):
        return getattr(_json, name)


json = _Json()


class _TextFile(object):
    """A text file as Python 3 has it: unicode in and out, UTF-8 on disk."""
    _f = None

    def __init__(self, name, mode):
        self._f = io.open(u8(name), mode, encoding="utf-8", errors="replace")
        self._w = []
        self.name = name

    def write(self, text):
        self._w.append(text if isinstance(text, _unicode) else text.decode("utf-8", "replace"))
        if len(self._w) > 20000:
            self.flush()

    def writelines(self, lines):
        for line in lines:
            self.write(line)

    def flush(self):
        if self._w:
            data, self._w = u"".join(self._w), []
            self._f.write(data)
        self._f.flush()

    def close(self):
        if self._f is not None:
            try:
                if self._w:
                    self.flush()
            finally:
                self._f.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

    def __iter__(self):
        return iter(self._f)

    def __getattr__(self, name):
        return getattr(self._f, name)

    def __del__(self):
        try:
            self.close()
        except Exception:
            pass


def open(name, mode="r", *args, **kw):                  # noqa: A001
    if "b" in mode:
        return io.open(u8(name), mode)
    return _TextFile(name, mode)


class _Re(object):
    """The re module with Python 3's rule: text patterns know every alphabet, so \\w, \\b and
    upper/lower case also work for Arabic and accented letters."""

    def __getattr__(self, name):
        return getattr(_re, name)

    @staticmethod
    def _fl(pattern, flags):
        return flags | _re.UNICODE if isinstance(pattern, _unicode) else flags

    def compile(self, pattern, flags=0):
        return _re.compile(pattern, self._fl(pattern, flags))

    def search(self, pattern, string, flags=0):
        return _re.search(pattern, string, self._fl(pattern, flags))

    def match(self, pattern, string, flags=0):
        return _re.match(pattern, string, self._fl(pattern, flags))

    def split(self, pattern, string, maxsplit=0, flags=0):
        return _re.split(pattern, string, maxsplit, self._fl(pattern, flags))

    def findall(self, pattern, string, flags=0):
        return _re.findall(pattern, string, self._fl(pattern, flags))

    def finditer(self, pattern, string, flags=0):
        return _re.finditer(pattern, string, self._fl(pattern, flags))

    def sub(self, pattern, repl, string, count=0, flags=0):
        return _re.sub(pattern, repl, string, count, self._fl(pattern, flags))

    def subn(self, pattern, repl, string, count=0, flags=0):
        return _re.subn(pattern, repl, string, count, self._fl(pattern, flags))


re = _re_module = _Re()


# -----------------------------------------------------------------------------
# os: file names with Arabic or accented letters. enigma2 runs without a locale on DreamOS,
# so Python 2 would try to turn such names into ASCII.
# -----------------------------------------------------------------------------
def _ascii(args):
    for a in args:
        if isinstance(a, _unicode):
            try:
                a.encode("ascii")
            except UnicodeError:
                return False
        elif isinstance(a, _bytes):
            try:
                a.decode("ascii")
            except UnicodeError:
                return False
    return True


class _FileNames(object):
    """A module whose functions accept unicode names and return unicode names."""

    def __init__(self, module, sub=None):
        self._m = module
        for k, v in (sub or {}).items():
            setattr(self, k, v)

    def __getattr__(self, name):
        real = getattr(self._m, name)
        if not callable(real) or isinstance(real, type):
            return real
        always = name in ("listdir", "walk", "getcwd", "readlink", "getenv")

        def call(*args, **kw):
            if not always and _ascii(args):
                return real(*args, **kw)
            return _deepu(real(*_deep8(args), **kw))
        call.__name__ = _bytes(name)
        self.__dict__[name] = call
        return call


os = _FileNames(_os, {"path": _FileNames(_os.path)})


# -----------------------------------------------------------------------------
# Arabic on enigma2 5.0 (the "AIO" image of the Dreambox One and Two). Its text engine puts the letters where they come:
# not joined, and from left to right. There the plugin joins and orders them itself, see _needs() below. Older versions
# of DreamOS, and images whose engine was repaired, get the text as it is.
# -----------------------------------------------------------------------------
_TYPED = _re.compile(u"[\u05d0-\u05f2\u0621-\u064a\u066e-\u06d5\u06fa-\u06ff\u0750-\u077f]")    # letters as they are typed
_DONE = _re.compile(u"[\ufb50-\ufbff\ufe70-\ufefc]")                 # joined letters: somebody was here before
_UNIT = _re.compile(u"(?:[\ud800-\udbff][\udc00-\udfff]|.)[\u0300-\u036f\u200d\ufe0e\ufe0f\u20e3]*", _re.S)
_MARKS = _re.compile(u"[\u0610-\u061a\u064b-\u065f\u0670\u06d6-\u06dc\u06df-\u06e8\u06ea-\u06ed]")
_CODES = _re.compile(u"[\u200b-\u200f\u202a-\u202e\u2066-\u2069\ufeff]")
_MIRROR = dict(__builtin__.zip(u"()[]{}<>\xab\xbb\u2039\u203a\u2264\u2265", u")(][}{><\xbb\xab\u203a\u2039\u2265\u2264"))


def _letter_forms():
    """letter -> its forms: alone, at the end[, at the start, in the middle]"""
    forms, at = {}, 0xFE80
    for first, counts in ((0x621, "12222424244444222244444444"), (0x641, "4444444224")):
        for i, n in enumerate(counts):
            forms[unichr(first + i)] = u"".join([unichr(at + k) for k in xrange(int(n))])
            at += int(n)
    forms[u"\u0621"] = u"\u0621"
    for code, at, n in ((0x671, 0xFB50, 2), (0x67E, 0xFB56, 4), (0x686, 0xFB7A, 4), (0x698, 0xFB8A, 2), (0x6A4, 0xFB6A, 4),
                        (0x6A9, 0xFB8E, 4), (0x6AF, 0xFB92, 4), (0x6BE, 0xFBAA, 4), (0x6C1, 0xFBA6, 4), (0x6CC, 0xFBFC, 4),
                        (0x6D2, 0xFBAE, 2)):
        forms[unichr(code)] = u"".join([unichr(at + k) for k in xrange(n)])
    return forms


_FORMS = _letter_forms()
_LAM_ALEF = {u"\u0622": 0xFEF5, u"\u0623": 0xFEF7, u"\u0625": 0xFEF9, u"\u0627": 0xFEFB}


def _join(text):
    """Arabic letters in the form their neighbours ask for; vowel marks are left out."""
    text = _MARKS.sub(u"", text)
    out, i, n = [], 0, len(text)
    held = False                                        # the letter before reaches out to this one
    while i < n:
        c = text[i]
        after = text[i + 1:i + 2]
        forms = _FORMS.get(c)
        if forms is None:
            out.append(c)
            held = c in u"\u0640\u200d"
        elif c == u"\u0644" and after in _LAM_ALEF:
            out.append(unichr(_LAM_ALEF[after] + (1 if held else 0)))
            held = False
            i += 1
        else:
            reach = len(forms) == 4 and (len(_FORMS.get(after, u"")) > 1 or (after != u"" and after in u"\u0640\u200d"))
            held = held and len(forms) > 1
            out.append(forms[(3 if held else 2) if reach else (1 if held else 0)])
            held = reach
        i += 1
    return u"".join(out)


def _levels(units):
    """Unicode's bidirectional algorithm (UAX 9) for a paragraph without embedding codes; its first letter gives the
    direction. Returns (direction: 1 = right to left, kinds of the characters, their levels)."""
    kind = [u"ON" if len(u) > 1 and u[0] >= u"\ud800" and u[0] < u"\udc00" else unicodedata.bidirectional(u[0]) or u"ON" for u in units]
    n = len(units)
    base = 0
    for t in kind:
        if t in ("L", "R", "AL"):
            base = 0 if t == "L" else 1
            break
    edge = "R" if base else "L"
    was = kind[:]
    strong = before = edge
    for i in xrange(n):                                 # W1-W3
        t = kind[i]
        if t == "NSM":
            t = before
        if t in ("L", "R", "AL"):
            strong = t
        elif t == "EN" and strong == "AL":
            t = "AN"
        before = t
        kind[i] = "R" if t == "AL" else t
    for i in xrange(1, n - 1):                          # W4
        a, t, b = kind[i - 1:i + 2]
        if a == b and ((t in ("ES", "CS") and a == "EN") or (t == "CS" and a == "AN")):
            kind[i] = a

    def runs(names):
        i = 0
        while i < n:
            j = i
            while j < n and kind[j] in names:
                j += 1
            if j > i:
                yield i, j
            i = j + 1
    for i, j in __builtin__.list(runs(("ET",))):        # W5
        if (i and kind[i - 1] == "EN") or (j < n and kind[j] == "EN"):
            kind[i:j] = ["EN"] * (j - i)
    strong = edge
    for i in xrange(n):                                 # W6, W7
        if kind[i] in ("L", "R"):
            strong = kind[i]
        elif kind[i] == "EN":
            if strong == "L":
                kind[i] = "L"
        elif kind[i] != "AN":
            kind[i] = "ON"
    opened, pairs = [], []                              # N0: brackets go with what they enclose
    for i in xrange(n):
        if kind[i] == "ON" and units[i] in u"([{":
            opened.append(i)
        elif kind[i] == "ON" and units[i] in u")]}":
            for k in xrange(len(opened) - 1, -1, -1):
                if units[opened[k]] == _MIRROR[units[i]]:
                    pairs.append((opened[k], i))
                    del opened[k:]
                    break
    for i, j in sorted(pairs):
        inside = set(["L" if t == "L" else "R" for t in kind[i + 1:j] if t != "ON"])
        if inside:
            side = edge
            if edge not in inside:
                k = i - 1
                while k >= 0 and kind[k] == "ON":
                    k -= 1
                if k >= 0 and (kind[k] == "L") != (edge == "L"):
                    side = "R" if edge == "L" else "L"
            kind[i] = kind[j] = side
    for i, j in __builtin__.list(runs(("ON",))):        # N1, N2
        a = edge if i == 0 else ("L" if kind[i - 1] == "L" else "R")
        b = edge if j == n else ("L" if kind[j] == "L" else "R")
        kind[i:j] = [a if a == b else edge] * (j - i)
    if base:                                            # I1, I2
        level = [1 if t == "R" else 2 for t in kind]
    else:
        level = [{"L": 0, "R": 1}.get(t, 2) for t in kind]
    return base, was, level


def _turn(units, was, level, base):
    """One line in the order its letters stand on the screen."""
    n = i = len(units)
    level = level[:]
    while i and was[i - 1] in ("WS", "S", "B", "BN"):   # L1
        i -= 1
        level[i] = base
    units = [_MIRROR.get(u, u) if v & 1 else u for u, v in __builtin__.zip(units, level)]
    for v in xrange(max(level or [0]), 0, -1):          # L2
        i = 0
        while i < n:
            j = i
            while j < n and level[j] >= v:
                j += 1
            if j > i:
                units[i:j] = units[i:j][::-1]
                level[i:j] = level[i:j][::-1]
            i = j + 1
    return _CODES.sub(u"", u"".join(units))


def _order(text):
    units = _UNIT.findall(text)
    base, was, level = _levels(units)
    return _turn(units, was, level, base)


def _broken_lines(text, fits):
    """The lines of a text: broken in reading order at the spaces, then turned. fits(line) measures."""
    lines = []
    for part in text.split(u"\n"):
        units = _UNIT.findall(_join(part))
        base, was, level = _levels(units)

        def line(a, b):
            return _turn(units[a:b], was[a:b], level[a:b], base)
        ends = [i for i, u in enumerate(units) if u == u" "] + [len(units)]
        start = 0
        while ends:
            low, high = 0, len(ends) - 1                # the last end that fits
            if not fits(line(start, ends[high])):
                high = max(0, high - 1)
                while low < high:
                    mid = (low + high + 1) // 2
                    if fits(line(start, ends[mid])):
                        low = mid
                    else:
                        high = mid - 1
            else:
                low = high
            lines.append(line(start, ends[low]))
            start = ends[low] + 1
            del ends[:low + 1]
    return u"\n".join(lines)


def _rtl(text):
    return _TYPED.search(text) is not None and _DONE.search(text) is None


_seen = {}


def _visual(text):
    """Text (unicode) as an engine without Arabic has to get it."""
    out = _seen.get(text)
    if out is None:
        out = u"\n".join([_order(_join(line)) for line in text.split(u"\n")])
        if len(_seen) > 3000:
            _seen.clear()
        _seen[text] = out
    return out


# =============================================================================
# 2. ENIGMA2
# =============================================================================
class _Callbacks(list):
    """OpenATV's `signal.append(function)` on top of DreamOS's `signal.connect(function)`."""

    def attach(self, signal):
        self._signal = signal                           # both must live as long as the list
        self._link = signal.connect(self._fire)
        return self

    def _fire(self, *args):
        for func in self[:]:
            func(*args)

    def get(self):
        return self


class eTimer(_e.eTimer):
    def __init__(self):
        _e.eTimer.__init__(self)
        self.callback = _Callbacks().attach(self.timeout)

    def start(self, msec, single=False):
        return _e.eTimer.start(self, int(msec), bool(single))


class eConsoleAppContainer(_e.eConsoleAppContainer):
    def __init__(self):
        _e.eConsoleAppContainer.__init__(self)
        self._ss_cb = {}

    def _callbacks(self, name):
        if name not in self._ss_cb:
            self._ss_cb[name] = _Callbacks().attach(getattr(_e.eConsoleAppContainer, name).__get__(self))
        return self._ss_cb[name]

    appClosed = property(lambda self: self._callbacks("appClosed"))
    dataAvail = property(lambda self: self._callbacks("dataAvail"))

    def execute(self, *args):
        return _e.eConsoleAppContainer.execute(self, *_deep8(args))


class ePicLoad(_e.ePicLoad):
    def setPara(self, para):
        p = list(para)
        p[4] = bool(p[4])
        p[6] = u8(p[6])
        return _e.ePicLoad.setPara(self, tuple(p))

    def startDecode(self, path, x=0, y=0, in_background=True):
        return _e.ePicLoad.startDecode(self, u8(path), bool(in_background))


def gFont(name, size):
    return _e.gFont(u8(name), int(size))


def addFont(path, name, scale=100, replacement=0, *more):
    return _e.addFont(u8(path), u8(name), int(scale), int(replacement))


def loadPNG(path, *more):
    return _e.loadPNG(u8(path))


# ---- widgets ----------------------------------------------------------------
_NO_PIXMAP = _e.gPixmapPtr


_raw = getattr(_e, "_enigma", None)
_put_text = getattr(_raw, "eLabel_setText", None) or _e.eLabel.setText      # enigma2 itself, without anything other plugins put in between
_put_rows = getattr(_raw, "eListboxPythonMultiContent_setList", None) or _e.eListboxPythonMultiContent.setList
_broken = {}


def _needs(own=True):
    """True if Arabic has to be joined and ordered here: eight joined letters are much narrower than eight single ones.
    own: the plugin's texts, which go straight to enigma2; otherwise DreamOS's screens, where another plugin may help."""
    global unicodedata
    if own not in _broken:
        _broken[own] = False
        try:
            import unicodedata
            window = _e.eWindow(_e.getDesktop(0), 0)    # never shown
            label = _e.eLabel(window)
            label.setFont(gFont("SimplySportFont", 40))
            label.setNoWrap(1)
            width = []
            for n in (1, 8):
                (_put_text if own else _e.eLabel.setText)(label, u8(u"\u064a" * n))
                width.append(label.calculateSize().width())
            _broken[own] = width[0] > 3 and width[1] > 5.5 * width[0]
            label = None                                # before its window, as in every screen
            print("[SimplySports] Arabic is joined by %s (%d, %d)" % ("the plugin" if _broken[own] else "enigma2", width[0], width[1]))
        except Exception as err:
            print("[SimplySports] Arabic test: %s" % err)
    return _broken[own]


def _drawn(text, own=True):
    """Text for a widget, as a UTF-8 byte string."""
    if _broken.get(own, True) and text:
        text = uni(text)
        if isinstance(text, _unicode) and _rtl(text) and _needs(own):
            text = _visual(text)
    return u8(text)


class eLabel(_e.eLabel):
    _ss_text = None                                     # Arabic that is broken into lines here
    _ss_one = False                                     # one line only

    def setText(self, text):
        if self._ss_text is not None:
            self._ss_text = None
            _e.eLabel.setNoWrap(self, 1 if self._ss_one else 0)
        if text and _broken.get(True, True):
            text = uni(text)
            if _rtl(text) and _needs():
                self._ss_text = text
                return self._ss_lay()
        return _put_text(self, u8(text))

    def _ss_lay(self):
        """Lines are broken in reading order and then turned: enigma2 would start with the end of the text."""
        room = self.size().width()
        _e.eLabel.setNoWrap(self, 1)
        if self._ss_one or room < 20:
            return _put_text(self, u8(_visual(self._ss_text)))

        def fits(line):
            _put_text(self, u8(line))
            return self.calculateSize().width() <= room
        return _put_text(self, u8(_broken_lines(self._ss_text, fits)))

    def setNoWrap(self, one):
        self._ss_one = bool(one)
        if self._ss_text is None:
            return _e.eLabel.setNoWrap(self, one)
        self._ss_lay()

    def setFont(self, font):
        out = _e.eLabel.setFont(self, font)
        if self._ss_text is not None and not self._ss_one:
            self._ss_lay()
        return out

    def resize(self, size):
        out = _e.eLabel.resize(self, size)
        if self._ss_text is not None and not self._ss_one:
            self._ss_lay()
        return out


class ePixmap(_e.ePixmap):
    def setPixmap(self, pixmap):
        return _e.ePixmap.setPixmap(self, pixmap if pixmap is not None else _NO_PIXMAP())

    def setPixmapFromFile(self, path):
        return _e.ePixmap.setPixmapFromFile(self, u8(path))

    def setScale(self, value):                          # OpenATV: 1 = scale and keep the aspect ratio
        return _e.ePixmap.setScale(self, _e.ePixmap.SCALE_TYPE_ASPECT if value == 1 else value)

    def setPixmapScale(self, flags):
        return _e.ePixmap.setScale(self, _e.ePixmap.SCALE_TYPE_ASPECT if flags else _e.ePixmap.SCALE_TYPE_NONE)


# ---- list rows --------------------------------------------------------------
_MC = _e.eListboxPythonMultiContent
_TEXT_CELLS = (_MC.TYPE_TEXT, getattr(_MC, "TYPE_TEXT_ALPHABLEND", None))
_PIX_CELLS = (_MC.TYPE_PIXMAP, _MC.TYPE_PIXMAP_ALPHATEST, _MC.TYPE_PIXMAP_ALPHABLEND)
_KEEP = getattr(_e, "SCALE_ASPECT", 0)
_FILL = getattr(_e, "SCALE_STRETCH", _KEEP)
_PLAIN = getattr(_e, "SCALE_NONE", 0)


def _cell(c):
    """One cell for DreamOS, or None when there is nothing to draw."""
    n = len(c)
    kind = c[0]
    if kind in _PIX_CELLS:
        if c[5] is None:
            return None
        flags = c[8] if n > 8 and c[8] else 0           # OpenATV: 4 = scale, 8 = keep the aspect ratio
        flags = (_KEEP if flags & 8 else _FILL) if flags & 4 else _PLAIN
        return (kind, c[1], c[2], c[3], c[4], c[5], c[6] if n > 6 else None, c[7] if n > 7 else None, flags)
    if kind in _TEXT_CELLS:
        text = c[7]
        if type(text) is not _bytes:
            c = list(c)
            c[7] = _drawn(text) if isinstance(text, _unicode) else (u8(str(text)) if text is not None else b"")
            return tuple(c[:14])
        return c if n <= 14 else c[:14]                 # DreamOS has no rounded cells (15th value)
    return c


def _row(row):
    if type(row) not in (list, tuple) or not row:
        return row
    out = [row[0]]
    for c in row[1:]:
        if type(c) is tuple and c:
            c = _cell(c)
            if c is not None:
                out.append(c)
    return out


class eListboxPythonMultiContent(_e.eListboxPythonMultiContent):
    """Takes the rows exactly as plugin.py builds them and gives them back unchanged."""
    _src = ()
    _build = None

    def setList(self, rows):
        self._src = rows
        if self._build is None:
            self._out = [_row(r) for r in rows]
        else:
            self._out = [tuple(r) if isinstance(r, (list, tuple)) else (r,) for r in rows]
        return (_put_rows if _broken.get(True) else _MC.setList)(self, self._out)

    def updateEntry(self, index, row):
        if 0 <= index < len(self._out):
            try:
                self._src[index] = row
            except TypeError:
                pass
            self._out[index] = _row(row)
            _MC.invalidateEntry(self, index)

    def invalidateEntry(self, index):
        if self._build is None and 0 <= index < len(self._out):
            self._out[index] = _row(self._src[index])
        return _MC.invalidateEntry(self, index)

    def invalidate(self):
        if self._build is None and len(self._src) == len(getattr(self, "_out", ())):
            self._out[:] = [_row(r) for r in self._src]
        return _MC.invalidate(self)

    def setBuildFunc(self, func, *more):
        self._build = func
        if func is None:
            return _MC.setBuildFunc(self, None)
        return _MC.setBuildFunc(self, lambda *a: _row(func(*a)), *more)

    def getCurrentSelection(self):
        i = _MC.getCurrentSelectionIndex(self)
        return self._src[i] if 0 <= i < len(self._src) else None


_SC = _e.eListboxPythonStringContent


class eListboxPythonStringContent(_SC):
    """A plain list: texts, or tuples whose first item is the text."""
    _src = ()

    def setList(self, rows):
        self._src = rows
        return _SC.setList(self, [((_drawn(r[0]),) + tuple(r[1:])) if isinstance(r, tuple) and r else _drawn(r) for r in rows])

    def getCurrentSelection(self):
        i = _SC.getCurrentSelectionIndex(self)
        return self._src[i] if 0 <= i < len(self._src) else None


from Components.MenuList import MenuList as _MenuList   # noqa: E402


class _SSBaseMenuList(_MenuList):
    """plugin.py's MenuList is built on this one."""

    def __init__(self, list, enableWrapAround=False, content=eListboxPythonStringContent, *args, **kw):
        if content is _MC:
            content = eListboxPythonMultiContent
        elif content is _SC:
            content = eListboxPythonStringContent
        _MenuList.__init__(self, list, enableWrapAround, content, *args, **kw)


# ---- components and screens -------------------------------------------------
from Components.Label import Label as _Label            # noqa: E402
from Components.Pixmap import Pixmap as _Pixmap         # noqa: E402
from Components.ActionMap import ActionMap as _ActionMap    # noqa: E402
from Screens.Screen import Screen as _Screen            # noqa: E402
from Screens.MessageBox import MessageBox as _MessageBox    # noqa: E402
from Screens.ChoiceBox import ChoiceBox as _ChoiceBox   # noqa: E402
from Plugins.Plugin import PluginDescriptor as _PluginDescriptor    # noqa: E402
from Tools.LoadPixmap import LoadPixmap as _LoadPixmap  # noqa: E402


class Label(_Label):
    GUI_WIDGET = eLabel

    def setText(self, text):
        self.message = text
        if self.instance:
            self.instance.setText(text or "")


class Pixmap(_Pixmap):
    GUI_WIDGET = ePixmap

    def postWidgetCreate(self, instance):
        # DreamOS cross-fades every picture change of a Pixmap; the plugin's own frames must not
        _Pixmap.postWidgetCreate(self, instance)
        try:
            instance.setDefaultAnimationEnabled(False)
        except Exception:
            pass


def LoadPixmap(path=None, desktop=None, cached=False, **more):
    path = u8(path)
    if not path or not _os.path.isfile(path):
        return None
    return _LoadPixmap(path, desktop, cached)


# key groups DreamOS does not have, and the one with the same actions
_KEY_GROUPS = {"InfobarBouquetActions": "ChannelSelectBaseActions"}
# the keys < > have other names on DreamOS
_KEY_NAMES = {"nextService": "nextBouquet", "prevService": "prevBouquet"}


class ActionMap(_ActionMap):
    """OpenATV's meaning of the key groups with DreamOS's key map."""

    def __init__(self, contexts=(), actions=None, prio=0):
        names = []
        for c in contexts:
            c = u8(_KEY_GROUPS.get(c, c))
            if c not in names:
                names.append(c)
        # OpenATV reports LEFT/RIGHT on release here; a map behind a list (prio >= 0) needs that
        self._ss_release = prio >= 0 and "InfobarSeekActions" in names
        if "ColorActions" in names and "InfobarSeekActions" in names:
            names.remove("InfobarSeekActions")          # the older remote winds with RED and BLUE
        if "EPGSelectActions" in names and "InfobarEPGActions" in names:
            names.remove("InfobarEPGActions")           # INFO a second time, on release
        _ActionMap.__init__(self, names, actions if actions is not None else {}, prio)

    def action(self, context, action):
        """DreamOS names a held key "downRepeated" and a released one "rightUp"; on OpenATV holding a key repeats "down"."""
        if action not in self.actions:
            if action.endswith("Repeated"):
                action = action[:-8]
            elif action in ("leftUp", "rightUp") and self._ss_release:
                action = action[:-2]
            else:
                action = _KEY_NAMES.get(action, action)
            if action not in self.actions:
                return 0
        return _ActionMap.action(self, context, action)


def _skin_picture(name):
    """The file DreamOS will load for pixmap="name"; None when there is no such file."""
    from Tools.Directories import resolveFilename, SCOPE_SKIN_IMAGE
    name = u8(name)
    for n in (name, name[:-4] + ".svg"):
        path = n if n.startswith("/") else resolveFilename(SCOPE_SKIN_IMAGE, n)
        if _os.path.isfile(path):
            return path
    return None


def _parse_skin(xml_text):
    """The screen's own skin text -> XML element. DreamOS ends the GUI when a skin names a picture
    that does not exist, so such names are left out."""
    from xml.etree import cElementTree as ET
    root = ET.fromstring(u8(xml_text))
    for el in root.iter():
        if "pixmap" in el.attrib:
            path = _skin_picture(el.attrib["pixmap"])
            if path:
                el.attrib["pixmap"] = path
            else:
                del el.attrib["pixmap"]
        for k, v in el.attrib.items():
            if isinstance(v, _unicode):
                el.attrib[k] = v.encode("utf-8")
    return root


class Screen(_Screen):
    def __init__(self, session, parent=None, *args, **kw):
        _Screen.__init__(self, session, parent)

    def _get_parsed(self):
        d = self.__dict__
        if d.get("_ss_parsed") is None:
            text = getattr(self, "skin", None)
            if not text:
                raise AttributeError("parsedSkin")
            d["_ss_parsed"] = _parse_skin(text[0] if isinstance(text, tuple) else text)
        return d["_ss_parsed"]

    def _set_parsed(self, value):
        self.__dict__["_ss_parsed"] = value

    parsedSkin = property(_get_parsed, _set_parsed)     # skin.py asks for it before it reads .skin

    def setTitle(self, title):
        return _Screen.setTitle(self, u8(title))


def _known(cls, kw):
    """The named arguments that DreamOS's version of a system screen also has."""
    code = cls.__init__.__func__.__code__
    names = code.co_varnames[:code.co_argcount]
    return dict((_bytes(k), _deep8(v)) for k, v in kw.items() if _bytes(k) in names)


class MessageBox(_MessageBox):
    def __init__(self, session, text, *args, **kw):
        _MessageBox.__init__(self, session, u8(text), *_deep8(args), **_known(_MessageBox, kw))
        self["text"].GUI_WIDGET = eLabel


class ChoiceBox(_ChoiceBox):
    def __init__(self, session, title="", list=(), keys=None, selection=0, **kw):   # plugin.py looks for "selection"
        self._ss_items = [x for x in list]
        shown = [(_drawn(x[0], False),) + tuple(x[1:]) for x in self._ss_items]
        self._ss_shown = shown
        kw.update(keys=_deep8(keys), selection=selection)
        _ChoiceBox.__init__(self, session, u8(title), shown, **_known(_ChoiceBox, kw))
        self["text"].GUI_WIDGET = eLabel

    def close(self, *result):
        # give back the entry plugin.py passed in, not the converted one
        if result:
            for mine, theirs in __builtin__.zip(self._ss_shown, self._ss_items):
                if result[0] is mine:
                    result = (theirs,) + result[1:]
                    break
        return _ChoiceBox.close(self, *result)


try:
    from Screens.VirtualKeyBoard import VirtualKeyBoard as _VirtualKeyBoard

    class VirtualKeyBoard(_VirtualKeyBoard):
        def __init__(self, session, title="", text="", **more):
            _VirtualKeyBoard.__init__(self, session, title=u8(title), text=u8(text or ""))

        def close(self, *result):
            return _VirtualKeyBoard.close(self, *[uni(r) for r in result])
except ImportError:
    VirtualKeyBoard = None


class PluginDescriptor(_PluginDescriptor):
    def __init__(self, *args, **kw):
        # the main menu draws the texts that this function returns, and only byte strings ("<not-a-string>")
        fnc = kw.get("fnc")
        if fnc is not None and kw.get("where") == _PluginDescriptor.WHERE_MENU:
            kw["fnc"] = lambda *a, **k: _deep8(fnc(*a, **k))
        _PluginDescriptor.__init__(self, *_deep8(args), **dict((_bytes(k), _deep8(v)) for k, v in kw.items()))


# ---- services, EPG, recording -----------------------------------------------
class eServiceReference(_e.eServiceReference):
    """Accepts unicode; the player options that OpenATV reads from "url#User-Agent=...&Referer=..."
    are set with DreamOS's own calls. toString(), getName() and getPath() stay as they are (byte
    strings): Navigation, timers and the movie player print and join them."""

    def __init__(self, *args):
        options = u""
        args = list(args)
        for i, a in enumerate(args):
            if isinstance(a, (_bytes, _unicode)):
                a = u8(a)
                if b"#User-Agent=" in a or b"#user-agent=" in a:
                    a, options = _split_options(a, whole=len(args) == 1)
                args[i] = a
        _e.eServiceReference.__init__(self, *args)
        if options:
            _set_options(self, options)

    def setName(self, name):
        return _e.eServiceReference.setName(self, _drawn(name, False))      # shown by DreamOS's info bar


def _split_options(text, whole):
    """('4097:0:...:http%3a//x/y#User-Agent=UA&Referer=R:Name') -> (reference without them, 'User-Agent=...')"""
    head, tail = text.split(b"#", 1)
    name = b""
    if whole and b":" in tail:
        tail, name = tail.split(b":", 1)
        name = b":" + name
    return head + name, tail


def _set_options(ref, options):
    import urllib
    headers = {}
    for part in options.split(b"&"):
        if b"=" not in part:
            continue
        key, value = part.split(b"=", 1)
        value = urllib.unquote(value)
        if key.lower() == b"user-agent":
            ref.setUserAgent(value)
        else:
            headers[key] = value
    if headers:
        try:
            ref.setTransportHeaders(headers)
        except Exception as err:
            print("[SimplySports] stream headers not set: %s" % err)


class _Result(object):
    """An enigma2 object whose methods take and return unicode."""
    __slots__ = ("_o",)

    def __init__(self, obj):
        self._o = obj

    def __getattr__(self, name):
        member = getattr(self._o, name)
        if not callable(member):
            return _wrap(member)

        def call(*args):
            return _wrap(member(*[_deep8(a._o if isinstance(a, _Result) else a) for a in args]))
        return call

    def __nonzero__(self):
        return bool(self._o)


def _wrap(x):
    if x is None or isinstance(x, (int, long, float, bool, _unicode)):
        return x
    if isinstance(x, _bytes):
        return x.decode("utf-8", "replace")
    if type(x) in (list, tuple):
        return type(x)([_wrap(i) for i in x])
    if isinstance(x, _e.eServiceReference):
        return x
    if type(x).__module__ in ("enigma", "_enigma") and type(x).__name__.startswith(("eServiceEvent", "iListable", "iStatic", "iService", "eServiceCenter")):
        return _Result(x)
    return x


class eServiceCenter(object):
    @staticmethod
    def getInstance():
        return _Result(_e.eServiceCenter.getInstance())


class eEPGCache(object):
    """OpenATV's search constants on DreamOS's EPG."""
    SIMILAR_BROADCASTINGS_SEARCH = _e.eEPGCache.SIMILAR_BROADCASTINGS_SEARCH
    EXAKT_TITLE_SEARCH = _e.eEPGCache.EXAKT_TITLE_SEARCH
    PARTIAL_TITLE_SEARCH = _e.eEPGCache.PARTIAL_TITLE_SEARCH
    PARTIAL_DESCRIPTION_SEARCH = getattr(_e.eEPGCache, "PARTIAL_DESCRIPTION_SEARCH", None)      # not in older versions
    CASE_CHECK = _e.eEPGCache.CASE_CHECK
    NO_CASE_CHECK = _e.eEPGCache.NO_CASE_CHECK

    @staticmethod
    def getInstance():
        return _Result(_e.eEPGCache.getInstance())


def make_timer_entry(ref, begin, end, name, desc):
    """The recording timer plugin.py sets for a match (DreamOS wants a ServiceReference)."""
    from RecordTimer import RecordTimerEntry
    from ServiceReference import ServiceReference
    return RecordTimerEntry(ServiceReference(ref.toString()), int(begin), int(end), u8(name), u8(desc), None, False, True, 0)


try:
    from Screens.InfoBar import MoviePlayer as _MoviePlayer

    class StreamPlayer(_MoviePlayer):
        """DreamOS's movie player for a highlight: Exit and the end of the video lead straight back,
        and the TV channel that was on before plays again."""
        ENABLE_RESUME_SUPPORT = False

        def __init__(self, session, service):
            self._ss_before = session.nav.getCurrentlyPlayingServiceReference()
            _MoviePlayer.__init__(self, session, service)
            self.skinName = "MoviePlayer"
            self._serviceName = u8(service.getName()) or "SimplySports"
            self["ss_exit"] = ActionMap(["OkCancelActions"], {"cancel": self._ss_exit}, -1)

        def _ss_exit(self):
            """EXIT as on OpenATV: first the info bar goes, then the player (DreamOS only knows TV and STOP)."""
            if self.shown:
                self.hide()
            else:
                self.handleLeave("quit")

        def handleLeave(self, how):
            self.is_closing = True
            self.close()

        def close(self, *result):
            nav, before = self.session.nav, self._ss_before
            if before is not None:
                nav.playService(before)
            else:
                nav.stopService()
            return _MoviePlayer.close(self)
except Exception as _err:                               # the plugin then uses its own SimplePlayer
    print("[SimplySports] movie player: %s" % _err)


# ---- a safety net for system screens ----------------------------------------
def _accept_unicode(cls, name):
    """Let cls.name() also take unicode text. Only calls that would raise a TypeError on DreamOS
    change; byte strings go through as before."""
    try:
        raw = getattr(cls, name)
        if getattr(raw, "_ss_unicode", False):
            return

        def method(self, text, *more):
            return raw(self, text.encode("utf-8") if isinstance(text, _unicode) else text, *more)
        method._ss_unicode = True
        method.__name__ = _bytes(name)
        setattr(cls, name, method)
    except Exception as err:
        print("[SimplySports] unicode for %s: %s" % (name, err))


_accept_unicode(_e.eLabel, "setText")
_accept_unicode(_e.eWindow, "setTitle")


# =============================================================================
# 3. WEB REQUESTS
# DreamOS images carry very different Twisted / pyOpenSSL versions, or no pyOpenSSL at all.
# Python's own ssl works on all of them, so the requests run in a few worker threads; the
# rest of the plugin still sees Twisted's Deferreds.
# =============================================================================
import httplib                                          # noqa: E402
import Queue                                            # noqa: E402
import socket                                           # noqa: E402
import ssl                                              # noqa: E402
import urlparse                                         # noqa: E402
from twisted.internet import defer, reactor             # noqa: E402


class _Workers(object):
    """A few daemon threads that end when there is nothing to do."""
    MAX = 10
    KEEP_S = 15

    def __init__(self):
        self.jobs = Queue.Queue()
        self.lock = threading.Lock()
        self.count = self.idle = 0

    def add(self, job):
        with self.lock:
            self.jobs.put(job)
            if self.jobs.qsize() > self.idle and self.count < self.MAX:
                self.count += 1
                t = threading.Thread(target=self._run)
                t.daemon = True
                t.start()

    def _run(self):
        lines = {}                                      # this thread's open connections
        while True:
            with self.lock:
                self.idle += 1
            try:
                job = self.jobs.get(True, self.KEEP_S)
            except Queue.Empty:
                job = None
            with self.lock:
                self.idle -= 1
                if job is None and self.jobs.empty():
                    self.count -= 1
                    break
            if job is not None:
                try:
                    job(lines)
                except Exception:
                    traceback.print_exc()
        for c in lines.values():
            c.close()


_workers = _Workers()


class Error(Exception):
    """A web answer that is not a page (twisted.web.error.Error looks the same to the plugin)."""

    def __init__(self, status, message=b"", response=b""):
        Exception.__init__(self, "%s %s" % (status, message))
        self.status = _bytes(status)
        self.message = message
        self.response = response


def _context():
    try:
        ctx = ssl._create_unverified_context()
    except AttributeError:
        return None
    return ctx


def _fetch(lines, url, headers, timeout, target=None):
    """GET url with this thread's open connections. Returns (status, reason, headers, body)."""
    url = u8(url)
    for _hop in range(8):
        p = urlparse.urlsplit(url)
        key = (p.scheme, p.netloc)
        conn = lines.pop(key, None)
        old = conn is not None
        if not old:
            if p.scheme == "https":
                ctx = _context()
                conn = httplib.HTTPSConnection(p.netloc, timeout=timeout, **({"context": ctx} if ctx else {}))
            else:
                conn = httplib.HTTPConnection(p.netloc, timeout=timeout)
        elif conn.sock is not None:
            conn.sock.settimeout(timeout)
        path = p.path or "/"
        if p.query:
            path += "?" + p.query
        try:
            conn.request("GET", path, None, headers)
            r = conn.getresponse()
            status, move = r.status, r.getheader("location")
            if status in (301, 302, 303, 307, 308) and move:
                r.read()
                body = None
            elif target is not None and status == 200:
                body = _to_file(r, target)
            else:
                body = r.read()
                if (r.getheader("content-encoding") or "").lower() == "gzip":
                    body = zlib.decompress(body, 16 + zlib.MAX_WBITS)
        except (httplib.HTTPException, socket.error, ssl.SSLError) as err:
            conn.close()
            if old and not isinstance(err, socket.timeout):
                continue                                # the server had closed the old connection
            raise
        if r.will_close:
            conn.close()
        else:
            lines[key] = conn
        if body is None:
            url = urlparse.urljoin(url, move)
            continue
        return status, r.reason, r.getheaders(), body
    raise Error(310, b"too many redirects")


def _to_file(r, target):
    part = target + b".part"
    want, got = r.getheader("content-length") or "", 0
    try:
        with io.open(part, "wb") as f:
            while True:
                block = r.read(65536)
                if not block:
                    break
                f.write(block)
                got += len(block)
        if want.isdigit() and got != int(want):         # Python 2.7 does not notice a connection that broke off
            raise httplib.IncompleteRead(b"", int(want) - got)
        _os.rename(part, target)
    except Exception:
        try:
            _os.remove(part)
        except OSError:
            pass
        raise
    return b""


def _background(work):
    """Run work(lines) in a worker; the Deferred fires in the main thread."""
    state = {"gone": False}

    def forget(_d):
        state["gone"] = True
    d = defer.Deferred(forget)

    def job(lines):
        if state["gone"]:
            return
        try:
            result, ok = work(lines), True
        except Exception as err:
            result, ok = err, False

        def finish():
            if state["gone"] or d.called:
                return
            if ok:
                d.callback(result)
            else:
                d.errback(result)
        reactor.callFromThread(finish)
    _workers.add(job)
    return d


def _plain_headers(headers, packed=True):
    out = {"Accept-Encoding": "gzip" if packed else "identity"}
    if headers is None:
        return out
    if hasattr(headers, "getAllRawHeaders"):
        for k, v in headers.getAllRawHeaders():
            out[u8(k)] = b", ".join([u8(i) for i in v])
    else:
        for k, v in headers.items():
            out[u8(k)] = u8(v)
    return out


class _Response(object):
    def __init__(self, status, reason, headers, body):
        self.code = status
        self.phrase = reason
        self.length = len(body)
        self.body = body
        self._h = headers

    @property
    def headers(self):
        from twisted.web.http_headers import Headers
        h = Headers()
        for k, v in self._h:
            h.addRawHeader(k, v)
        return h


class Agent(object):
    def __init__(self, *args, **kw):
        pass

    def request(self, method, uri, headers=None, bodyProducer=None):
        h = _plain_headers(headers)
        return _background(lambda lines: _Response(*_fetch(lines, uri, h, 20)))


class HTTPConnectionPool(object):
    """Only the attributes plugin.py sets."""
    maxPersistentPerHost = 10

    class _factory(object):
        noisy = False

    def __init__(self, *args, **kw):
        pass


def readBody(response):
    if isinstance(response, _Response):
        return defer.succeed(response.body)
    from twisted.web.client import readBody as real
    return real(response)


def getPage(url, *args, **kw):
    h = _plain_headers(kw.get("headers"))
    timeout = kw.get("timeout") or 20

    def work(lines):
        status, reason, _h, body = _fetch(lines, url, h, timeout)
        if status != 200:
            raise Error(status, reason, body)
        return body
    return _background(work)


def downloadPage(url, target, *args, **kw):
    h = _plain_headers(kw.get("headers"), packed=False)
    timeout = kw.get("timeout") or 20
    target = u8(target)

    def work(lines):
        status, reason, _h, body = _fetch(lines, url, h, timeout, target)
        if status != 200:
            raise Error(status, reason, body)
    return _background(work)


# =============================================================================
# 4. THE UPDATE FROM GITHUB
# =============================================================================
# files that belong together; plugin.py last, so that it never runs with an older layer
UPDATE_FILES = ("dreamos.py", "isl_league.py", "themes/__init__.py", "themes/fantasy/__init__.py",
                "themes/fantasy/cards.py", "themes/fantasy/globe.py", "themes/fantasy/pictures.py",
                "themes/fantasy/screen.py", "themes/fantasy/strings.py", "plugin.py")


def _drop_new(folder):
    for name in UPDATE_FILES:
        try:
            _os.remove(_os.path.join(folder, name) + ".new")
        except OSError:
            pass


def update_files(folder):
    """[(file on GitHub, file here)] for the plugin's update; each comes in as <file>.new first."""
    folder = u8(folder)
    _drop_new(folder)                                   # left over from an update that was interrupted
    return [(name, _os.path.join(folder, name) + ".new") for name in UPDATE_FILES]


def finish_update(folder):
    """Put the new files in place together, but only if plugin.py and dreamos.py both arrived and
    Python 2.7 can read every file. Returns (number of files, "") or (0, reason)."""
    folder = u8(folder)
    ready = []
    reason = ""
    for name in UPDATE_FILES:
        new = _os.path.join(folder, name) + ".new"
        try:
            with io.open(new, "rb") as f:
                compile(f.read().replace(b"\r\n", b"\n") + b"\n", name, "exec")
            ready.append((name, new, new[:-4]))
        except IOError:
            if name in ("plugin.py", "dreamos.py"):
                reason = name + " could not be downloaded"
        except (SyntaxError, TypeError, ValueError) as err:
            reason = "%s: %s" % (name, err)
        if reason:
            _drop_new(folder)
            return 0, reason
    for _name, new, target in ready:
        _os.rename(new, target)
        for old in (target + "c", target + "o"):
            try:
                _os.remove(old)
            except OSError:
                pass
    return len(ready), ""


__all__ = [
    # language
    "ss_strftime", "ss_strptime", "ss_keep_order", "html_unescape", "str", "chr", "print", "round", "range", "map", "filter", "zip",
    "open", "json", "re", "_re_module", "os",
    # enigma2
    "eTimer", "eConsoleAppContainer", "ePicLoad", "gFont", "addFont", "loadPNG", "eListboxPythonMultiContent",
    "eServiceReference", "eServiceCenter", "eEPGCache", "_SSBaseMenuList",
    "Label", "Pixmap", "ActionMap", "Screen", "MessageBox", "ChoiceBox", "VirtualKeyBoard",
    "PluginDescriptor", "LoadPixmap",
    # web requests
    "Agent", "HTTPConnectionPool", "readBody", "getPage", "downloadPage",
]
try:
    _version = _e.getEnigmaVersionString()
except Exception:
    _version = "?"
print("[SimplySports] DreamOS: enigma2 %s, Python %d.%d.%d" % ((_version,) + tuple(sys.version_info[:3])))
