"""Checks the globe engine against the ray tracer's independent geometry (tools/football.py)."""
import os, sys, math, random
HERE = os.path.dirname(os.path.abspath(__file__))
import paths                                   # finds globe.py, whether tools/ lies next to themes/ or inside the theme
import numpy as np, globe as G
import football as F
ok = bad = 0
def check(name, cond, info=''):
    global ok, bad
    if cond: ok += 1
    else: bad += 1; print('FAIL', name, info)
A = lambda m: np.array(m)
pts = np.array([G.unit(*p) for p in G.PANELS])
check('20 panels on the unit sphere', len(pts) == 20 and np.allclose((pts ** 2).sum(1), 1))
d = np.degrees(np.arccos(np.clip(pts @ pts.T, -1, 1))); d[np.arange(20), np.arange(20)] = 999
check('every panel has exactly three neighbours one step away', all((abs(r - math.degrees(G.STEP)) < 1e-6).sum() == 3 for r in d) and d.min() > 41.8)
def setdiff(a, b): return np.abs(a[:, None] - b[None]).max(-1).min(1).max()
for k in 'UD':
    check('rest view %s equals the ray tracer' % k, setdiff(pts @ A(G.REST[k]).T, F.HEX @ F.rest(k).T) < 1e-9)
    check('front panel centred ' + k, max((pts @ A(G.REST[k]).T)[:, 2]) > 1 - 1e-12)
for k in 'UD':
    for m, (deg, ang) in G.MOVES[k].items():
        R = A(G.roll(deg, ang)); check('roll matrix equals the ray tracer %s %s' % (k, m), np.allclose(R, F.roll(deg, ang)))
        check('lands on the other view %s %s' % (k, m), setdiff(pts @ (R @ A(G.REST[k])).T, pts @ A(G.REST[G.flip(k)]).T) < 1e-9)
        # a backwards film must show the same ball
        film, way = G.FILM[(k, m)]; k0, m0 = [q for q, f in G.FILM.items() if f == (film, 1)][0]; dg, an = G.MOVES[k0][m0]
        n = G.film_steps(m, k)
        for i in range(n + 1):
            p = G.film_progress(i, n); here = pts @ (A(G.roll(deg, ang * p)) @ A(G.REST[k])).T
            j = i if way > 0 else n - i; q = G.film_progress(j, n); film_ball = pts @ (A(G.roll(dg, an * q)) @ A(G.REST[k0])).T
            check('film step shows the right ball %s %s %d' % (k, m, i), setdiff(here, film_ball) < 1e-9)
            check('film index round trip', G.film_index(p, n) == i)
# slots: panel frames point at real panels, arriving frame ends in front
P = G.Projector(432, 960, 541)
for k in 'UD':
    v = pts @ A(G.REST[k]).T
    for s in 'LRV':
        c = A(P.slot_frame(k, s)) @ np.array([0, 0, 1.]); check('slot %s%s is a panel' % (k, s), np.abs(v - c).max(1).min() < 1e-9)
    for m in G.MOVES[k]:
        check('arriving ends in front', np.allclose(A(P.arriving_frame(k, m, 1.0)), np.eye(3)))
        for p in (0, .3, .8):
            c = A(P.arriving_frame(k, m, p)) @ np.array([0, 0, 1.]); w = v @ A(G.roll(G.MOVES[k][m][0], G.MOVES[k][m][1] * p)).T
            check('arriving panel is a panel', np.abs(w - c).max(1).min() < 1e-9)
    b = -90 if k == 'U' else 90; pc = np.array([math.cos(math.radians(b)) * math.sin(G.PENTAGON_ANGLE), math.sin(math.radians(b)) * math.sin(G.PENTAGON_ANGLE), math.cos(G.PENTAGON_ANGLE)])
    check('pentagon centre ' + k, np.abs(F.PENT @ F.rest(k).T - pc).max(1).min() < 1e-6)
x, y, z, s = P.point(P.slot_frame('U', 'C')); check('front card centred, full size', (round(x), round(y), round(z, 6), round(s, 6)) == (960, 541, 1, 1))
x, y, z, s = P.point(P.slot_frame('U', 'R')); check('right card lower right and smaller', x > 1200 and y > 650 and .6 < s < .64, (x, y, z, s))
x, y, z, s = P.point(P.slot_frame('D', 'L')); check('left card upper left in D', x < 720 and y < 430, (x, y))
# motion: always lands on the pressed card, whatever the frame time and the key mashing
random.seed(5)
for trial in range(4000):
    n = random.choice((1, 2, 3, 5, 6, 7, 20, 27, 63, 152)); g = []
    while len(g) < n: g += [len(g)] * random.randint(1, 9)
    rows = G.make_rows(g[:n]); m = G.Motion(random.choice('UD')); focus = random.randrange(n); front = focus; kind0 = m.kind; t = 0; lands = 0
    dt = random.choice((.02, .033, .05, .12, .35))
    for _ in range(random.randint(1, 14)):
        mv = random.choice(('right', 'right', 'left', 'up', 'down')); new = G.step_card(n, rows, focus, mv); m.push(mv, focus, new); focus = new
        for _k in range(random.randint(0, 5)):
            if m.advance(dt): front = m.jump_front
    guard = 0
    while m.moving and guard < 400:
        guard += 1
        if m.advance(dt): front = m.jump_front
        if m.moving: check('progress in range', -0.35 < m.p < 1.6, m.p); check('frame exists', 0 <= m.index() <= G.SPIN_STEPS)
    check('comes to rest', not m.moving and guard < 200, guard); check('lands on the chosen card', front == focus, (front, focus))
m = G.Motion('U'); m.push('right', 0, 1); t = 0
while not m.advance(1 / 60.): t += 1 / 60.
print('one roll at 60 fps: %.0f ms' % (t * 1000)); check('one roll is quick', .2 < t < .45, t)
m = G.Motion('U'); m.push('right', 0, 1); seq = []
while True:
    end = m.advance(.030)
    if end: break
    seq.append((m.kind + m.move[0], m.index()))
print('film steps shown at 33 fps:', [s[1] for s in seq])
# rows and rings
check('rows', G.make_rows(list('aaaaaaabbc')) == [0, 5, 7, 9]); check('rows empty', G.make_rows([]) == [])
check('down goes to next row', G.step_card(10, [0, 5, 7, 9], 6, 'down') == 7); check('up wraps', G.step_card(10, [0, 5, 7, 9], 2, 'up') == 9)
check('one row', G.step_card(4, [0], 2, 'down') == 3 and G.step_card(4, [0], 2, 'up') == 0)
check('ring sizes', G.ring(1, 0) == (None, None) and G.ring(2, 0) == (None, 1) and G.ring(3, 0) == (2, 1))
# everything written on a card stays inside its panel (outlines from the ray tracer's geometry)
import side_layout as L
front = np.array([(960 + 432 * x, 541 - 432 * y) for x, y in F.hexagon_outline(F.HEX[0], F.rest('U'), scale=.955)])
q = L.P.spots(L.P.slot_frame('U', 'C'), G.SPOTS, G.SIDE_SPOTS)
for n in 'ha': check('front crest inside', min(L.dist_in(front, np.array((q[n][0] + 44 * math.cos(a), q[n][1] + 44 * math.sin(a)))) for a in np.arange(0, 6.28, .3)) > 0)
for n, w, h in (('hn', 74, 26), ('an', 74, 26), ('t', 172, 28), ('s', 160, 50)): check('front %s inside' % n, L.box(front, q[n][0], q[n][1], w, h) > 0, L.box(front, q[n][0], q[n][1], w, h))
for k, d in L.clear(G.SIDE_SPOTS, G.LEAN).items():
    for n, v in d.items(): check('side %s %s inside' % (k, n), v > 0, v)
arab = (dict(G.SPOTS, **G.ARABIC_SPOTS[0]), dict(G.SIDE_SPOTS, **G.ARABIC_SPOTS[1])); q = L.P.spots(L.P.slot_frame('U', 'C'), arab[0], arab[1])
for n in ('hn', 'an'): check('front arabic %s inside' % n, L.box(front, q[n][0], q[n][1], G.ARABIC_ROOM[0], 24) > 0, L.box(front, q[n][0], q[n][1], G.ARABIC_ROOM[0], 24))
for k, poly in L.OUT.items():
    q = L.P.spots(L.P.slot_frame(*k), arab[0], arab[1])
    for n in ('hn', 'an'): v = L.box(poly, q[n][0], q[n][1], G.ARABIC_ROOM[1], 14); check('side arabic %s %s inside' % (k, n), v > -3, v)
# the layout moves without a jump: front layout at rest, side layout one panel away, in small steps between
last = None
for i in range(101):
    q = L.P.spots(G.Projector.moving_frame('U', 'right', i / 100.), G.SPOTS, G.SIDE_SPOTS)
    if last: check('no jump on the way', max(abs(q[n][0] - last[n][0]) + abs(q[n][1] - last[n][1]) for n in q) < 9)
    last = q
end = L.P.spots(L.P.slot_frame('D', 'L'), G.SPOTS, G.SIDE_SPOTS); check('arrives in the side layout', max(math.hypot(end[n][0] - last[n][0], end[n][1] - last[n][1]) for n in end) < .5)
print('%d checks passed, %d failed' % (ok, bad)); sys.exit(bad > 0)
