# Geometry shared by the asset generator and the tests: the football as a truncated icosahedron.
import numpy as np, ctypes, math, os, subprocess
HERE = os.path.dirname(os.path.abspath(__file__))
_so = os.path.join(HERE, 'ball.so'); _c = os.path.join(HERE, 'ball.c')
if not os.path.exists(_so) or os.path.getmtime(_so) < os.path.getmtime(_c):
    subprocess.check_call(['gcc', '-O3', '-march=native', '-ffast-math', '-fopenmp', '-shared', '-fPIC', '-o', _so, _c, '-lm'])
lib = ctypes.CDLL(_so)
PHI = (1 + 5 ** .5) / 2
H6, H5 = 2.26728394, 2.32743843            # face distances of the solid (edge = 1)
def _faces():
    ico = []
    for a in (-1, 1):
        for b in (-PHI, PHI): ico += [(0, a, b), (a, b, 0), (b, 0, a)]
    P = np.array(ico, float); P /= np.linalg.norm(P, axis=1)[:, None]; hx = []
    for i in range(12):
        for j in range(i + 1, 12):
            for k in range(j + 1, 12):
                if min(P[i] @ P[j], P[j] @ P[k], P[i] @ P[k]) > .4: v = P[i] + P[j] + P[k]; hx.append(v / np.linalg.norm(v))
    return P, np.array(hx)
PENT, HEX = _faces()
STEP = math.acos(5 ** .5 / 3)               # 41.81 deg: a hexagon to the hexagon across the shared seam
LONG = math.pi - STEP                       # 138.19 deg: the other way round the same great circle
CAM = 4.2                                   # camera distance in ball radii
def rot(axis, ang):
    a = np.array(axis, float); a /= np.linalg.norm(a); K = np.array([[0, -a[2], a[1]], [a[2], 0, -a[0]], [-a[1], a[0], 0]])
    return np.eye(3) + math.sin(ang) * K + (1 - math.cos(ang)) * K @ K
def roll(deg, ang):
    """Rotation that brings the panel lying at screen angle deg to the front."""
    d = math.radians(deg); return rot((math.sin(d), -math.cos(d), 0), ang)
def rest(kind):
    """ball -> view rotation with hexagon 0 in front: 'U' = black pentagon below it, 'D' = above it."""
    z = HEX[0]; p = PENT[np.argmax(PENT @ z)]; y = p - (p @ z) * z; y /= np.linalg.norm(y)
    if kind == 'U': y = -y
    return np.array([np.cross(y, z), y, z])
FOC = math.sqrt(CAM * CAM - 1)
def project(v): k = FOC / (CAM - v[2]); return v[0] * k, v[1] * k          # silhouette radius = 1
_arr = np.zeros((32, 4), np.float32); _arr[:12, :3] = PENT; _arr[:12, 3] = H5; _arr[12:, :3] = HEX; _arr[12:, 3] = H6
lib.set_faces(_arr.ctypes.data_as(ctypes.c_void_p), 32)
def render(size, R, B, style=0, glow=1.0, bevel=.35, ss=3):
    out = np.zeros((size, size, 4), np.float32); M = np.ascontiguousarray(B.T, np.float32)
    par = np.array([CAM, style, glow, -1, bevel, R, size / 2., size / 2., 0], np.float32)
    lib.render(size, size, M.ctypes.data_as(ctypes.c_void_p), par.ctypes.data_as(ctypes.c_void_p), ss, out.ctypes.data_as(ctypes.c_void_p))
    return out
def hexagon_outline(center, B, n=14, scale=1.0):
    """Screen outline (radius units) of the hexagon panel whose centre is `center` (ball space)."""
    ps = PENT[np.argsort(-(PENT @ center))[:3]]; hs = [h for h in HEX if .70 < h @ center < .80]
    nb = [(p, H5) for p in ps] + [(h, H6) for h in hs]; v0 = B @ center
    def ang(f): w = B @ f[0] - (v0 @ (B @ f[0])) * v0; return w
    e1 = ang(nb[0]); e1 /= np.linalg.norm(e1); e2 = np.cross(v0, e1)
    nb.sort(key=lambda f: math.atan2(ang(f) @ e2, ang(f) @ e1))
    verts = []
    for i in range(6):                       # a vertex = where three face planes give the same value
        a, b = nb[i], nb[(i + 1) % 6]; m1 = center / H6 - a[0] / a[1]; m2 = center / H6 - b[0] / b[1]
        v = np.cross(m1, m2); v /= np.linalg.norm(v); verts.append(v if v @ center > 0 else -v)
    out = []
    for i in range(6):
        a, b = verts[i], verts[(i + 1) % 6]
        for k in range(n):
            t = k / float(n); v = a * (1 - t) + b * t; v = center + (v - center) * scale; v /= np.linalg.norm(v); out.append(project(B @ v))
    return out
if __name__ == '__main__':
    # every roll must land exactly on a rest view: the claim the whole theme rests on
    def same(A, B): return max(np.abs((HEX @ A.T)[:, None] - (HEX @ B.T)[None]).max(-1).min(1).max(), np.abs((PENT @ A.T)[:, None] - (PENT @ B.T)[None]).max(-1).min(1).max())
    U, D = rest('U'), rest('D')
    for n, deg, ang, a, b in (('U right', -30, STEP, U, D), ('U left', -150, STEP, U, D), ('U up', 90, STEP, U, D), ('U down', -90, LONG, U, D),
                              ('D right', 30, STEP, D, U), ('D left', 150, STEP, D, U), ('D down', -90, STEP, D, U), ('D up', 90, LONG, D, U)):
        print('%-8s %7.2f deg  mismatch with the rest view: %.1e' % (n, math.degrees(ang), same(roll(deg, ang) @ a, b)))
