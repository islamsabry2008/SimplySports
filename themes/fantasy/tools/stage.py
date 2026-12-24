# Backdrop of the Fantasy theme: twilight stadium, floodlights, pitch, depth rings, glass panels.
import numpy as np, cv2, math, cairocffi as cairo
W, H = 1920, 1080
CX, CY, R = 960, 536, 440            # the ball (design px)
rng = np.random.RandomState(26)

def layer(draw, w=W, h=H):
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h); c = cairo.Context(s); draw(c)
    a = np.frombuffer(s.get_data(), np.uint8).reshape(h, w, 4).astype(np.float32) / 255.
    return a[..., 2::-1].copy(), a[..., 3:].copy()          # premultiplied rgb, alpha

def over(dst, lay, k=1.0):
    rgb, a = lay; dst *= 1 - a * k; dst += rgb * k

def blur(img, sig):
    f = 1
    while sig / f > 6 and f < 8: f *= 2
    if f > 1:
        small = cv2.resize(img, (img.shape[1] // f, img.shape[0] // f), interpolation=cv2.INTER_AREA)
        small = cv2.GaussianBlur(small, (0, 0), sig / f)
        out = cv2.resize(small, (img.shape[1], img.shape[0]), interpolation=cv2.INTER_CUBIC)
    else:
        out = cv2.GaussianBlur(img, (0, 0), sig)
    return out if out.ndim == img.ndim else out[..., None]

def add(dst, rgb, k=1.0): dst += rgb * k
def screen(dst, rgb, k=1.0): dst[:] = 1 - (1 - np.clip(dst, 0, 1)) * (1 - np.clip(rgb * k, 0, 1))
def hexc(h): return tuple(int(h[i:i + 2], 16) / 255. for i in (1, 3, 5))
yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)

def gradient(stops):
    ys = np.array([s[0] for s in stops], np.float32); cols = np.array([hexc(s[1]) for s in stops], np.float32)
    return np.stack([np.interp(yy[:, 0], ys, cols[:, i]) for i in range(3)], -1)[:, None, :].repeat(W, 1).astype(np.float32)

def cut_panel(c, x, y, w, h, k):
    """hexagon-inspired panel: every corner cut"""
    c.move_to(x + k, y); c.line_to(x + w - k, y); c.line_to(x + w, y + k * 1.15); c.line_to(x + w, y + h - k * 1.15)
    c.line_to(x + w - k, y + h); c.line_to(x + k, y + h); c.line_to(x, y + h - k * 1.15); c.line_to(x, y + k * 1.15); c.close_path()

def build(panels=True):
    HZ = 640                                    # horizon / stand foot
    img = gradient([(0, '#04060F'), (150, '#070B1E'), (330, '#111338'), (470, '#241B55'), (560, '#4A2A6B'), (640, '#7A3B6E'), (641, '#06181F'), (1080, '#071F24')])
    # soft dusk clouds
    n = np.zeros((H, W), np.float32)
    for o, amp in ((5, .5), (9, .3), (18, .2)):
        t = rng.rand(o, o * 3).astype(np.float32); n += amp * cv2.resize(t, (W, H), interpolation=cv2.INTER_CUBIC)
    n = np.clip((n - .45) * 2.2, 0, 1) * np.clip((HZ - yy) / 420, 0, 1) * np.clip(yy / 260, 0, 1)
    img += n[..., None] * np.array(hexc('#5B3A8C'), np.float32) * .16
    # stars
    st = np.zeros((H, W, 3), np.float32)
    for _ in range(170):
        x, y = rng.randint(0, W), int(abs(rng.normal(0, 120))); b = rng.uniform(.2, .9)
        if y < 420: st[y, x] = np.array([.8, .88, 1.]) * b
    img += st * .8 + blur(st, 1.1) * 1.4
    # --- far stand: a dark bowl with crowd lights
    def bowl_y(x): return 452 + 74 * math.cos((x - CX) / W * math.pi * 1.02) ** 2 * 1.0
    def stand(c):
        c.move_to(0, HZ + 30); c.line_to(0, 372)
        for x in range(0, W + 1, 24):
            t = (x - CX) / float(CX); c.line_to(x, 520 - 150 * t * t)
        c.line_to(W, HZ + 30); c.close_path(); c.set_source_rgba(.022, .030, .075, 1); c.fill()
    over(img, layer(stand))
    crowd = np.zeros((H, W, 3), np.float32)
    pal = np.array([hexc(h) for h in ('#7FB4FF', '#B78CFF', '#FFD9A0', '#FF8FB5', '#8CF0FF', '#FFFFFF')], np.float32)
    for _ in range(9000):
        x = rng.randint(0, W); t = (x - CX) / float(CX); top = 520 - 150 * t * t + 16
        d = rng.rand() ** .8; y = int(top + d * (HZ + 6 - top))
        crowd[min(H - 1, y), x] += pal[rng.randint(0, 6)] * rng.uniform(.10, .55)
    img += crowd * .55 + blur(crowd, 1.3) * 1.9 + blur(crowd, 5) * 2.2
    # tiers and the roof edge light
    def tiers(c):
        for k, (dy, al) in enumerate(((0, .85), (36, .16), (74, .12), (112, .10))):
            c.new_path()
            for x in range(-24, W + 25, 24):
                t = (x - CX) / float(CX); yv = 520 - 150 * t * t + dy * (1 + .25 * t * t)
                (c.line_to if x > -24 else c.move_to)(x, yv)
            c.set_line_width(3 if k == 0 else 2); c.set_source_rgba(.42, .60, 1, al * .55); c.stroke()
    rgb, a = layer(tiers); add(img, blur(rgb, 9) * 2.0); add(img, rgb * .7)
    # LED perimeter boards
    def led(c):
        for i in range(48):
            x = i * 40; col = ((.16, .72, 1), (.52, .30, 1), (.95, .26, .62))[i % 3]
            c.set_source_rgba(col[0], col[1], col[2], .34 if i % 2 else .24); c.rectangle(x, HZ + 1, 39, 8); c.fill()
    rgb, a = layer(led); img[HZ - 4:HZ + 14] *= .25; add(img, blur(rgb, 2.2) * .45); add(img, blur(rgb, 12) * .9)
    # --- pitch: mown stripes in perspective, centre circle, halfway line
    v = np.clip((yy - HZ - 12) / (H - HZ - 12), 1e-4, 1)
    depth = 1 / (v * 3.2 + .16)                      # distance along the pitch
    lat = (xx - CX) * depth / 520.
    stripe = .5 + .5 * np.tanh(9 * np.sin(depth * 2.55 + .5))
    grass = np.stack([.010 + .012 * stripe, .085 + .055 * stripe, .080 + .040 * stripe], -1) * (.45 + .85 * v[..., None])
    noise = cv2.GaussianBlur(rng.rand(H, W).astype(np.float32), (0, 0), .8) - .5
    grass += noise[..., None] * .035 * v[..., None]
    m = (yy > HZ + 11)[..., None]
    fade = np.exp(-(lat / 2.4) ** 2)[..., None]
    img = np.where(m, grass * (.35 + .65 * fade), img)
    def lines(c):
        c.set_line_width(5); c.set_source_rgba(.78, .92, 1, .34)
        c.save(); c.translate(CX, 1000); c.scale(1, .205); c.arc(0, 0, 640, 0, 2 * math.pi); c.restore(); c.stroke()
        c.set_line_width(4); c.move_to(-20, 1000); c.line_to(W + 20, 1000); c.stroke()
    rgb, a = layer(lines); rgb *= m; add(img, rgb * .55); add(img, blur(rgb, 6) * .8)
    # floodlight pools on the grass
    for px in (520, 1400): 
        d2 = ((xx - px) / 520.) ** 2 + ((yy - 860) / 150.) ** 2
        img += (np.exp(-d2) * m[..., 0])[..., None] * np.array([.05, .13, .16], np.float32)
    # --- floodlight clusters with beams
    beam = np.zeros((H, W, 3), np.float32); lamps = np.zeros((H, W, 3), np.float32)
    for side in (-1, 1):
        lx, ly = CX + side * 398, 166
        for tx, wdt, k in ((CX - side * 60, 330, .30), (CX + side * 420, 260, .26), (CX + side * 760, 240, .15)):
            def cone(c, tx=tx, wdt=wdt):
                g = cairo.LinearGradient(lx, ly, tx, 930); g.add_color_stop_rgba(0, .72, .86, 1, .85); g.add_color_stop_rgba(.35, .5, .66, 1, .28); g.add_color_stop_rgba(1, .4, .5, 1, 0)
                c.move_to(lx - 8, ly); c.line_to(lx + 8, ly); c.line_to(tx + wdt, 960); c.line_to(tx - wdt, 960); c.close_path(); c.set_source(g); c.fill()
            beam += layer(cone)[0] * k
        def mast(c):
            c.set_source_rgba(.02, .03, .07, 1); c.rectangle(lx - 5, ly, 10, 330); c.fill()
            c.set_source_rgba(.03, .045, .10, 1); c.rectangle(lx - 50, ly - 30, 100, 60); c.fill()
        over(img, layer(mast))
        def bulbs(c):
            for r_ in range(3):
                for q in range(5):
                    c.arc(lx - 38 + q * 19, ly - 18 + r_ * 18, 6.4, 0, 2 * math.pi); c.set_source_rgba(.93, .97, 1, 1); c.fill()
        lamps += layer(bulbs)[0]
    img += blur(beam, 16) * .62
    img += lamps * .9 + blur(lamps, 7) * 1.5 + blur(lamps, 30) * 3.0 * np.array([.62, .80, 1.], np.float32) + blur(lamps, 105) * 6.5 * np.array([.42, .52, 1.], np.float32)
    # --- depth rings: hologram stage under the ball + thin orbit rings behind it
    def rings(c):
        for r_, w_, al, col in ((500, 3.4, .80, (.20, .84, 1)), (580, 2.2, .50, (.40, .55, 1)), (690, 1.8, .38, (.66, .38, 1)), (830, 1.4, .24, (.72, .36, 1))):
            c.save(); c.translate(CX, 962); c.scale(1, .155); c.arc(0, 0, r_, 0, 2 * math.pi); c.restore()
            c.set_line_width(w_); c.set_source_rgba(col[0], col[1], col[2], al); c.stroke()
        for r_, w_, al in ((R + 26, 2.2, .50), (R + 52, 1.4, .26), (R + 92, 1.2, .16)):
            c.arc(CX, CY, r_, 0, 2 * math.pi); c.set_line_width(w_); c.set_source_rgba(.42, .62, 1, al); c.stroke()
        for k in range(72):
            a_ = k * math.pi / 36; r1 = R + 34; r2 = R + (46 if k % 6 == 0 else 40)
            c.move_to(CX + r1 * math.cos(a_), CY + r1 * math.sin(a_)); c.line_to(CX + r2 * math.cos(a_), CY + r2 * math.sin(a_))
            c.set_line_width(2 if k % 6 == 0 else 1.2); c.set_source_rgba(.45, .80, 1, .55 if k % 6 == 0 else .26); c.stroke()
    rgb, a = layer(rings); add(img, blur(rgb, 14) * 1.0); add(img, blur(rgb, 4) * .6); add(img, rgb * .75)
    # glow of the ball itself, and the dark space behind it
    rr = np.sqrt((xx - CX) ** 2 + (yy - CY) ** 2)
    img += (np.exp(-np.maximum(rr - R, 0) / 34.))[..., None] * np.array([.05, .13, .33], np.float32) * .62
    # vignette so the side panels read well
    vg = 1 - .52 * np.clip((np.abs(xx - CX) - 430) / 530, 0, 1) ** 1.2 - .20 * np.clip((yy - 860) / 220, 0, 1)
    img *= vg[..., None]
    # header / footer shades
    hd = np.clip(1 - (yy - 60) / 52, 0, 1)[..., None]; img = img * (1 - .80 * hd) + np.array(hexc('#060A1C'), np.float32) * .80 * hd
    ft = np.clip((yy - 972) / 40, 0, 1)[..., None]; img = img * (1 - .86 * ft) + np.array(hexc('#060A1C'), np.float32) * .86 * ft
    if panels: img = draw_marks(draw_panels(img))
    # fine dither against banding
    img += (rng.rand(H, W, 1).astype(np.float32) - .5) / 255. * 1.6
    return np.clip(img, 0, 1)

WINGS = ((36, 108, 470, 860), (1414, 108, 470, 860))
def draw_panels(img):
    # frosted glass: blurred scene + navy tint, neon edge, hexagon grid
    glass = blur(img, 22) * .42 + np.array(hexc('#0A1230'), np.float32) * .62
    mask = layer(lambda c: [(cut_panel(c, *w, 34), c.set_source_rgba(1, 1, 1, 1), c.fill()) for w in WINGS])[1]
    img = img * (1 - mask * .93) + glass * mask * .93
    def grid(c):
        s = 26.0; c.set_line_width(1.1); c.set_source_rgba(.45, .65, 1, .085)
        for wx, wy, ww, wh in WINGS:
            c.save(); cut_panel(c, wx, wy, ww, wh, 34); c.clip(); row = 0; y = wy - s
            while y < wy + wh + s:
                x = wx - s * 2 + (row % 2) * s * 1.5
                while x < wx + ww + s * 2:
                    for q in range(7):
                        a_ = q * math.pi / 3; (c.line_to if q else c.move_to)(x + s * math.cos(a_), y + s * math.sin(a_))
                    c.stroke(); x += s * 3
                y += s * .866; row += 1
            c.restore()
    rgb, a = layer(grid)
    fadeg = np.clip((yy - 420) / 500, 0, 1)[..., None]; add(img, rgb * (.35 + .9 * fadeg))
    def edge(c):
        for i, w in enumerate(WINGS):
            g = cairo.LinearGradient(w[0], w[1], w[0] + w[2], w[1] + w[3])
            a_, b_ = ((.18, .85, 1), (.44, .42, 1)) if i == 0 else ((.44, .42, 1), (.86, .30, .95))
            g.add_color_stop_rgba(0, *a_, .95); g.add_color_stop_rgba(.5, *b_, .30); g.add_color_stop_rgba(1, *b_, .85)
            cut_panel(c, w[0] + 1, w[1] + 1, w[2] - 2, w[3] - 2, 34); c.set_source(g); c.set_line_width(2.4); c.stroke()
        # header and footer hairlines
        for y in (92, 990):
            g = cairo.LinearGradient(0, 0, W, 0)
            for p, col, al in ((0, (.18, .85, 1), 0), (.22, (.18, .85, 1), .75), (.5, (.46, .44, 1), .95), (.78, (.86, .30, .95), .75), (1, (.86, .30, .95), 0)): g.add_color_stop_rgba(p, *col, al)
            c.rectangle(0, y, W, 2); c.set_source(g); c.fill()
    rgb, a = layer(edge); add(img, blur(rgb, 7) * 1.2); over(img, (rgb, a), .95)
    # soft light at the top of each panel, where the crest sits
    for i, w in enumerate(WINGS):
        px, py = w[0] + w[2] / 2., w[1] + 150
        g = np.exp(-(((xx - px) / 150.) ** 2 + ((yy - py) / 120.) ** 2))[..., None]
        img += g * mask * np.array([[.03, .13, .24], [.12, .06, .24]][i], np.float32) * .9
    return img

BADGE = (412, 20, 128, 30)                       # 'FANTASY' in the header (the text is a widget)
KEYS = ((74, '#FF3B5C'), (444, '#2FE08A'), (814, '#FFD23F'), (1184, '#3D8BFF'), (1554, '#C9D6FF'))
KEY_Y = 1035
def hexagon(c, x, y, r, turn=0.0):
    for q in range(6):
        a_ = turn + q * math.pi / 3; (c.line_to if q else c.move_to)(x + r * math.cos(a_), y + r * math.sin(a_))
    c.close_path()
def draw_marks(img):
    """Badge in the header, separators in the side panels, one hexagon per colour key."""
    def light(c):
        x, y, w, h = BADGE
        g = cairo.LinearGradient(x, 0, x + w, 0); g.add_color_stop_rgba(0, .10, .72, 1, 1); g.add_color_stop_rgba(1, .62, .28, 1, 1)
        cut_panel(c, x, y, w, h, 10); c.set_source(g); c.fill()
        for kx, col in KEYS:
            hexagon(c, kx, KEY_Y, 12.5, math.pi / 6); c.set_source_rgba(*hexc(col), 1); c.fill()
    rgb, a = layer(light); add(img, blur(rgb, 9) * .55); over(img, (rgb, a), .96)
    def fine(c):
        x, y, w, h = BADGE
        cut_panel(c, x + 1, y + 1, w - 2, h - 2, 9.4); c.set_line_width(1.4); c.set_source_rgba(1, 1, 1, .55); c.stroke()
        for kx, col in KEYS:                    # a small bevel, like the panels of the ball
            hexagon(c, kx, KEY_Y, 7.6, math.pi / 6); c.set_source_rgba(1, 1, 1, .20); c.fill()
            hexagon(c, kx, KEY_Y, 12.0, math.pi / 6); c.set_line_width(1.2); c.set_source_rgba(1, 1, 1, .45); c.stroke()
        for i, (wx, wy, ww, wh) in enumerate(WINGS):
            col = ((.25, .82, 1), (.72, .45, 1))[i]
            for yy_ in (858,):
                g = cairo.LinearGradient(wx + 24, 0, wx + ww - 24, 0)
                for p, al in ((0, 0), (.12, .42), (.88, .42), (1, 0)): g.add_color_stop_rgba(p, *col, al)
                c.rectangle(wx + 24, yy_, ww - 48, 1.6); c.set_source(g); c.fill()
    over(img, layer(fine))
    return img

if __name__ == '__main__':
    import time; t = time.time(); im = build(); print('stage %.1fs' % (time.time() - t))
    cv2.imwrite('../out/stage.png', (im[..., ::-1] * 255 + .5).astype(np.uint8), [cv2.IMWRITE_PNG_COMPRESSION, 1])
