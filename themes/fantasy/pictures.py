# -*- coding: utf-8 -*-
"""Pictures of the Fantasy theme: ball frames, crests and shapes, each loaded once.

Ball frames are 8-bit PNGs (0.34 MB each in memory, a quarter of a 32-bit picture) and stay
loaded while a Fantasy screen is open. Crests come as 500 px files; ePicLoad scales them to
exactly the size they are shown at, which costs a receiver 20 - 40 ms per crest. That is why
the screen asks for them ahead of time and never waits for one while the ball is moving."""
from __future__ import absolute_import, division, unicode_literals
import collections
import os
import time
from enigma import ePicLoad, getDesktop
from Tools.LoadPixmap import LoadPixmap
import sys
if sys.version_info[0] < 3:
    from ...dreamos import *            # DreamOS (Python 2.7): see dreamos.py

_frames = {}                              # path -> pixmap
_crests = collections.OrderedDict()       # (path, size) -> (pixmap, decoder, file time); least recently used first
_sizes = {}                               # path -> set of sizes in _crests
_bytes = [0]
_users = [0]
load_times = []                           # seconds per ball frame: how fast is this receiver?


def budget():
    """Memory for crests: 8 MB at 1920x1080 (about 45 teams in all three sizes), less for smaller screens."""
    return max(4.0, 8.0 * (getDesktop(0).size().width() / 1920.0) ** 2) * 1048576


def acquire():
    _users[0] += 1


def release():
    """The last Fantasy screen has closed: free the memory."""
    _users[0] = max(0, _users[0] - 1)
    if not _users[0]:
        _frames.clear()
        _crests.clear()
        _sizes.clear()
        _bytes[0] = 0


def picture(path, film=False):
    """A picture of the theme (ball frame, light, shape) or None."""
    pix = _frames.get(path)
    if pix is None and os.path.exists(path):
        t0 = time.time()
        pix = LoadPixmap(path=path, cached=False)
        if pix:
            _frames[path] = pix
            if film and len(load_times) < 40:       # film frames are all the same size
                load_times.append(time.time() - t0)
    return pix


def loaded(path):
    return path in _frames


def drop(folder):
    """Forget the pictures of one folder (the other ball finish)."""
    for path in [p for p in _frames if p.startswith(folder)]:
        del _frames[path]


def _file_time(path):
    try:
        return os.path.getmtime(path)
    except (OSError, TypeError):
        return None


def _forget(key):
    if _crests.pop(key, None) is not None:
        _bytes[0] -= key[1] * key[1] * 4
        _sizes.get(key[0], set()).discard(key[1])


def ready(path, size):
    """The logo if it is loaded at this size, without touching the disk image; else None."""
    hit = _crests.get((path, size))
    if hit is None:
        return None
    if hit[2] != _file_time(path):                 # a new file has been downloaded
        _forget((path, size))
        return None
    _crests[(path, size)] = _crests.pop((path, size))
    return hit[0]


def nearest(path, size):
    """The loaded logo closest to this size (the widget scales it), or None."""
    have = _sizes.get(path)
    return ready(path, min(have, key=lambda s: abs(s - size) - (s > size) * 0.5)) if have else None


def crest(path, size):
    """A team or competition logo scaled to fit size x size (transparent borders), or None."""
    if not path or size < 1:
        return None
    pix = ready(path, size)
    if pix is not None:
        return pix
    stamp = _file_time(path)
    if stamp is None:
        return None
    dec = None
    try:
        # resize mode 1 averages the source pixels (smooth edges); the background is transparent.
        # The decoder object must live as long as its pixmap.
        dec = ePicLoad()
        dec.setPara((size, size, 1, 1, 0, 1, "#FF000000"))
        if dec.startDecode(path, 0, 0, False) == 0:
            pix = dec.getData()
        if not pix:
            pix = LoadPixmap(path=path, cached=False)          # the widget scales it
    except Exception:
        pix = None
    if not pix:
        return None
    _crests[(path, size)] = (pix, dec, stamp)
    _sizes.setdefault(path, set()).add(size)
    _bytes[0] += size * size * 4
    limit = budget()
    while _bytes[0] > limit and len(_crests) > 12:
        _forget(next(iter(_crests)))
    return pix
