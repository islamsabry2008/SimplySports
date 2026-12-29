# -*- coding: utf-8 -*-
"""Fantasy theme: the main screen as a football globe.

HOW IT FITS IN
    FantasyGlobeScreen is the plugin's own SimpleSportsScreen with another skin. The parent
    keeps doing all the work: it fetches, sorts and filters the matches, builds its list,
    owns the ActionMap and opens every other screen. Its match list is still there, but
    hidden: it is the selection model. Turning the ball moves the selection in that list, so
    OK, the colour keys, INFO, 0-9 and CH+/- work without a single change.

WIDGET POOL
    Nothing is created or destroyed after the skin is applied. Three card slots (2 = nearest,
    1 and 0 = the sides; their zPosition grows with nearness), one signpost, one light, one
    ball. While the ball rolls only seven widgets move; everything else waits for the landing.

IF ANYTHING GOES WRONG
    during setup, the parent's skin stays in place and the user simply sees the default theme.
"""
from __future__ import absolute_import, division, unicode_literals
import datetime
import os
import re
import time
from xml.etree.ElementTree import fromstring
from enigma import eTimer, ePoint, eSize, gFont, gRGB, getDesktop
from Components.ActionMap import ActionMap
from Components.GUIComponent import GUIComponent
from Components.Label import Label
from Components.Pixmap import Pixmap
from ... import plugin as P
from . import ASSETS, FOLDER, cards, globe, option, pictures, strings
from .globe import ARABIC_ROOM, ARABIC_SPOTS, NAME_ROOM, SIDE_SPOTS, SPOTS
import sys
if sys.version_info[0] < 3:
    from ...dreamos import *            # DreamOS (Python 2.7): see dreamos.py

FONT = "SimplySportFont"
now = getattr(time, "monotonic", time.time)
date_name = getattr(P, "ss_strftime", lambda when, fmt: when.strftime(fmt))     # names of days and months (plugin 7.8)

BALL_RADIUS, BALL_BOX = 432.0, 876.0        # design px: the ball's outline and the size of its picture
CREST, SIDE = 96.0, 0.62                    # crest on the front card; size of the side cards
PARTS = ("h", "a", "s", "t", "hn", "an")
# widths the pictures exist in: 1280, 1920 and 2560 px wide screens (others are scaled by the widget)
BALLS, STAGES, SHAPES = (584, 876, 1168), (1280, 1920, 2560), {"plate": (320, 480, 640), "pill": (120, 180, 240)}
SIDES = ("l", "r")
FORMS = tuple("fx_%s_f%d" % (s, i) for s in SIDES for i in range(5))
PICTURES = ("fx_ball", "fx_plate", "fx_patch", "fx_pill", "fx_v_l", "fx_l_logo", "fx_r_logo", "fx_comp_logo") + FORMS + \
    tuple("fx_c%d_%s" % (c, p) for c in (0, 1, 2) for p in ("h", "a"))
# one-line texts that shrink to fit: name -> (font size, smallest size)
FITTED = {"fx_l_name": (38, 20), "fx_r_name": (38, 20), "fx_comp": (24, 14), "fx_comp_sub": (18, 12), "fx_ven": (21, 13),
          "fx_tv": (21, 13), "fx_when": (21, 13), "fx_row": (19, 12), "fx_l_cap": (17, 11), "fx_r_cap": (17, 11), "fx_badge": (19, 12)}
LABELS = ("fx_count", "fx_foot", "fx_v_t", "fx_v_s", "fx_l_ttl", "fx_r_ttl", "fx_l_txt", "fx_r_txt", "fx_comp_cap", "fx_ven_cap",
          "fx_tv_cap", "fx_when_cap") + \
    tuple("fx_c%d_%s" % (c, p) for c in (0, 1, 2) for p in ("s", "t", "hn", "an")) + \
    tuple("fx_%s_%s" % (s, n) for s in SIDES for n in ("big", "bcap", "btr", "bar")) + \
    tuple("fx_%s_%s%d" % (s, n, i) for s in SIDES for n in ("k", "v", "t", "b") for i in range(4))
# text on the ball by finish: front card, side cards, the loser of a finished match, favourite teams, small line,
# signpost on the upper / lower panel, status on the side cards by state.
# "under" is the shade of the panels (Centre, Side, V = signpost) in both views: without a GPU enigma2
# blends the edges of letters with the label's background colour, not with the picture behind it
INK = {
    "neon": {"front": 0xFFFFFF, "side": 0xC3D2F5, "lost": 0x8FA3D6, "fav": 0xFFD75A, "foot": 0xA9C6FF, "sign": {"U": 0xC3D2F5, "D": 0xC3D2F5},
             "sign2": {"U": 0x79D8FF, "D": 0x79D8FF}, "state": cards.COLOURS,
             "under": {"U": {"C": 0x223F86, "S": 0x142353, "V": 0x1E3B89}, "D": {"C": 0x223F86, "S": 0x253D82, "V": 0x101E46}}},
    "classic": {"front": 0x0A1433, "side": 0x0A1433, "lost": 0x263152, "fav": 0x4F2D00, "foot": 0x2C3E70, "sign": {"U": 0x0F1A3C, "D": 0x0A1433},
                "sign2": {"U": 0x15306F, "D": 0x0D235C},
                "state": {"live": 0x6E0018, "break": 0x4F2A00, "done": 0x16203F, "soon": 0x062A5E, "off": 0x5A2400, "goal": 0x4C2D00, "menu": 0x31126B},
                "under": {"U": {"C": 0xB4C6EE, "S": 0x828AA9, "V": 0x99A4C4}, "D": {"C": 0xB4C6EE, "S": 0x9BA5C6, "V": 0x8790AD}}},
}
PILL_UNDER = {"live": 0xED1A50, "break": 0xF2891C, "goal": 0xFAA822, "done": 0x495C96, "soon": 0x1470D1, "off": 0xD05A19, "menu": 0x683DE1}
# First guess of the frame time without a GPU: painting the ball takes about 6 x as long as decoding
# one film frame per million screen pixels (measured with enigma2's own software renderer: 0.9 ms to
# decode; 2.8 / 5.0 / 12 ms to paint at 720p / 1080p / 1440p). After every turn the real CPU load corrects it.
PAINT_PER_DECODE = 8.0
FASTEST, SLOWEST = 0.028, 0.120              # seconds per frame; slower receivers step instantly
RETRY = 180.0                                # a load peak may have been a one-off: look again after 3 minutes
_strain = [1.0, 0.0]                         # correction found so far and when; kept while enigma2 runs


def tr(text):
    return strings.tr(P, text)


def cpu_time():
    """CPU seconds used by enigma2 so far, all threads: its painting thread too."""
    t = os.times()
    return t[0] + t[1]


def mix(c1, c2, t):
    """Colour between c1 (t = 0) and c2 (t = 1)."""
    out = 0
    for sh in (16, 8, 0):
        a, b = (c1 >> sh) & 255, (c2 >> sh) & 255
        out |= int(round(a + (b - a) * t)) << sh
    return out


def readable(size):
    """Arabic letters look smaller than Latin ones at the same size: small texts get 1/6 more."""
    return int(round(size * 7 / 6.0)) if P.PLUGIN_LANGUAGE == "ar" and size <= 24 else size


def headlines(texts, lines=5, width=36):
    """As many texts as fit into a side panel, wrapped by the widget: at most two lines each."""
    out = []
    for t in texts:
        t = u"\u2022 " + P._wc_cut(t, 2 * width - 4)
        lines -= 1 + (len(t) - 1) // width
        if lines < 0:
            break
        out.append(t)
    return out


def load_skin():
    """(skin XML in the receiver's resolution, names of its widgets)"""
    with open(os.path.join(FOLDER, "skin.xml"), "rb") as f:
        xml = f.read().decode("utf-8")
    xml = re.sub(r"<!--.*?-->", "", xml, flags=re.S).strip()
    width = getDesktop(0).size().width()
    stage = "stage_%d.jpg" % next((px for px in STAGES if px >= width), STAGES[-1])
    xml = xml.replace("@ASSETS@", ASSETS).replace("@STAGE@", stage)
    xml = re.sub(r"(?<=SimplySportFont;)\d+", lambda m: str(readable(int(m.group()))), xml)
    root = fromstring(xml)                   # a damaged file (cut-off download) must not reach enigma2's skin parser
    return P.scale_skin_xml(str(xml)), set(w.get("name") for w in root.iter("widget"))


class GlobeMixin(object):
    _fx_on = False

    # ================================================================== setup
    def _fx_setup(self):
        """Called at the end of __init__: add the widgets, then swap the skin."""
        try:
            for n in PICTURES:
                self[n] = Pixmap()
            for n, (size, low) in FITTED.items():
                self[n] = P.SSFitLabel(u"", readable(size), low, FONT)
            for n in LABELS:
                self[n] = Label(u"")
            skin, used = load_skin()
            self._fx_cards, self._fx_rows, self._fx_focus = [], [], 0
            self._fx_faces = {}                       # card index -> cards.Face
            self._fx_motion = globe.Motion("U")
            self._fx_pool = [None, None, None]        # card index shown by each slot of the pool
            self._fx_segment = None
            self._fx_drawn = None
            self._fx_late = {}                        # widget -> (file, size) of crests still to be loaded
            self._fx_moving, self._fx_font = {}, {}   # card slot -> face / font size while the ball rolls
            self._fx_shown_logo = {}                  # (card slot, "h" / "a") -> has a picture while the ball rolls
            self._fx_step = None
            self._fx_texts = {}                       # widget -> what it shows, to skip repeated work
            self._fx_last_key = (None, 0.0)
            self._fx_dirty = False
            self._fx_was_shown = False
            self._fx_clock = 0.0
            self._fx_jobs = []
            self._fx_news_time = -1e9                 # last attempt to load headlines
            for name, call in (("_fx_timer", self._fx_tick), ("_fx_hud_timer", self._fx_hud), ("_fx_idle_timer", self._fx_idle)):
                t = eTimer()
                P.safe_connect(t, call)
                setattr(self, name, t)
            self["fx_badge"].setText(tr("FANTASY"))
            # from here on nothing can fail: switch
            unused = [n for n in self.keys() if n not in used]        # widgets this skin has no place for
            for n in unused + ["list"]:
                if isinstance(self[n], GUIComponent):
                    self[n].hide()
            self.ignoreWidgets = list(getattr(self, "ignoreWidgets", ())) + unused        # no log line for each of them
            # The parent's ActionMap gets LEFT / RIGHT twice per press: DirectionActions sends them when the
            # key goes down, InfobarSeekActions again when it comes up. The ball takes the first one only.
            for key in ("left", "right"):
                self["actions"].actions.pop(key, None)
            self["fx_keys"] = ActionMap(["DirectionActions"], {"left": self._nav_left, "right": self._nav_right}, -1)
            self.onShown.append(self._fx_shown)
            pictures.acquire()
            self.skin = skin
            self._fx_on = True
        except Exception as ex:
            P.log_dbg("[Fantasy] setup failed, using the default look: %s" % ex)

    def _load_vnext_pixmaps(self):
        """First onLayoutFinish step of the parent: the widgets exist now."""
        if not self._fx_on:
            return super(GlobeMixin, self)._load_vnext_pixmaps()
        try:
            self._fx_layout()
        except Exception as ex:
            P.log_dbg("[Fantasy] layout: %s" % ex)

    def _fx_layout(self):
        # OpenATV 8.1 can cross-fade every changed picture: that would smear the moving ball
        try:
            self.instance.setContentAnimationAllowed(False)
        except Exception:
            pass
        lst = self["list"]
        lst.hide()
        for off in ("allowNativeKeys", "enableAutoNavigation"):      # its keys belong to the ball
            try:
                getattr(lst.instance, off)(False)
                break
            except Exception:
                pass
        self["logo_mark"].instance.setPixmapFromFile(self.vnext_asset("header", "logo_mark.png"))
        pos, size = self["fx_ball"].instance.position(), self["fx_ball"].instance.size()
        self._fx_px = size.width() / BALL_BOX                        # real pixels per design pixel
        self._fx_eye = globe.Projector(BALL_RADIUS * self._fx_px, pos.x() + size.width() / 2.0, pos.y() + size.height() / 2.0)
        self._fx_home = {}
        for side in SIDES:
            for n in ("ttl", "txt"):
                at = self["fx_%s_%s" % (side, n)].instance.position()
                self._fx_home[(side, n)] = (at.x(), at.y())
        self._fx_box = {}
        for c in (0, 1, 2):
            for p in PARTS:
                s = self["fx_c%d_%s" % (c, p)].instance.size()
                self._fx_box[(c, p)] = (s.width(), s.height())
        self._fx_spots = {}
        arabic = P.PLUGIN_LANGUAGE == "ar"
        self._fx_room = ARABIC_ROOM if arabic else NAME_ROOM
        front, side = dict(SPOTS), dict(SIDE_SPOTS)
        if arabic:
            front.update(ARABIC_SPOTS[0])
            side.update(ARABIC_SPOTS[1])
        for kind in "UD":
            for slot in "CRL":
                frame = self._fx_eye.slot_frame(kind, slot)
                self._fx_spots[(kind, slot)] = self._fx_eye.spots(frame, front, side)
        self._fx_finish, self._fx_mode = option("ball"), option("motion")
        self._fx_ink = INK[self._fx_finish]
        self._fx_ball("u")
        for n in ("fx_plate", "fx_patch", "fx_pill", "fx_v_l", "fx_l_logo", "fx_r_logo", "fx_comp_logo") + FORMS:
            self[n].hide()
        self._fx_side_rows("l", [])
        self._fx_side_rows("r", [])
        self._fx_chance(None, None)
        self._fx_sync()                              # "Loading..." until the parent has its matches

    # the parent's own decorations are not part of this skin
    def _ss_nav_layout(self):
        if not self._fx_on:
            super(GlobeMixin, self)._ss_nav_layout()

    def _show_idle_hint(self):
        if not self._fx_on:
            super(GlobeMixin, self)._show_idle_hint()

    def _reset_idle_hint(self):
        if not self._fx_on:
            super(GlobeMixin, self)._reset_idle_hint()

    def _advance_refresh_spinner(self):
        if not self._fx_on:
            super(GlobeMixin, self)._advance_refresh_spinner()

    def _flash_nav(self, key):
        if not self._fx_on:
            super(GlobeMixin, self)._flash_nav(key)

    def _delay_after_flash(self, callback):
        if self._fx_on:
            callback()
        else:
            super(GlobeMixin, self)._delay_after_flash(callback)

    def _ss_hl_kick(self):
        if not self._fx_on:
            super(GlobeMixin, self)._ss_hl_kick()

    def _hdr_ink(self, role, default):
        if not self._fx_on:
            return super(GlobeMixin, self)._hdr_ink(role, default)
        return {"live": 0xFF5C7A, "sub": 0x9DB2E6, "muted": 0x8A97BD}.get(role, 0x79D8FF)

    def cleanup(self):
        if self._fx_on:
            for t in (self._fx_timer, self._fx_hud_timer, self._fx_idle_timer):
                t.stop()
            self._fx_on = False
            pictures.release()
        super(GlobeMixin, self).cleanup()

    # ================================================================== data from the parent
    def _render_row(self, entry_data):
        """The list is never seen, so its rows carry only their data."""
        return [entry_data] if self._fx_on else super(GlobeMixin, self)._render_row(entry_data)

    def refresh_ui(self, success, force_refresh=False):
        super(GlobeMixin, self).refresh_ui(success, force_refresh)
        if self._fx_on:
            self._fx_changed()

    def refresh_logos_only(self):
        """New logos have arrived."""
        if self._fx_on:
            self._fx_texts.clear()
            self._fx_changed()
        else:
            super(GlobeMixin, self).refresh_logos_only()

    def _fx_changed(self):
        # behind another screen, or in the middle of a turn: wait
        if (self._fx_was_shown and not self.execing) or self._fx_motion.moving:
            self._fx_dirty = True
            return
        self._fx_sync()

    def _fx_shown(self):
        self._fx_was_shown = True
        if self._fx_dirty and self._fx_on:
            self._fx_sync()
        self._fx_idle_timer.start(600, True)

    def _fx_sync(self):
        """Read the parent's list again; the card in front stays the same match."""
        self._fx_dirty = False
        try:
            old = self._fx_cards[self._fx_focus] if self._fx_cards else None
            self._fx_faces = {}
            self._fx_cards, self._fx_rows = cards.build(P, self["list"].list or [], self.current_match_ids or [],
                                                        self.NAV_IDS, self.monitor.match_snapshots)
            if not self._fx_cards:
                self._fx_cards, self._fx_rows = [cards.message(P._t(self.monitor.status_message or "LOADING..."))], [0]
            row = self["list"].getSelectedIndex()
            keep = None
            for i, c in enumerate(self._fx_cards):
                if c.same(old) and c.row == row:
                    keep = i
                    break
                if keep is None and c.row == row:
                    keep = i
            self._fx_focus = keep if keep is not None else 0
            self._fx_pool = [None, None, None]
            if self._fx_cards:
                self._fx_select(self._fx_focus)
                self._fx_draw_rest()
                self._fx_hud()
        except Exception as ex:
            P.log_dbg("[Fantasy] sync: %s" % ex)

    def _fx_select(self, i):
        """The hidden list follows at once: OK and the colour keys always mean the card that
        was chosen last, even while the ball is still turning."""
        card = self._fx_cards[i]
        self._fans_half = "fans" if card.kind == "fans" else "nav"
        if self.current_match_ids and self["list"].getSelectedIndex() != card.row:
            self["list"].moveToIndex(card.row)

    def on_selection_changed(self):
        if not self._fx_on:
            super(GlobeMixin, self).on_selection_changed()

    # ================================================================== keys
    def _nav_left(self):
        self._fx_turn("left") if self._fx_on else super(GlobeMixin, self)._nav_left()

    def _nav_right(self):
        self._fx_turn("right") if self._fx_on else super(GlobeMixin, self)._nav_right()

    def _nav_up(self):
        self._fx_turn("up") if self._fx_on else super(GlobeMixin, self)._nav_up()

    def _nav_down(self):
        self._fx_turn("down") if self._fx_on else super(GlobeMixin, self)._nav_down()

    def _fx_turn(self, move):
        t = now()
        if move == self._fx_last_key[0] and t - self._fx_last_key[1] < 0.07:
            return                                   # some receivers send one press twice
        self._fx_last_key = (move, t)
        count = len(self._fx_cards)
        if count < 2:
            return
        old = self._fx_focus
        new = globe.step_card(count, self._fx_rows, old, move)
        if new == old:
            return
        self._fx_focus = new
        self._fx_select(new)
        self._fx_hud_timer.stop()
        self._fx_idle_timer.stop()
        started = self._fx_motion.moving
        self._fx_motion.push(move, old, new)
        self._fx_place_text()
        pace = self._fx_pace()
        if pace is None:
            self._fx_timer.stop()
            self._fx_motion.jump()
            self._fx_landed()
        elif not started:
            self._fx_clock, self._fx_load = t - 0.016, (t, cpu_time())
            self._fx_timer.start(0, True)

    def _fx_pace(self):
        """Seconds per frame this receiver can keep up with, or None for instant steps.
        enigma2 paints in a thread of its own and doesn't tell when it is done, so a slow
        receiver would fall behind and the ball would roll on long after the key press."""
        if self._fx_mode == "instant":
            return None
        need = FASTEST
        if pictures.load_times and not P.ss_gles_active():
            times = sorted(pictures.load_times)
            need = times[len(times) // 2] * PAINT_PER_DECODE * (self._fx_px * BALL_BOX) ** 2 / 1e6
        need = max(FASTEST, need)
        if need * _strain[0] > SLOWEST and self._fx_mode == "auto":
            if need <= SLOWEST and now() - _strain[1] > RETRY:
                _strain[:] = [max(1.0, _strain[0] / 1.5), now()]
            return None
        return min(SLOWEST, need * _strain[0])

    def _fx_judge(self):
        """After a turn: was the processor busy all the time? Then fewer pictures next time."""
        t, cpu = self._fx_load
        wall = now() - t
        if wall > 0.25:
            load = (cpu_time() - cpu) / wall
            if load > 0.9:
                _strain[:] = [min(8.0, _strain[0] * 1.5), now()]
            elif load < 0.5:
                _strain[:] = [max(1.0, _strain[0] * 0.85), now()]

    # ================================================================== motion
    def _fx_tick(self):
        if not self._fx_on:
            return
        try:
            t = now()
            dt, self._fx_clock = min(0.4, max(0.001, t - self._fx_clock)), t
            if self._fx_motion.advance(dt):
                self._fx_judge()
                self._fx_landed()
                return
            self._fx_draw_motion()
            self._fx_load_moving()
            self._fx_timer.start(int(1000 * (self._fx_pace() or FASTEST)), True)
        except Exception as ex:
            P.log_dbg("[Fantasy] motion: %s" % ex)
            self._fx_motion.jump()
            self._fx_landed()

    def _fx_landed(self):
        self._fx_segment = None
        if self._fx_dirty:
            self._fx_sync()                          # new data came in during the turn
            return
        self._fx_draw_rest()
        self._fx_hud_timer.start(20, True)           # the ball is painted first, then the panels, then late crests

    def _fx_ball(self, name):
        """Show a ball picture: 'u' / 'd' at rest or a film frame such as 'r3'."""
        if name == self._fx_drawn:
            return
        folder = os.path.join(ASSETS, "ball", self._fx_finish)
        film = name not in ("u", "d")
        if not film:
            width = self["fx_ball"].instance.size().width()
            name_px = next((px for px in BALLS if px >= width), BALLS[-1])
            pix = pictures.picture(os.path.join(folder, "%s_%d.png" % (name, name_px))) or \
                pictures.picture(os.path.join(folder, name + "_876.png"))
        else:
            pix = pictures.picture(os.path.join(folder, name + ".png"), film=True)
        if pix:
            self["fx_ball"].instance.setPixmap(pix)
            self._fx_drawn = name

    def _fx_draw_motion(self):
        m = self._fx_motion
        segment = (m.kind, m.move, m.src, m.dst)
        if segment != self._fx_segment:
            self._fx_begin(segment)
        i = m.index()
        name = globe.film_frame(m.kind, m.move, i)
        if (segment, i) == self._fx_step and name == self._fx_drawn:
            return
        self._fx_step = (segment, i)
        self._fx_ball(name)
        p = m.progress()
        self._fx_pose(self._fx_out, globe.Projector.moving_frame(m.kind, m.move, p))
        self._fx_pose(self._fx_in, globe.Projector.arriving_frame(m.kind, m.move, p))

    def _fx_load_moving(self):
        """Crests of the arriving card that were not loaded ahead: one per picture of the film."""
        c = self._fx_in
        for part in ("h", "a"):
            name = "fx_c%d_%s" % (c, part)
            if name in self._fx_late and not self._fx_shown_logo.get((c, part)):
                pix = pictures.crest(*self._fx_late.pop(name))
                if pix:
                    self[name].instance.setPixmap(pix)
                    self._fx_shown_logo[(c, part)] = True           # the next film step shows it
                return

    def _fx_begin(self, segment):
        """A new roll starts: only the leaving and the arriving card stay on the ball."""
        self._fx_segment = segment
        src, dst = segment[2], segment[3]
        pool = self._fx_pool
        out = pool.index(src) if src in pool else 2
        into = pool.index(dst) if dst in pool and pool.index(dst) != out else (1 if out != 1 else 0)
        for n in ("fx_plate", "fx_patch", "fx_pill", "fx_v_l"):
            self[n].hide()
        for n in ("fx_foot", "fx_v_t", "fx_v_s"):
            self._fx_text(n, u"")
        for c in (0, 1, 2):
            if c not in (out, into):
                self._fx_clear(c)
        for c, i in ((out, src), (into, dst)):
            pool[c] = i
            self._fx_fill_moving(c, i)
        self._fx_out, self._fx_in = out, into

    def _fx_pose(self, c, frame):
        """Put a moving card on its panel."""
        depth = frame[2][2]
        face = self._fx_moving.get(c)
        if face is None:
            return
        seen = depth >= globe.CARD_MIN_DEPTH
        size = globe.card_size(depth)
        w = max(2, int(round(CREST * self._fx_px * size)))
        spots = self._fx_eye.spots(frame, SPOTS, SIDE_SPOTS) if seen else None
        for part in ("h", "a"):
            pic = self["fx_c%d_%s" % (c, part)]
            if not (seen and self._fx_shown_logo.get((c, part))):
                pic.hide()
                continue
            x, y = spots[part]
            pic.instance.resize(eSize(w, w))
            pic.instance.move(ePoint(int(x - w / 2.0), int(y - w / 2.0)))
            pic.show()
        name = "fx_c%d_s" % c
        if not seen:
            self._fx_text(name, u"")
            return
        px = max(8, int(round(face.fit * size / 3.0)) * 3)
        inst = self[name].instance
        if px != self._fx_font.get(c):
            inst.setFont(gFont(FONT, px))
            self._fx_font[c] = px
        self._fx_text(name, face.score)
        light = max(0.0, min(1.0, (size - SIDE) / (1.0 - SIDE)))
        inst.setForegroundColor(gRGB(mix(self._fx_ink["side"], self._fx_ink["front"], light)))
        x, y = spots["s"]
        inst.move(ePoint(int(x - face.width / 2.0), int(y - self._fx_box[(c, "s")][1] / 2.0)))

    # ================================================================== cards
    def _fx_face(self, i):
        """Texts and pictures of card i, worked out once per refresh."""
        face = self._fx_faces.get(i)
        if face is None:
            face = self._fx_faces[i] = cards.face(P, self, self._fx_cards[i])
        return face

    def _fx_text(self, name, text, size=None, low=12, width=None, colour=None):
        """Set a label once; with `size` (design px) the font shrinks until the text fits.
        Returns the font size in real pixels."""
        state = (text, size, width, colour)
        old = self._fx_texts.get(name)
        if old is not None and old[0] == state:
            return old[1]
        lbl = self[name]
        inst = lbl.instance
        px = None
        if size is not None and inst is not None:
            px, floor = P.sf(readable(size)), P.sf(low)
            width = width or inst.size().width()
            inst.setFont(gFont(FONT, px))
            lbl.setText(text)
            have = inst.calculateSize().width()
            if have > width:
                px = max(floor, int(px * width / float(have)))
                inst.setFont(gFont(FONT, px))
                while px > floor and inst.calculateSize().width() > width:
                    px -= 1
                    inst.setFont(gFont(FONT, px))
                cut = text
                while len(cut) > 2 and inst.calculateSize().width() > width:
                    cut = cut[:-2].rstrip()
                    lbl.setText(cut + u"\u2026")
        else:
            lbl.setText(text)
        if colour is not None and inst is not None:
            inst.setForegroundColor(gRGB(colour))
        self._fx_texts[name] = (state, px)
        return px

    def _fx_under(self, name, colour):
        """Shade behind a text (see INK), for clean letter edges."""
        if self._fx_texts.get(("under", name)) != colour:
            self._fx_texts[("under", name)] = colour
            self[name].instance.setBackgroundColor(gRGB(colour))

    def _fx_shape(self, name, shape):
        """Show the light or the pill of a state ('plate_live'), or hide the widget."""
        pix = None
        if shape:
            sizes = SHAPES[shape.split("_")[0]]
            width = self[name].instance.size().width()
            px = next((p for p in sizes if p >= width), sizes[-1])
            pix = pictures.picture(os.path.join(ASSETS, "%s_%d.png" % (shape, px)))
        if pix:
            self[name].instance.setPixmap(pix)
            self[name].show()
        else:
            self[name].hide()

    def _fx_logo(self, name, path, size=None):
        """Show a crest at `size` px. One that isn't loaded yet appears a moment later (or, until
        then, in another size), so that a key press is answered at once. True when it is shown now."""
        pic = self[name]
        size = size or pic.instance.size().width()
        self._fx_late.pop(name, None)
        pix = pictures.ready(path, size) if path else None
        if path and not pix:
            self._fx_late[name] = (path, size)
            pix = pictures.nearest(path, size)
        if pix:
            pic.instance.setPixmap(pix)
            pic.show()
        else:
            pic.hide()
        return bool(pix)

    def _fx_clear(self, c):
        self._fx_pool[c] = None
        for p in ("h", "a"):
            self._fx_late.pop("fx_c%d_%s" % (c, p), None)
            self["fx_c%d_%s" % (c, p)].hide()
        for p in ("s", "t", "hn", "an"):
            self._fx_text("fx_c%d_%s" % (c, p), u"")

    def _fx_fill_moving(self, c, i):
        face = self._fx_face(i)
        big = int(round(CREST * self._fx_px))
        self._fx_under("fx_c%d_s" % c, self._fx_ink["under"]["U"]["C"])
        for part, logo in (("h", face.home_logo), ("a", face.away_logo)):
            self._fx_shown_logo[(c, part)] = self._fx_logo("fx_c%d_%s" % (c, part), logo, big)
        for p in ("t", "hn", "an"):
            self._fx_text("fx_c%d_%s" % (c, p), u"")
        plain = not (face.home or face.away)
        bw, bh = self._fx_box[(c, "s")]
        face.width = int(340 * self._fx_px) if plain else bw
        self["fx_c%d_s" % c].instance.resize(eSize(face.width, bh))
        self._fx_texts.pop("fx_c%d_s" % c, None)
        face.fit = self._fx_text("fx_c%d_s" % c, face.score, face.score_size, 14, int((330 if plain else 160) * self._fx_px)) or P.sf(face.score_size)
        self._fx_moving[c] = face
        self._fx_font[c] = None
        self._fx_texts.pop("fx_c%d_s" % c, None)

    def _fx_fill_rest(self, c, slot, i):
        """Card i, complete and readable, on a slot of the still view."""
        if i is None:
            self._fx_clear(c)
            return
        self._fx_pool[c] = i
        face, front, ink = self._fx_face(i), slot == "C", self._fx_ink
        scale = 1.0 if front else SIDE
        spots = self._fx_spots[(self._fx_motion.kind, slot)]
        w = int(round(CREST * self._fx_px * scale))
        plain = not (face.home or face.away)          # doors, races, info: one text across the card
        for part, logo in (("h", face.home_logo), ("a", face.away_logo)):
            n = "fx_c%d_%s" % (c, part)
            self._fx_logo(n, logo, w)
            if logo:
                x, y = spots[part]
                self[n].instance.resize(eSize(w, w))
                self[n].instance.move(ePoint(int(x - w / 2.0), int(y - w / 2.0)))
        main = ink["front"] if front else ink["side"]
        state = ink["state"][face.state]
        room = int((330 if plain else 164) * self._fx_px * (1.0 if front else (0.60 if plain else 0.585)))
        names = int(self._fx_room[0 if front else 1] * self._fx_px)
        under = ink["under"][self._fx_motion.kind]["C" if front else "S"]
        texts = (("s", face.score, face.score_size * scale, 13, room, main),
                 ("t", face.pill, 21 if front else 18, 11, int((164 if front else 176) * self._fx_px), 0xFFFFFF if front else state),
                 ("hn", face.home, 32 if front else 21, 12, names, ink["fav"] if face.fav & 1 else (ink["lost"] if face.lead == 2 and face.state == "done" else main)),
                 ("an", face.away, 32 if front else 21, 12, names, ink["fav"] if face.fav & 2 else (ink["lost"] if face.lead == 1 and face.state == "done" else main)))
        for part, text, size, low, width, colour in texts:
            n = "fx_c%d_%s" % (c, part)
            bw, bh = self._fx_box[(c, part)]
            if part == "s" and plain:
                bw = int(340 * self._fx_px)
            elif part in ("hn", "an"):
                bw = max(bw, names)
            self[n].instance.resize(eSize(bw, bh))
            self._fx_under(n, PILL_UNDER[face.state] if front and part == "t" else under)
            self._fx_texts.pop(n, None) if part == "s" else None
            self._fx_text(n, text, size, low, width or bw, colour)
            x, y = spots[part]
            self[n].instance.move(ePoint(int(x - bw / 2.0), int(y - bh / 2.0)))

    def _fx_draw_rest(self):
        """The still view: front card with its light, the cards left and right, the signpost."""
        m, i = self._fx_motion, self._fx_focus
        self._fx_step = None
        self._fx_ball(m.kind.lower())
        left, right = globe.ring(len(self._fx_cards), i)
        self._fx_fill_rest(0, "L", left)
        self._fx_fill_rest(1, "R", right)
        self._fx_fill_rest(2, "C", i)
        face, card = self._fx_face(i), self._fx_cards[i]
        light = {"live": "live", "break": "live", "goal": "goal", "done": "done", "menu": "menu"}.get(face.state, "soon")
        self._fx_shape("fx_plate", "plate_" + light)
        self._fx_shape("fx_pill", "pill_" + face.state if face.pill else None)
        self._fx_under("fx_foot", self._fx_ink["under"][m.kind]["C"])
        self._fx_text("fx_foot", face.foot, 19, 12, None, self._fx_ink["foot"])
        # competition badge on the black pentagon under / over the front card
        logo = card.entry[14] if card.kind in ("match", "race") and len(card.entry) > 14 else None
        self._fx_logo("fx_patch", logo)
        if logo:
            frame = globe.roll(globe.PENTAGON[m.kind], -globe.PENTAGON_ANGLE)
            x, y = self._fx_eye.point(frame)[:2]
            s = self["fx_patch"].instance.size()
            self["fx_patch"].instance.move(ePoint(int(x - s.width() / 2.0), int(y - s.height() / 2.0)))
        self._fx_signpost()
        self._fx_place_text()

    def _fx_signpost(self):
        """Panel above (U) or below (D): what UP / DOWN leads to."""
        up = self._fx_motion.kind == "U"
        rows, target = self._fx_rows, None
        if len(rows) > 1:
            r = globe.row_of(rows, self._fx_focus) + (-1 if up else 1)
            target = r % len(rows)
        if target is None:
            for n in ("fx_v_t", "fx_v_s"):
                self._fx_text(n, u"")
            self._fx_logo("fx_v_l", None)
            return
        start = rows[target]
        card = self._fx_cards[start]
        same = [i for i, c in enumerate(self._fx_cards) if c.group == card.group]
        count = len(same)
        doors = card.kind in ("global", "fans")
        x, y = self._fx_eye.spots(globe.Projector.slot_frame(self._fx_motion.kind, "V"), {"mid": (0.0, 0.0)})["mid"]
        self._fx_logo("fx_v_l", card.logo)
        for n in ("fx_v_t", "fx_v_s"):
            self._fx_under(n, self._fx_ink["under"][self._fx_motion.kind]["V"])
        title = card.title if not doors else tr("MORE")
        if card.kind == "info":
            title = self._fx_face(start).score
        arrow = u"\u25b2  " if up else u"\u25bc  "
        self._fx_text("fx_v_t", arrow + title, 22, 13, int(300 * self._fx_px), self._fx_ink["sign"][self._fx_motion.kind])
        if doors:
            sub = u"%s  \u2022  %s" % (tr("Global Soccer") if card.mid != "__nav_return_main__" else tr("My Leagues"), tr("Fans Zone"))
        elif card.kind == "info":
            sub = u""
        elif card.kind in ("race", "session", "driver"):
            sub = self._fx_face(start).pill
        elif card.group == self._fx_cards[self._fx_focus].group:         # the same league goes on
            last = rows[target + 1] if target + 1 < len(rows) else len(self._fx_cards)
            sub = u"%d - %d / %d" % (start - same[0] + 1, min(last - 1, same[-1]) - same[0] + 1, count)
        else:
            sub = u"%d %s" % (count, tr("MATCH" if count == 1 else "MATCHES"))
        self._fx_text("fx_v_s", sub, 17, 11, int(280 * self._fx_px), self._fx_ink["sign2"][self._fx_motion.kind])
        for n, dy in (("fx_v_l", -52), ("fx_v_t", 4 if card.logo else -14), ("fx_v_s", 34 if card.logo else 18)):
            s = self[n].instance.size()
            self[n].instance.move(ePoint(int(x - s.width() / 2.0), int(y + dy * self._fx_px - s.height() / 2.0)))

    def _fx_place_text(self):
        """'4 / 18' and the name of the row, updated with every key press."""
        i, all_cards = self._fx_focus, self._fx_cards
        card = all_cards[i]
        matches = sum(1 for c in all_cards if c.kind == "match")
        self._fx_text("fx_count", u"%d / %d" % (i + 1, matches) if card.kind == "match" else u"")
        title = {"global": tr("MORE"), "fans": tr("MORE"), "info": u""}.get(card.kind, card.title)
        self["fx_row"].setText(u"\u25b2\u25bc  " + title if len(self._fx_rows) > 1 else title)

    # ================================================================== side panels
    def fx_day_label(self):
        off = getattr(self.monitor, "ch_day_offset", 0)
        if off == 0:
            return tr("TODAY")
        d = datetime.date.today() + datetime.timedelta(days=off)
        day, month = tr(date_name(d, "%A")), tr(date_name(d, "%B"))
        if P.PLUGIN_LANGUAGE == "ar":
            return u"%s %s %s" % (day, d.strftime("%d"), month)
        return (u"%s %s %s" % (day[:3], d.strftime("%d"), month[:3])).upper()

    def _fx_hud(self):
        """Fill both side panels for the card in front."""
        if not self._fx_on or not self._fx_cards:
            return
        card = self._fx_cards[self._fx_focus]
        try:
            self.update_blue_button()
            self.update_screen_info()
            {"match": self._fx_hud_match, "global": self._fx_hud_today, "fans": self._fx_hud_fans}.get(card.kind, self._fx_hud_text)(card)
        except Exception as ex:
            P.log_dbg("[Fantasy] panels: %s" % ex)
        self._fx_plan_jobs()
        self._fx_idle_timer.start(4 if self._fx_late else 120, True)

    def _fx_side_rows(self, side, rows):
        """Up to four lines: caption, value and a bar (0..1) that grows away from the ball."""
        for i in range(4):
            k, v, frac = rows[i] if i < len(rows) else (u"", u"", None)
            self._fx_text("fx_%s_k%d" % (side, i), k, 18, 12)
            self._fx_text("fx_%s_v%d" % (side, i), v, 26, 15)
            self._fx_bar("fx_%s_t%d" % (side, i), "fx_%s_b%d" % (side, i), side, frac)

    def _fx_bar(self, track, bar, side, frac):
        t, b = self[track], self[bar]
        if frac is None or t.instance is None:
            t.hide()
            b.hide()
            return
        full, pos, h = t.instance.size().width(), t.instance.position(), t.instance.size().height()
        w = int(full * max(0.0, min(1.0, frac)))
        t.show()
        if w < 1:
            b.hide()
            return
        b.instance.resize(eSize(w, h))
        b.instance.move(ePoint(pos.x() + (full - w if side == "l" else 0), pos.y()))
        b.show()

    def _fx_chance(self, home, away):
        for side, v in (("l", home), ("r", away)):
            on = v is not None
            self._fx_text("fx_%s_big" % side, u"%d%%" % round(v) if on else u"")
            self._fx_text("fx_%s_bcap" % side, tr("WIN CHANCE") if on else u"")
            self._fx_bar("fx_%s_btr" % side, "fx_%s_bar" % side, side, v / 100.0 if on else None)

    def _fx_form(self, side, form):
        form = re.sub(r"[^WDL]", "", (u"%s" % (form or u"")).upper())[:5]
        for i in range(5):
            path = P._ss_card_icon_path("form_%s.png" % form[i].lower()) if i < len(form) else None
            self._fx_logo("fx_%s_f%d" % (side, i), path)

    def _fx_text_block(self, side):
        """Scorers / news move up into the place of the stat lines when there are none."""
        up = not (self["fx_%s_k0" % side].getText() or self["fx_%s_bcap" % side].getText())
        if self._fx_texts.get(("up", side)) != up:
            self._fx_texts[("up", side)] = up
            for n in ("ttl", "txt"):
                x, y = self._fx_home[(side, n)]
                self["fx_%s_%s" % (side, n)].instance.move(ePoint(x, y - (int(240 * self._fx_px) if up else 0)))

    def _fx_side(self, side, cap, name, logo, form=u"", title=u"", lines=(), gold=False):
        self._fx_text_block(side)
        if self._fx_texts.get(("gold", side)) != gold:
            self._fx_texts[("gold", side)] = gold
            self["fx_%s_name" % side].instance.setForegroundColor(gRGB(0xFFD75A if gold else 0xFFFFFF))
        self["fx_%s_cap" % side].setText(cap)
        self["fx_%s_name" % side].setText(name)
        self._fx_logo("fx_%s_logo" % side, logo)
        self._fx_form(side, form)
        self._fx_text("fx_%s_ttl" % side, title)
        self._fx_text("fx_%s_txt" % side, u"\n".join(lines))

    def _fx_facts(self, comp=u"", sub=u"", logo=None, venue=u"", tv=u"", when=u"", when_cap="KICK-OFF"):
        self._fx_text("fx_comp_cap", tr("COMPETITION") if comp else u"")
        self["fx_comp"].setText(comp)
        self["fx_comp_sub"].setText(sub)
        self._fx_logo("fx_comp_logo", logo)
        rows = [x for x in (("VENUE", venue), ("ON TV", tv), (when_cap, when)) if x[1]]
        for i, n in enumerate(("fx_ven", "fx_tv", "fx_when")):
            cap, v = rows[i] if i < len(rows) else (u"", u"")
            self[n].setText(v)
            self._fx_text(n + "_cap", tr(cap) if cap else u"")

    def _fx_hud_match(self, card):
        e, mon = card.entry, self.monitor
        face = self._fx_face(self._fx_focus)
        snap = mon.match_snapshots.get(str(card.mid)) or {}
        event = cards.event_of(P, mon, card.mid) or {}
        km = e[32] if len(e) > 32 and e[32] else (P.extract_key_moments_summary(event) if event else [])
        facts = P.wc_entry_facts(km)
        names = []
        for side, text in (("h", e[2]), ("a", e[4])):
            full = snap.get(side + "_name_disp") or snap.get(side + "_name") or (u"%s" % text)
            names.append(full)
        team = snap.get("sport_type") not in (P.SPORT_TYPE_TENNIS, P.SPORT_TYPE_COMBAT)
        played = face.state in ("live", "break", "goal", "done")
        # scorers and red cards under their own side
        title, lines, stats, chance = [u"", u""], [[], []], [], (None, None)
        if played:
            lines = [list(x) for x in P.wc_goals_by_side(km, 5)]
            reds = [[], []]
            for it in km if isinstance(km, (list, tuple)) else []:
                if isinstance(it, (list, tuple)) and len(it) > 3 and it[0] == "red":
                    reds[1 if it[3] == "away" else 0].append(u"%s  %s" % (it[2], (u"%s'" % it[1]) if it[1] else u""))
            title = [tr("GOALS" if goals else "RED CARD") if goals or red else u"" for goals, red in zip(lines, reds)]
            lines = [goals + ([tr("RED CARD") + u": " + r for r in red] if goals else red) for goals, red in zip(lines, reds)]
            stats = P.wc_match_stats(e) or cards.periods(P, event)
            if not any(lines):
                lines = [cards.leaders(event, "home"), cards.leaders(event, "away")]
                title = [tr("TOP PLAYERS") if x else u"" for x in lines]
        else:
            hp, ap = float(e[27] or 0), float(e[28] or 0)
            if hp <= 0 and ap <= 0 and event and face.state == "soon":
                hp, ap = P.extract_win_prediction_from_event(event)
            if hp > 0 or ap > 0:
                chance = (hp, ap)
            news = self._fx_news(km)
            if news:
                title, lines = [tr("NEWS"), u""], [news, []]
        self._fx_chance(*chance)
        self._fx_side_rows("l", [(k, hv, hf) for k, hv, _av, hf, _af in stats])
        self._fx_side_rows("r", [(k, av, af) for k, _hv, av, _hf, af in stats])
        for s, cap, name, logo, form, ttl, txt, bit in (("l", "HOME", names[0], face.home_logo, e[25], title[0], lines[0], 1),
                                                        ("r", "AWAY", names[1], face.away_logo, e[26], title[1], lines[1], 2)):
            self._fx_side(s, tr(cap) if team else u"", name, logo, form, ttl, txt[:5], bool(face.fav & bit))
        league = P._league_name(snap.get("league_name") or event.get("league_name") or u"")
        stage = snap.get("stage_label") or u""
        if played:
            when = {"done": tr("FULL TIME"), "break": tr("HT")}.get(face.state) or u"%s  %s" % (tr("LIVE"), e[5] or u"")
        else:
            when = u"%s  %s" % (self.fx_day_label(), face.score) if face.state == "soon" else face.pill
        venue = facts["venue"]
        if not venue and event:
            v = ((event.get("competitions") or [{}])[0].get("venue") or {})
            city = (v.get("address") or {}).get("city") or u""
            venue = u"%s%s" % (v.get("fullName") or u"", u" (%s)" % city if city and v.get("fullName") else u"")
        self._fx_facts(league, P._t(stage) if stage and stage != league else self.fx_day_label(), e[14], venue, facts["tv"] or cards.tv_of(event), when,
                       "KICK-OFF" if face.state == "soon" else "STATUS")

    @staticmethod
    def _fx_news(km):
        """Headlines of an upcoming match."""
        out, on = [], False
        for it in km if isinstance(km, (list, tuple)) else []:
            if not isinstance(it, (list, tuple)) or len(it) < 3:
                continue
            if it[0] == "news":
                on = True
                out.append(u"%s" % it[2])
            elif it[0] == "cont" and on:
                out[-1] += u" %s" % it[2]
            else:
                on = False
        return headlines(out)

    def _fx_hud_today(self, card):
        """Global Soccer / My Leagues door: the day at a glance (same data as Stadium's dashboard)."""
        tot, comps, alerts = P.wc_today_summary(self.monitor, getattr(self.monitor, "ch_day_offset", 0))
        every = max(1, tot["live"] + tot["fin"] + tot["next"])
        self._fx_chance(None, None)
        self._fx_side_rows("l", [(tr(cap), str(tot[k]), tot[k] / float(every)) for k, cap in (("live", "LIVE"), ("fin", "FINISHED"), ("next", "UPCOMING"))])
        top = [(P._wc_cut(P._league_name(name) if name else u"-", 22), c["live"] + c["fin"] + c["next"]) for name, c in comps[:4]]
        most = float(max([n for _t, n in top] or [1]))
        self._fx_side_rows("r", [(name, str(n), n / most) for name, n in top])
        busy = P.WC_NEWS["busy"]
        if not busy and (P.WC_NEWS["items"] or now() - self._fx_news_time > 60):      # no headlines: try once a minute
            self._fx_news_time = now()
            busy = P.wc_news_kick()
        news = headlines(P.WC_NEWS["items"]) or [tr("Loading news...") if busy else tr("No news right now")]
        self._fx_side("l", self.fx_day_label(), card.title, os.path.join(ASSETS, "icon_globe.png"), u"", tr("HEADS-UP"),
                      headlines(alerts) or [tr("No postponed or cancelled matches")])
        self._fx_side("r", tr("TODAY BY COMPETITION"), u"%d %s" % (every if comps else 0, tr("MATCHES")), os.path.join(ASSETS, "icon_ball.png"),
                      u"", tr("SPORTS NEWS"), news)
        self._fx_facts()
        if busy:
            self._fx_hud_timer.start(1500, True)         # the headlines arrive in the background

    def _fx_hud_fans(self, card):
        """Fans Zone door: the fan's own record and latest picks, from the plugin's prediction ledger."""
        ledger = getattr(self.monitor, "ledger", None) or {}
        rec = (ledger.get("sport_stats") or {}).get(P.FANTASY_CATEGORY) or {}
        total, right, points = [int(rec.get(k, 0) or 0) for k in ("total", "correct", "score")]
        share = right / float(total) if total else 0.0
        self._fx_chance(None, None)
        self._fx_side_rows("l", [(tr("PREDICTIONS"), str(total), None), (tr("CORRECT"), u"%d  (%d%%)" % (right, round(share * 100)), share),
                                 (tr("POINTS"), str(points), None)])
        self._fx_side_rows("r", [])
        picks = [v for v in P.fantasy_ledger(self.monitor).values() if isinstance(v, dict) and v.get("vote") and v.get("h_name")]
        picks.sort(key=lambda v: -float(v.get("ko") or 0))
        lines = [u"%s  %d - %d  %s" % (P._wc_cut(v["h_name"], 15), v["vote"][0], v["vote"][1], P._wc_cut(v.get("a_name") or u"", 15)) for v in picks[:5]]
        self._fx_side("l", tr("FANS"), tr("Fans Zone"), os.path.join(ASSETS, "icon_fans.png"), u"", u"",
                      [tr("Predict today's scores and cheer your team")])
        self._fx_side("r", u"", u"%s" % (self.monitor.voter_name or u""), os.path.join(ASSETS, "icon_ball.png"), u"",
                      tr("YOUR PICKS") if lines else u"", lines or [tr("OK: Open")])
        self._fx_facts()

    def _fx_hud_text(self, card):
        """Races and messages."""
        face = self._fx_face(self._fx_focus)
        self._fx_chance(None, None)
        self._fx_side_rows("l", [])
        self._fx_side_rows("r", [])
        if card.kind == "info":
            self._fx_side("l", u"", face.score, os.path.join(ASSETS, "icon_ball.png"))
            self._fx_side("r", u"", u"", None)
            self._fx_facts()
        else:
            # races: this event / session / driver on the left, the classification (or the sessions) on the right
            e = card.entry
            ball = os.path.join(ASSETS, "icon_ball.png")
            others = [c for c in self._fx_cards if c.kind == "session"] if card.kind == "race" else \
                [c for c in self._fx_cards if c.kind == "driver" and c.group == card.group]
            lines = []
            for c in others[:5]:
                f = cards.face(P, self, c)
                lines.append(u"%s   %s" % (f.score, f.pill))
            self._fx_side("l", card.title if card.kind != "race" else u"", u"%s" % e[2], card.race_logo or ball, u"", u"", [face.foot])
            self._fx_side("r", tr("STATUS") if card.kind != "driver" else tr("POSITION"), face.pill, ball, u"", card.title if lines else u"", lines)
            self._fx_facts(self["league_title"].getText(), self.fx_day_label(), card.race_logo)

    # ================================================================== idle work, one small job at a time
    def _fx_plan_jobs(self):
        """Next: the crests of the cards one or two steps away, then the ball's film frames."""
        jobs = []
        n, i = len(self._fx_cards), self._fx_focus
        near = [(i + d) % n for d in (1, -1, 2, -2) if n > 2]
        near += [globe.step_card(n, self._fx_rows, i, mv) for mv in ("down", "up")] if n > 1 else []
        big, small = int(round(CREST * self._fx_px)), int(round(CREST * self._fx_px * SIDE))
        panel = self["fx_l_logo"].instance.size().width()
        for c in near:
            jobs.append(("card", c, (big, small, panel)))
        folder = os.path.join(ASSETS, "ball", self._fx_finish)
        if self._fx_pace() is not None or not pictures.load_times:
            for film, steps in (("r", globe.ROLL_STEPS), ("l", globe.ROLL_STEPS), ("v", globe.ROLL_STEPS), ("s", globe.SPIN_STEPS)):
                jobs += [("film", os.path.join(folder, "%s%d.png" % (film, k)), None) for k in range(1, steps)]
        self._fx_jobs = jobs

    def _fx_idle(self):
        """Work for quiet moments, at most one picture at a time so that keys are answered."""
        if not self._fx_on or self._fx_motion.moving or not self.execing:
            return
        try:
            if self._fx_late:                        # crests that are missing on the screen come first
                name = next((n for n in self._fx_late if n.startswith("fx_c2")), None) or next(iter(self._fx_late))
                path, size = self._fx_late.pop(name)
                pix = pictures.crest(path, size)
                if pix:
                    self[name].instance.setPixmap(pix)
                    self[name].show()
                self._fx_idle_timer.start(4, True)
                return
            while self._fx_jobs:
                kind, what, sizes = self._fx_jobs.pop(0)
                if kind == "film":
                    if pictures.loaded(what):
                        continue
                    pictures.picture(what, film=True)
                else:
                    face = self._fx_face(what)
                    need = [(p, z) for p in (face.home_logo, face.away_logo) if p for z in sizes if not pictures.ready(p, z)]
                    if not need:
                        continue
                    pictures.crest(*need[0])
                    if len(need) > 1:
                        self._fx_jobs.insert(0, (kind, what, sizes))
                self._fx_idle_timer.start(25, True)
                return
        except Exception as ex:
            P.log_dbg("[Fantasy] idle: %s" % ex)

    # ================================================================== options and the global screen
    def fx_options_changed(self):
        """Fantasy Theme Style: shown at once, no restart."""
        finish, self._fx_mode = option("ball"), option("motion")
        if finish != self._fx_finish:
            pictures.drop(os.path.join(ASSETS, "ball", self._fx_finish))
            self._fx_finish, self._fx_ink, self._fx_drawn = finish, INK[finish], None
            self._fx_texts.clear()
        self._fx_timer.stop()
        self._fx_motion.jump()
        self._fx_changed()

    def open_all_matches_screen(self):
        if self._fx_on:
            self.session.openWithCallback(self.on_all_matches_closed, FantasyGlobeAllScreen)
        else:
            super(GlobeMixin, self).open_all_matches_screen()

    def on_all_matches_closed(self, result=None):
        if result is True and self._fx_on:
            self.close(True)                             # theme changed over there: reopen in it
            return
        super(GlobeMixin, self).on_all_matches_closed(result)


class FantasyGlobeScreen(GlobeMixin, P.SimpleSportsScreen):
    """My leagues on the ball."""

    def __init__(self, session):
        P.SimpleSportsScreen.__init__(self, session)
        self._fx_setup()


class FantasyGlobeAllScreen(GlobeMixin, P.AllSoccerMatchesScreen):
    """Global Soccer Today: 50+ leagues on the ball, UP / DOWN turn from league to league."""

    def __init__(self, session):
        P.AllSoccerMatchesScreen.__init__(self, session)
        self._fx_setup()
