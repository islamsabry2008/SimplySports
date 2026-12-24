#!/usr/bin/env python3
"""Draws every picture of the Fantasy theme (run on a PC, never on the receiver).

    python3 make_assets.py <themes/fantasy/assets>            needs numpy, opencv, cairocffi, gcc, pngquant, optipng

ball/<finish>/<view>_<px>.png   the ball at rest: u = black pentagon below the front panel, d = above it
ball/<finish>/<roll><n>.png     the moving ball, 584 px, n = 1.. (r right, l left, v up: 41.8 deg; s down: 138.2 deg)
stage_<px>.jpg                  backdrop with the side panels for 1280, 1920 and 2560 px wide screens
plate_<state>_<px>.png          light on the edge of the front panel (320, 480, 640 px wide)
pill_<state>_<px>.png           shape behind the match status of the front card (120, 180, 240 px wide)
icon_*.png                      side panel pictures of the two menu cards
"""
import os, sys, math, subprocess, tempfile
import numpy as np, cv2, cairocffi as cairo
from concurrent.futures import ThreadPoolExecutor
from football import *
import stage
import paths
import globe

R0, PAD = 432, 6                        # ball radius at 1920x1080 and the empty border of its picture
SIZE0 = 2 * (R0 + PAD)                  # 876
ROLL_N, SPIN_N = globe.ROLL_STEPS, globe.SPIN_STEPS      # film steps of a 41.8 / 138.2 deg roll (1..n-1 are stored)
FINISH = (('neon', 0), ('classic', 1))
REST_PX = (584, 876, 1168)              # 720p, 1080p, 1440p
MOVE_PX = 584

def radius(px): return R0 * px / float(SIZE0)
def u8(im, bgra=True):
    x = im.copy(); x[x[..., 3] <= 1 / 510.] = 0
    if bgra: x = x[..., [2, 1, 0, 3]]
    return (np.clip(x, 0, 1) * 255 + .5).astype(np.uint8)
def palette(im, path, colors, dither):
    tmp = path + '.32.png'; cv2.imwrite(tmp, u8(im), [cv2.IMWRITE_PNG_COMPRESSION, 1])
    cmd = ['pngquant', '--force', '--speed', '1', '--strip', '--output', path]
    cmd += ['--floyd=%g' % dither] if dither else ['--nofs']
    subprocess.check_call(cmd + [str(colors), '--', tmp]); os.remove(tmp)
    subprocess.check_call(['optipng', '-quiet', '-fix', '-o3', path])
def rgba(im, path):
    cv2.imwrite(path, u8(im), [cv2.IMWRITE_PNG_COMPRESSION, 9]); subprocess.check_call(['optipng', '-quiet', '-o3', path])

def moving(style, kind, deg, ang, blur_ang, px, sub=11):
    acc = 0
    for k in range(sub):
        f = render(px, radius(px), roll(deg, ang + ((k + .5) / sub - .5) * blur_ang) @ rest(kind), style=style, ss=2)
        f[..., :3] *= f[..., 3:]; acc = acc + f
    acc /= sub; acc[..., :3] /= np.maximum(acc[..., 3:], 1e-6); return acc

def balls(out):
    jobs = []
    for name, style in FINISH:
        d = os.path.join(out, 'ball', name); os.makedirs(d, exist_ok=True)
        for px in REST_PX:
            for kind in 'UD':
                im = render(px, radius(px), rest(kind), style=style, ss=5)
                jobs.append((im, os.path.join(d, '%s_%d.png' % (kind.lower(), px)), 256, .8))
        for tag, deg, ang, n, col in (('r', -30, STEP, ROLL_N, 160), ('l', -150, STEP, ROLL_N, 160), ('v', 90, STEP, ROLL_N, 160), ('s', -90, LONG, SPIN_N, 128)):
            for i in range(1, n):            # same spacing as the engine's film_progress(); the blur follows the speed
                p = globe.film_progress(i, n); dp = (globe.film_progress(i + 1, n) - globe.film_progress(i - 1, n)) / 2
                jobs.append((moving(style, 'U', deg, ang * p, ang * dp * .7, MOVE_PX), os.path.join(d, '%s%d.png' % (tag, i)), col, 0))
    with ThreadPoolExecutor(2) as ex: list(ex.map(lambda j: palette(*j), jobs))

# ---- overlays drawn on the ball -----------------------------------------------------------------
SCALE = [1.0]                            # shapes are drawn for 1280, 1920 and 2560 px wide screens
SCREENS = (2 / 3., 1.0, 4 / 3.)
def surf(w, h, draw):
    """draw(cairo context) in design px -> premultiplied rgba at the current scale"""
    W_, H_ = int(round(w * SCALE[0])), int(round(h * SCALE[0]))
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, W_, H_); c = cairo.Context(s); c.scale(W_ / float(w), H_ / float(h)); draw(c)
    a = np.frombuffer(s.get_data(), np.uint8).reshape(H_, W_, 4).astype(np.float32) / 255.
    return a[..., [2, 1, 0, 3]].copy()
def unmul(p): q = p.copy(); q[..., :3] = np.where(p[..., 3:] > 1e-4, p[..., :3] / np.maximum(p[..., 3:], 1e-4), 0); return q
def pblur(p, sig): return cv2.GaussianBlur(p, (0, 0), sig * SCALE[0])
def pover(a, b): return b + a * (1 - b[..., 3:])
def path(c, pts, ox, oy, r):
    for i, (x, y) in enumerate(pts): (c.line_to if i else c.move_to)(ox + x * r, oy - y * r)
    c.close_path()
def panel_of(kind, deg):
    """centre (ball space) of the hexagon next to the front one, at screen angle deg"""
    B = rest(kind); v = np.array([math.cos(math.radians(deg)) * math.sin(STEP), math.sin(math.radians(deg)) * math.sin(STEP), math.cos(STEP)])
    return HEX[np.argmax((HEX @ B.T) @ v)]

PLATES = {'soon': ((.16, .80, 1.), (.40, .50, 1.)), 'live': ((1., .22, .36), (1., .45, .30)), 'done': ((.62, .72, .95), (.42, .50, .80)),
          'goal': ((1., .80, .25), (1., .58, .15)), 'menu': ((.70, .42, 1.), (.36, .60, 1.))}
PLATE_W, PLATE_H = 480, 424
def plates(out):
    pts = hexagon_outline(HEX[0], rest('U'), scale=.955)
    for name, (c1, c2) in PLATES.items():
        def edge(c, lw, al):
            g = cairo.LinearGradient(PLATE_W * .2, 0, PLATE_W * .8, PLATE_H); g.add_color_stop_rgba(0, *c1, al); g.add_color_stop_rgba(1, *c2, al)
            path(c, pts, PLATE_W / 2., PLATE_H / 2., R0); c.set_source(g); c.set_line_width(lw); c.set_line_join(cairo.LINE_JOIN_ROUND); c.stroke()
        def fill(c):
            g = cairo.RadialGradient(PLATE_W / 2., PLATE_H * .36, 10, PLATE_W / 2., PLATE_H / 2., 240)
            g.add_color_stop_rgba(0, c1[0] * .5 + .15, c1[1] * .5 + .15, c1[2] * .5 + .2, .20); g.add_color_stop_rgba(.72, *c2, .07); g.add_color_stop_rgba(1, *c1, .26)
            path(c, pts, PLATE_W / 2., PLATE_H / 2., R0); c.set_source(g); c.fill()
        p = surf(PLATE_W, PLATE_H, fill)
        glow = surf(PLATE_W, PLATE_H, lambda c: edge(c, 9, .95))
        p = pover(p, pblur(glow, 13) * .95); p = pover(p, pblur(glow, 4.5) * .70)
        p = pover(p, surf(PLATE_W, PLATE_H, lambda c: edge(c, 4.6, 1.)))
        def core(c):
            path(c, pts, PLATE_W / 2., PLATE_H / 2., R0); c.set_source_rgba(1, 1, 1, .62); c.set_line_width(1.5); c.stroke()
        p = pover(p, surf(PLATE_W, PLATE_H, core))
        palette(unmul(p), os.path.join(out, 'plate_%s_%d.png' % (name, p.shape[1])), 256, 1.0)

# ---- status pills behind the text of the front card, and the icons of the side panels --------------
PILLS = {'live': ((1., .16, .33), (.86, .05, .30)), 'break': ((1., .66, .16), (.90, .42, .06)), 'goal': ((1., .80, .22), (.96, .52, .05)),
         'done': ((.36, .44, .68), (.22, .28, .50)), 'soon': ((.06, .55, .86), (.10, .33, .78)), 'off': ((.93, .45, .12), (.70, .26, .08)),
         'menu': ((.52, .26, .95), (.30, .22, .82))}
PILL_W, PILL_H = 180, 36
def pills(out):
    for name, (c1, c2) in PILLS.items():
        def body(c, k=9.0, m=4.0):
            stage.cut_panel(c, m, m, PILL_W - 2 * m, PILL_H - 2 * m, k)
        def fill(c):
            g = cairo.LinearGradient(0, 0, 0, PILL_H); g.add_color_stop_rgba(0, *c1, .97); g.add_color_stop_rgba(1, *c2, .97)
            body(c); c.set_source(g); c.fill()
        def edge(c):
            body(c, 8.6, 4.8); c.set_source_rgba(1, 1, 1, .42); c.set_line_width(1.3); c.stroke()
        p = surf(PILL_W, PILL_H, fill); glow = pblur(p, 2.6) * .75
        p = pover(surf(PILL_W, PILL_H, edge), pover(p, glow))
        palette(unmul(p), os.path.join(out, 'pill_%s_%d.png' % (name, p.shape[1])), 128, .8)

def ring_icon(draw, c1, c2, size=360):
    """A neon line drawing in a hexagon frame, 360 px, scaled down by the receiver."""
    def frame(c, lw, al):
        g = cairo.LinearGradient(0, 0, size, size); g.add_color_stop_rgba(0, *c1, al); g.add_color_stop_rgba(1, *c2, al)
        c.set_source(g); c.set_line_width(lw); c.set_line_join(cairo.LINE_JOIN_ROUND); c.set_line_cap(cairo.LINE_CAP_ROUND)
        stage.hexagon(c, size / 2., size / 2., 158, math.pi / 6); c.stroke()
        draw(c, size / 2., size / 2.); c.stroke()
    def fill(c):
        stage.hexagon(c, size / 2., size / 2., 158, math.pi / 6); c.set_source_rgba(.05, .10, .30, .55); c.fill()
    glow = surf(size, size, lambda c: frame(c, 13, .9))
    p = pover(surf(size, size, lambda c: frame(c, 8, 1.)), pover(pblur(glow, 11) * .8, surf(size, size, fill)))
    return pover(surf(size, size, lambda c: (frame(c, 2.6, 0), c.set_source_rgba(1, 1, 1, .65), draw(c, size / 2., size / 2.), c.stroke())), p)

def icons(out):
    def globe_(c, x, y):
        r = 92; c.new_path(); c.arc(x, y, r, 0, 2 * math.pi)
        for k in (.42, .0):
            c.save(); c.translate(x, y)
            if k: c.scale(k, 1); c.new_sub_path(); c.arc(0, 0, r, 0, 2 * math.pi)
            else: c.move_to(0, -r); c.line_to(0, r)
            c.restore()
        c.move_to(x - r, y); c.line_to(x + r, y)
        for s in (-1, 1):
            h = 46; w = math.sqrt(r * r - h * h); c.move_to(x - w, y + s * h); c.line_to(x + w, y + s * h)
    def ball_(c, x, y):
        r = 92; c.new_path(); c.arc(x, y, r, 0, 2 * math.pi)
        for q in range(5):
            a1, a2 = -math.pi / 2 + q * 2 * math.pi / 5, -math.pi / 2 + (q + 1) * 2 * math.pi / 5
            c.move_to(x + 34 * math.cos(a1), y + 34 * math.sin(a1)); c.line_to(x + 34 * math.cos(a2), y + 34 * math.sin(a2))
            c.move_to(x + 34 * math.cos(a1), y + 34 * math.sin(a1)); c.line_to(x + 66 * math.cos(a1), y + 66 * math.sin(a1))
            for s in (-1, 1): c.move_to(x + 66 * math.cos(a1), y + 66 * math.sin(a1)); c.line_to(x + r * math.cos(a1 + s * .30), y + r * math.sin(a1 + s * .30))
    def fans_(c, x, y):
        c.new_path()
        for dx, dy, k in ((-62, -6, .82), (62, -6, .82), (0, -20, 1.0)):
            cx_, cy_ = x + dx, y + dy
            c.new_sub_path(); c.arc(cx_, cy_ - 22 * k, 23 * k, 0, 2 * math.pi)
            c.new_sub_path(); c.arc(cx_, cy_ + 62 * k, 44 * k, math.pi * 1.06, math.pi * 1.94)
        c.move_to(x - 98, y + 72); c.line_to(x + 98, y + 72)
        for s in (-1, 1): c.move_to(x + s * 26, y - 62); c.line_to(x + s * 44, y - 96)
        c.move_to(x, y - 74); c.line_to(x, y - 104)
    for name, draw, c1, c2 in (('globe', globe_, (.16, .84, 1.), (.45, .45, 1.)), ('ball', ball_, (.55, .50, 1.), (.88, .34, .98)), ('fans', fans_, (.95, .36, .80), (.50, .48, 1.))):
        palette(unmul(ring_icon(draw, c1, c2)), os.path.join(out, 'icon_%s.png' % name), 256, .8)

def shapes(out):
    for k in SCREENS: SCALE[0] = k; plates(out); pills(out)
    SCALE[0] = 1.0

def backdrop(out):
    stage.R, stage.CX, stage.CY = R0, 960, 541
    im = (stage.build()[..., ::-1] * 255 + .5).astype(np.uint8)
    for w, h, how, q in ((1280, 720, cv2.INTER_AREA, 90), (1920, 1080, None, 90), (2560, 1440, cv2.INTER_LANCZOS4, 86)):
        x = im if how is None else cv2.resize(im, (w, h), interpolation=how)
        cv2.imwrite(os.path.join(out, 'stage_%d.jpg' % w), x, [cv2.IMWRITE_JPEG_QUALITY, q, cv2.IMWRITE_JPEG_OPTIMIZE, 1, cv2.IMWRITE_JPEG_SAMPLING_FACTOR, 0x111111])

if __name__ == '__main__':
    out = sys.argv[1]; what = sys.argv[2:] or ['balls', 'shapes', 'icons', 'backdrop']; os.makedirs(out, exist_ok=True)
    for w in what: globals()[w](out)
    tot = 0
    for r_, _, fs in os.walk(out):
        k = sum(os.path.getsize(os.path.join(r_, f)) for f in fs); tot += k
        print('%-60s %3d files %6d KB' % (r_, len(fs), k // 1024))
    print('total %d KB' % (tot // 1024))
