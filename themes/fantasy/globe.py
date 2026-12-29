# -*- coding: utf-8 -*-
"""Fantasy theme: the football globe - geometry, projection, motion and paging.

Pure Python without any enigma2 import (Python 2.7 and 3), so every part of it can be
tested on a PC.

THE BALL
    A football is a truncated icosahedron: 12 black pentagons and 20 white hexagons. The
    hexagons ARE the match cards. Their centres lie on four latitude rows of five panels
    (+-52.62 and +-10.81 degrees, 72 degrees apart), so cards tile the surface and can
    never overlap, however many matches there are.

TWO VIEWS
    With a hexagon in front and upright, the ball can only look one of two ways:
        "U"  a black pentagon below the front panel (cards lower left, lower right, above)
        "D"  a black pentagon above the front panel (cards upper left, upper right, below)
    Rolling the ball over a seam (41.81 degrees) always turns U into D and D into U. The
    long way round the same great circle (138.19 degrees) crosses the black pentagon, and
    also lands exactly on the other view. That is why two still pictures and four short
    films are enough for every possible rotation (see FILM; reverse moves play backwards).

ENDLESS BALL
    Only the panels near the front are ever readable, so the match shown on a panel is
    chosen while that panel is behind the ball. 1 match or 150, the ball just keeps turning.
"""
from __future__ import absolute_import, division, unicode_literals
import math
import sys
if sys.version_info[0] < 3:
    from ...dreamos import round        # DreamOS (Python 2.7): see dreamos.py

STEP = math.acos(math.sqrt(5.0) / 3.0)          # 41.81 deg: hexagon centre to the next hexagon centre
LONG = math.pi - STEP                           # 138.19 deg: over the black pentagon to the next one
CAMERA = 4.2                                    # eye distance from the ball's centre, in ball radii
FOCAL = math.sqrt(CAMERA * CAMERA - 1.0)        # makes the ball's outline exactly one radius wide
ROLL_STEPS = 12                                 # film steps of a 41.81 deg roll
SPIN_STEPS = 16                                 # film steps of a 138.19 deg spin
ROW_SIZE = 5                                    # panels on one latitude row of the ball


# ------------------------------------------------------------------ rotation matrices (3x3, row major)
def mat_mul(a, b):
    return tuple(tuple(a[r][0] * b[0][c] + a[r][1] * b[1][c] + a[r][2] * b[2][c] for c in (0, 1, 2)) for r in (0, 1, 2))


def mat_vec(m, v):
    return (m[0][0] * v[0] + m[0][1] * v[1] + m[0][2] * v[2],
            m[1][0] * v[0] + m[1][1] * v[1] + m[1][2] * v[2],
            m[2][0] * v[0] + m[2][1] * v[1] + m[2][2] * v[2])


def unit(lat, lon):
    """Spherical coordinates (radians) -> point on the unit sphere. x right, y up, z to the viewer."""
    c = math.cos(lat)
    return (c * math.sin(lon), math.sin(lat), c * math.cos(lon))


def view(lat, lon):
    """Pitch * yaw: the rotation that brings (lat, lon) to the front with the poles upright."""
    cy, sy, cp, sp = math.cos(lon), math.sin(lon), math.cos(lat), math.sin(lat)
    yaw = ((cy, 0.0, -sy), (0.0, 1.0, 0.0), (sy, 0.0, cy))
    pitch = ((1.0, 0.0, 0.0), (0.0, cp, -sp), (0.0, sp, cp))
    return mat_mul(pitch, yaw)


def roll(deg, angle):
    """The ball rolls so that whatever lies `angle` away in screen direction `deg`
    (0 = right, 90 = up) comes to the front. Rodrigues' formula for an axis that lies in
    the screen plane, at right angles to the direction of travel."""
    d = math.radians(deg)
    ax, ay = math.sin(d), -math.cos(d)
    s, c = math.sin(angle), math.cos(angle)
    t = 1.0 - c
    return ((c + ax * ax * t, ax * ay * t, ay * s),
            (ax * ay * t, c + ay * ay * t, -ax * s),
            (-ay * s, ax * s, c))


# latitude of the two inner rows: from cos(STEP) = cos(lat)^2 * (1 + cos 36) - 1
ROW_LAT = math.acos(math.sqrt((1.0 + math.cos(STEP)) / (1.0 + math.cos(math.radians(36.0)))))
PANELS = tuple((lat, math.radians(off + 72.0 * k))
               for lat, off in ((ROW_LAT + STEP, 0.0), (ROW_LAT, 0.0), (-ROW_LAT, 36.0), (-ROW_LAT - STEP, 36.0))
               for k in range(ROW_SIZE))                              # (latitude, longitude) of the 20 hexagons
REST = {"U": view(ROW_LAT, 0.0), "D": view(-ROW_LAT, math.radians(36.0))}

# screen direction (degrees) and angle of every move, by the view it starts from
MOVES = {"U": {"right": (-30.0, STEP), "left": (-150.0, STEP), "up": (90.0, STEP), "down": (-90.0, LONG)},
         "D": {"right": (30.0, STEP), "left": (150.0, STEP), "down": (-90.0, STEP), "up": (90.0, LONG)}}
OPPOSITE = {"right": "left", "left": "right", "up": "down", "down": "up"}
# film letter and playing direction: a move out of "D" is a move out of "U" played backwards
FILM = {("U", "right"): ("r", 1), ("U", "left"): ("l", 1), ("U", "up"): ("v", 1), ("U", "down"): ("s", 1),
        ("D", "left"): ("r", -1), ("D", "right"): ("l", -1), ("D", "down"): ("v", -1), ("D", "up"): ("s", -1)}
# screen direction of the cards around the front one; "V" is the row above (U) or below (D)
SLOTS = {"U": {"R": -30.0, "L": -150.0, "V": 90.0}, "D": {"R": 30.0, "L": 150.0, "V": -90.0}}
PENTAGON = {"U": -90.0, "D": 90.0}              # the black pentagon under / over the front card
PENTAGON_ANGLE = math.acos(math.sqrt((5.0 + 2.0 * math.sqrt(5.0)) / 15.0))   # 37.38 deg


def flip(kind):
    return "D" if kind == "U" else "U"


def film_steps(move, kind):
    return SPIN_STEPS if MOVES[kind][move][1] == LONG else ROLL_STEPS


def film_progress(i, n):
    """How far the ball has rolled (0..1) in film step i of n: close together at both ends,
    where the ball is slow, and further apart in the fast middle."""
    return 0.5 - 0.5 * math.cos(math.pi * i / float(n))


def film_index(p, n):
    """The film step nearest to progress p."""
    p = min(1.0, max(0.0, p))
    return int(round(n * math.acos(1.0 - 2.0 * p) / math.pi))


def film_frame(kind, move, i):
    """Picture name of film step i (0 and the last step are the still views)."""
    n = film_steps(move, kind)
    if i <= 0:
        return kind.lower()
    if i >= n:
        return flip(kind).lower()
    film, way = FILM[(kind, move)]
    return "%s%d" % (film, i if way > 0 else n - i)


class Projector(object):
    """Perspective projection of points on the ball to screen pixels."""

    def __init__(self, radius, cx, cy):
        self.r, self.cx, self.cy = float(radius), float(cx), float(cy)
        self.near = FOCAL / (CAMERA - 1.0)

    def point(self, frame, u=0.0, v=0.0):
        """(x, y, depth, size) of the spot (u right, v up; radians) on the panel that `frame`
        has carried away from the front. depth: 1 = nearest point, 0 = the ball's outline,
        negative = behind; size: 1 for the front card, smaller towards the edge."""
        n = 1.0 / math.sqrt(u * u + v * v + 1.0)
        x, y, z = mat_vec(frame, (u * n, v * n, n))
        k = FOCAL / (CAMERA - z)
        return self.cx + x * k * self.r, self.cy - y * k * self.r, z, card_size(frame[2][2])

    def spots(self, frame, front, side_on=None):
        """Screen positions of a card's crests and texts. front: {name: (u, v)} in radians from
        the middle of the front card; side_on: the same for the cards next to it (in between,
        while the ball rolls, a mix of both). The far half of a panel seen from the side is
        foreshortened, so its middle leans towards the front, to the centre of what can be
        seen, and the card is laid out evenly around that point."""
        m = frame[2]
        t = min(1.0, max(0.0, (1.0 - m[2]) / (1.0 - math.cos(STEP)))) if side_on else 0.0
        side = math.sqrt(m[0] * m[0] + m[1] * m[1])
        lean = LEAN * (1.0 - m[2]) / side if side > 1e-6 else 0.0
        u0, v0 = lean * m[0], lean * m[1]
        x0, y0 = self.point(frame, u0, v0)[:2]
        xu, yu = self.point(frame, u0 + 0.05, v0)[:2]
        xv, yv = self.point(frame, u0, v0 + 0.05)[:2]
        ux, uy, vx, vy = (xu - x0) * 20.0, (yu - y0) * 20.0, (xv - x0) * 20.0, (yv - y0) * 20.0      # px per radian
        out = {}
        for k, (u, v) in front.items():
            if t:
                u, v = u + (side_on[k][0] - u) * t, v + (side_on[k][1] - v) * t
            out[k] = (x0 + u * ux + v * vx, y0 + u * uy + v * vy)
        return out

    @staticmethod
    def slot_frame(kind, slot):
        """Rotation that carries the front panel to a neighbouring slot of a still view."""
        if slot == "C":
            return ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))
        return roll(SLOTS[kind][slot], -STEP)

    @staticmethod
    def moving_frame(kind, move, progress, slot="C"):
        """The same for a slot's panel while the ball is rolling."""
        deg, angle = MOVES[kind][move]
        turn = roll(deg, angle * progress)
        return turn if slot == "C" else mat_mul(turn, Projector.slot_frame(kind, slot))

    @staticmethod
    def arriving_frame(kind, move, progress):
        """The panel that will be in front when the move is over."""
        deg, angle = MOVES[kind][move]
        return roll(deg, -angle * (1.0 - progress))


# where things are on a card, in radians from its middle: right, up (550 px per radian on the front panel
# at 1920x1080). h/a crests, s score, t status, hn/an short names. The side layout is the one with the most
# distance to the panel's outline (found by tools/side_layout.py, checked by tools/test_globe.py)
SPOTS = {"h": (-0.238, 0.022), "a": (0.238, 0.022), "s": (0.0, 0.022), "t": (0.0, 0.222),
         "hn": (-0.236, -0.117), "an": (0.236, -0.117)}
SIDE_SPOTS = {"h": (-0.20, 0.05), "a": (0.20, 0.05), "s": (0.0, 0.05), "t": (0.0, 0.18),
              "hn": (-0.20, -0.06), "an": (0.20, -0.06)}
NAME_ROOM = (150, 74)                        # width of a short name on the front / side cards (design px)
# Arabic has no three-letter codes: whole names, moved together where the hexagon is wider
ARABIC_SPOTS = ({"hn": (-0.158, -0.115), "an": (0.158, -0.115)}, {"hn": (-0.135, -0.065), "an": (0.135, -0.065)})
ARABIC_ROOM = (156, 92)
LEAN = 0.38                  # see Projector.spots
CARD_MIN_DEPTH = 0.52        # cards turned further away than this are not drawn (hidden panels)


def card_size(depth):
    """Size of a card by the depth of its panel: 1 in front, 0.62 one panel away."""
    return max(0.0, 1.0 - 1.49 * (1.0 - depth))


# ------------------------------------------------------------------ motion
class Motion(object):
    """Moves of the ball, run by a critically damped spring: quick start, soft landing, and
    key presses during a turn carry the speed over instead of starting again.

    A segment is one roll from still view to still view. push() may be called at any time;
    advance(dt) works for any frame time, so slow receivers show fewer pictures but the
    ball still arrives after the same time."""

    # The spring is aimed a little beyond the panel and stopped on it: the ball keeps moving visibly
    # until it lands (a new film picture on nearly every tick) and then stands still at once.
    SPEED = 12.5             # spring frequency (1/s): one roll takes about 0.3 seconds
    AIM = 1.12
    LANDED = 0.975           # close enough: 1 degree before the still view
    MAX_QUEUE = 2            # further presses move the target, they don't add turns

    def __init__(self, kind="U"):
        self.kind = kind     # still view the current segment starts from (or rests at)
        self.move = None
        self.src = self.dst = None
        self.p = 0.0
        self.v = 0.0
        self.queue = []      # [(move, dst card)]

    @property
    def moving(self):
        return self.move is not None

    def index(self):
        return film_index(self.p, film_steps(self.move, self.kind)) if self.move else 0

    def progress(self):
        """Progress of the picture on screen (cards must sit on its panels, not between them)."""
        n = film_steps(self.move, self.kind)
        return film_progress(self.index(), n)

    def push(self, move, src, dst):
        if self.move is None:
            self.move, self.src, self.dst, self.p, self.v = move, src, dst, 0.0, 0.0
            return
        last = self.queue[-1][0] if self.queue else self.move
        if move == OPPOSITE[last]:
            if self.queue:                       # take back the last press
                self.queue.pop()
                if self.queue:
                    self.queue[-1] = (self.queue[-1][0], dst)
                else:
                    self.dst = dst
            else:                                # turn round on the way
                self.kind, self.move = flip(self.kind), move
                self.src, self.dst = self.dst, dst
                self.p, self.v = 1.0 - self.p, -self.v
        elif len(self.queue) < self.MAX_QUEUE:
            self.queue.append((move, dst))
        else:
            self.queue[-1] = (move, dst)

    def jump(self):
        """Finish at once. Returns the card in front."""
        card = self.dst
        if self.move:
            self.kind = flip(self.kind)
        for _move, dst in self.queue:
            self.kind = flip(self.kind)
            card = dst
        self.move, self.queue, self.p, self.v = None, [], 0.0, 0.0
        return card

    def advance(self, dt):
        """Move on by dt seconds. True when the ball has just come to rest."""
        if self.move is None:
            return False
        w = self.SPEED
        d = self.p - (self.AIM + len(self.queue))        # distance to the target (negative)
        e = math.exp(-w * dt)
        a = (self.v + w * d) * dt
        self.p += (d + a) * e - d                # closed form of the damped spring
        self.v = (self.v - w * a) * e
        while self.queue and self.p >= 1.0:
            move, dst = self.queue.pop(0)
            if move != self.move:
                self.v *= 0.6                    # new direction: some of the swing is lost
            self.kind = flip(self.kind)
            self.p -= 1.0
            self.src, self.move, self.dst = self.dst, move, dst
        if not self.queue and self.p >= self.LANDED and self.v >= 0.0:
            self.jump_front = self.dst
            self.kind = flip(self.kind)
            self.move, self.p, self.v = None, 0.0, 0.0
            return True
        return False


# ------------------------------------------------------------------ which match is where
def make_rows(groups, whole=()):
    """groups: the group key of every card, in order. Returns the first card of every row:
    a new group starts a row, and long groups are cut every five cards (one turn's panels),
    except the ones in `whole`."""
    rows, last, n = [], None, 0
    for i, g in enumerate(groups):
        if i == 0 or g != last or (n >= ROW_SIZE and g not in whole):
            rows.append(i)
            n = 0
        last = g
        n += 1
    return rows


def row_of(rows, i):
    r = 0
    for k, start in enumerate(rows):
        if start <= i:
            r = k
    return r


def step_card(count, rows, i, move):
    """The card reached from card i. Left / right go round the ball; up / down go to the
    first card of the row before / after (with one row only, to its first / last card)."""
    if count <= 0:
        return 0
    if move == "right":
        return (i + 1) % count
    if move == "left":
        return (i - 1) % count
    if len(rows) < 2:
        return 0 if move == "up" else count - 1
    r = row_of(rows, i) + (1 if move == "down" else -1)
    return rows[r % len(rows)]


def ring(count, i):
    """Cards on the panels left and right of card i; never the same match twice."""
    right = (i + 1) % count if count > 1 else None
    left = (i - 1) % count if count > 2 else None
    return left, right
