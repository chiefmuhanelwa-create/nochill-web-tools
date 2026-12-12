"""True vertical at the action zone, from vertical structures in the frame.

Floodlight poles, goalposts and fence posts are vertical in the world. In the photo they lean towards a
vertical vanishing point when the camera is tilted; the direction from the action zone to that point is
'up' for gravity. With no usable structures the screen vertical is kept.
"""
import math
import cv2
import numpy as np
from .config import W, H


def _segments(img, max_tilt=20):
    g = cv2.cvtColor(cv2.resize(img, (W // 3, H // 3), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY)
    e = cv2.Canny(cv2.GaussianBlur(g, (3, 3), 0), 60, 160)
    ls = cv2.HoughLinesP(e, 1, np.pi / 720, threshold=60, minLineLength=H // 3 // 8, maxLineGap=6)
    out = []
    for x1, y1, x2, y2 in (ls.reshape(-1, 4) if ls is not None else []):
        x1, y1, x2, y2 = x1 * 3, y1 * 3, x2 * 3, y2 * 3
        ang = math.degrees(math.atan2(x2 - x1, y2 - y1))
        ang = (ang + 90) % 180 - 90
        if abs(ang) <= max_tilt and math.hypot(x2 - x1, y2 - y1) > H / 10:
            out.append((float(x1), float(y1), float(x2), float(y2)))
    return out


def vanishing_point(segs, iters=400, tol_deg=1.0, seed=0):
    """RANSAC: the point most segments' extensions pass near (within tol_deg). None if fewer than 3 agree."""
    if len(segs) < 2:
        return None, 0
    rng = np.random.default_rng(seed)
    L = [np.cross([x1, y1, 1.0], [x2, y2, 1.0]) for x1, y1, x2, y2 in segs]
    best, inl = None, []
    for _ in range(iters if len(segs) > 2 else 1):
        i, j = rng.choice(len(segs), 2, replace=False) if len(segs) > 2 else (0, 1)
        v = np.cross(L[i], L[j])
        ins = []
        for k, (x1, y1, x2, y2) in enumerate(segs):
            mx, my = (x1 + x2) / 2, (y1 + y2) / 2
            d1 = np.array([x2 - x1, y2 - y1])
            d2 = np.array([v[0] - mx * v[2], v[1] - my * v[2]])
            c = abs(d1 @ d2) / (np.linalg.norm(d1) * np.linalg.norm(d2) + 1e-12)
            if math.degrees(math.acos(min(1.0, c))) < tol_deg:
                ins.append(k)
        if len(ins) > len(inl):
            best, inl = v, ins
    return best, len(inl)


def up_vector(at, vp):
    """Unit vector pointing 'up' (towards smaller Y in screen terms) along true vertical at point `at`."""
    if vp is None:
        return (0.0, -1.0)
    if abs(vp[2]) < 1e-9:
        d = np.array([vp[0], vp[1]], float)
    else:
        d = np.array([vp[0] / vp[2] - at[0], vp[1] / vp[2] - at[1]])
    d /= np.linalg.norm(d) or 1
    return (float(d[0]), float(d[1])) if d[1] < 0 else (float(-d[0]), float(-d[1]))


def calibrate(img, at, manual=None):
    """`manual`: two lines [[x1,y1,x2,y2],[...]] in grid px that the user marks as vertical; they override."""
    if manual and len(manual) >= 2:
        segs, src = [tuple(map(float, l)) for l in manual[:2]], 'manual'
        vp, n = vanishing_point(segs, iters=1)
        n = 2
    else:
        segs, src = _segments(img), 'auto'
        vp, n = vanishing_point(segs)
        # Comp 17 showed 3 chance-aligned tree edges claiming a 16 degree tilt; 4 agreeing structures is the floor.
        if n < 4:
            vp, src = None, 'screen (too few vertical structures)'
    u = up_vector(at, vp)
    tilt = math.degrees(math.atan2(u[0], -u[1]))
    return {'up': [round(u[0], 4), round(u[1], 4)], 'horiz': [round(-u[1], 4), round(u[0], 4)],
            'tilt_deg': round(tilt, 2), 'source': src, 'segments_used': int(n),
            'vp': None if vp is None or abs(vp[2]) < 1e-9 else [round(float(vp[0] / vp[2])), round(float(vp[1] / vp[2]))]}
