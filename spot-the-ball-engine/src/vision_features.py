"""Find the players, read their bodies and faces, and build the spatial maps the model uses.

Everything is returned on Dream Drive's 4416 x 3336 grid, whatever size the photo is.
"""
import json, math, os
import cv2
import numpy as np
import mediapipe as mp
from mediapipe.tasks import python as mpt
from mediapipe.tasks.python import vision
from .config import W, H, FEAT, model_path

GRID = 32                        # map cell in native pixels: 138 x 104 cells
GW, GH = W // GRID, math.ceil(H / GRID)
BALL_M, PERSON_M, HEAD_M = 0.22, 1.80, 0.23   # size-5 ball, adult height, head height (metres)
_pose = _face = None


def _models():
    global _pose, _face
    if _pose is None:
        _pose = vision.PoseLandmarker.create_from_options(vision.PoseLandmarkerOptions(
            base_options=mpt.BaseOptions(model_asset_path=model_path('pose')), num_poses=4,
            min_pose_detection_confidence=0.3, min_pose_presence_confidence=0.3))
        _face = vision.FaceLandmarker.create_from_options(vision.FaceLandmarkerOptions(
            base_options=mpt.BaseOptions(model_asset_path=model_path('face')), num_faces=4,
            min_face_detection_confidence=0.2, output_facial_transformation_matrixes=True))
    return _pose, _face


def _rgb(a):
    return mp.Image(image_format=mp.ImageFormat.SRGB, data=np.ascontiguousarray(cv2.cvtColor(a, cv2.COLOR_BGR2RGB)))


def load(path_or_bytes):
    if isinstance(path_or_bytes, (bytes, bytearray)):
        return cv2.imdecode(np.frombuffer(path_or_bytes, np.uint8), cv2.IMREAD_COLOR)
    return cv2.imread(path_or_bytes)


def _views(img):
    """Whole frame plus overlapping crops, because players that fill the frame or sit at its edge get missed whole."""
    h, w = img.shape[:2]
    yield 0, 0, img
    for fx0, fx1 in ((0, .6), (.4, 1), (.2, .8)):
        for fy0, fy1 in ((0, 1), (0, .75)):
            yield int(fx0 * w), int(fy0 * h), img[int(fy0 * h):int(fy1 * h), int(fx0 * w):int(fx1 * w)]


def _face_scan(img, players):
    """Upscaled tiles catch a small or half-hidden face the whole-frame pass misses. A face counts only if two
    overlapping tiles both find it, and only at the height of the players already found (shirts read as faces)."""
    _, face = _models()
    h, w = img.shape[:2]
    t = max(64, w // 6)
    hits = []
    for y0 in range(int(h * .3), h - t // 2, t // 2):
        for x0 in range(0, w - t // 2, t // 2):
            v = img[y0:y0 + t, x0:x0 + t]
            if min(v.shape[:2]) < 32:
                continue
            for f in face.detect(_rgb(cv2.resize(v, (640, 640), interpolation=cv2.INTER_CUBIC))).face_landmarks:
                ex = (f[33].x + f[263].x) / 2 * v.shape[1] + x0
                ey = (f[33].y + f[263].y) / 2 * v.shape[0] + y0
                hits.append((ex * W / w, ey * H / h))
    known = [p['head'] for p in players]
    size = float(np.median([p['size'] for p in players])) if players else 300.0
    ref_y = float(np.median([k[1] for k in known])) if known else None
    out = []
    for hx, hy in hits:
        near = [q for q in hits if math.dist(q, (hx, hy)) < 80]
        if len(near) < 2 or any(math.dist(k, (hx, hy)) < 0.5 * size for k in known + [o['head'] for o in out]):
            continue
        # Contesting players' heads sit within a few hundred px of each other; torsos and bystanders don't.
        if known and (abs(hy - ref_y) > 250 or min(abs(hx - k[0]) for k in known) > 1000):
            continue
        cx, cy = float(np.mean([q[0] for q in near])), float(np.mean([q[1] for q in near]))
        out.append({'head': (cx, cy), 'kp': None, 'vis': None, 'size': size, 'src': 'face'})
    return out


def remove_reveal_marks(img):
    """Result-page images carry the judges' green cross. Any model that can see it is reading the answer,
    so the cross and its dark outline are painted out before a past image is analysed."""
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    green = cv2.inRange(hsv, (45, 150, 150), (75, 255, 255))
    if green.sum() == 0:
        return img, 0
    n, lab, stats, _ = cv2.connectedComponentsWithStats(green)
    mask = np.zeros_like(green)
    for i in range(1, n):
        x, y, w, h, area = stats[i]
        # The cross: a compact, thin, saturated-green shape. Grass and kit are big or irregular blobs.
        if 20 <= area and max(w, h) < img.shape[1] * 0.12 and area < 0.45 * w * h:
            mask[lab == i] = 255
        else:
            continue
        # The dark outline is about as wide as the green arm itself; take everything within that band.
        arm = max(2.0, area / (w + h))
        dist = cv2.distanceTransform(255 - (lab == i).astype(np.uint8) * 255, cv2.DIST_L2, 3)
        mask[dist <= arm * 1.4 + 2] = 255
    if mask.sum() == 0:
        return img, 0
    out = cv2.inpaint(img, mask, 7, cv2.INPAINT_TELEA).astype(np.float32)
    # Inpainting is smooth, and smoothness is what the forensic layer hunts for. Give the patch the grain of
    # the pixels around it so the paint-over can't become a fresh clue to the answer.
    ring = cv2.dilate(mask, np.ones((15, 15), np.uint8)) & ~mask
    hp = img.astype(np.float32) - cv2.GaussianBlur(img, (0, 0), 1).astype(np.float32)
    sd = hp[ring > 0].std(0) if (ring > 0).any() else np.zeros(3)
    rng = np.random.default_rng(0)
    noise = cv2.GaussianBlur(rng.normal(0, 1, out.shape).astype(np.float32), (0, 0), 0.6) * sd * 1.6
    out[mask > 0] += noise[mask > 0]
    return np.clip(out, 0, 255).astype(np.uint8), int((mask > 0).sum())


def detect_players(img):
    pose, face = _models()
    h, w = img.shape[:2]
    sx, sy = W / w, H / h
    found = []
    for ox, oy, v in _views(img):
        # Phone screenshots are small; upscaling the crop gives the detectors enough face to work with.
        s = 1400 / v.shape[1]
        small = cv2.resize(v, None, fx=s, fy=s, interpolation=cv2.INTER_AREA if s < 1 else cv2.INTER_CUBIC)
        vh, vw = v.shape[:2]
        to = lambda lm: ((ox + lm.x * vw) * sx, (oy + lm.y * vh) * sy)
        for p in pose.detect(_rgb(small)).pose_landmarks:
            pts = [to(l) for l in p]
            vis = [getattr(l, 'visibility', 1.0) or 0 for l in p]
            if vis[2] < .3 and vis[5] < .3:
                continue
            eye = ((pts[2][0] + pts[5][0]) / 2, (pts[2][1] + pts[5][1]) / 2)
            sh = math.dist(pts[11], pts[12])
            found.append({'head': eye, 'kp': pts, 'vis': vis, 'size': max(sh * 1.3, math.dist(pts[0], eye) * 6), 'src': 'pose'})
        for f in face.detect(_rgb(small)).face_landmarks:
            pts = [to(l) for l in f]
            ys = [p[1] for p in pts]; xs = [p[0] for p in pts]
            eye = ((pts[33][0] + pts[263][0]) / 2, (pts[33][1] + pts[263][1]) / 2)
            found.append({'head': eye, 'kp': None, 'vis': None, 'size': (max(ys) - min(ys)) * 1.6, 'src': 'face'})
    # One player can be found in several views: keep the pose version, merged by head distance.
    found.sort(key=lambda p: (p['src'] != 'pose', -p['size']))
    players = []
    for p in found:
        if any(math.dist(p['head'], q['head']) < 0.5 * min(p['size'], q['size']) for q in players):
            continue
        players.append(p)
    players += _face_scan(img, players)
    if not players:
        return []
    big = max(p['size'] for p in players)
    # Crowd and background faces are small; the contest is fought by the biggest figures in the frame.
    players = [p for p in players if p['size'] > 0.35 * big]
    # In every Dream Drive frame so far the players' heads sit in the lower 60%; a 'head' in the sky is a false find.
    players = [p for p in players if p['head'][1] > 0.4 * H]
    players.sort(key=lambda p: -p['size'])
    return sorted(players[:3], key=lambda p: p['head'][0])


def read_gaze(img, head):
    """Head direction with the same crops the board and study use, so leans match the trained ones."""
    _, face = _models()
    k = img.shape[1] / W
    for half, oy in ((320, 0), (240, 0), (160, 0), (160, -60), (120, 0)):
        cx, cy, hh = head[0] * k, (head[1] + oy) * k, half * k
        x0, y0 = int(cx - hh), int(cy - hh)
        crop = img[max(0, y0):int(cy + hh), max(0, x0):int(cx + hh)]
        if crop.size == 0 or min(crop.shape[:2]) < 8:
            continue
        crop = cv2.resize(crop, (640, 640))
        for flip in (False, True):
            c2 = cv2.flip(crop, 1) if flip else crop
            r = face.detect(_rgb(c2))
            if r.face_landmarks and r.facial_transformation_matrixes:
                M = np.array(r.facial_transformation_matrixes[0])
                f = M[:3, :3] @ np.array([0, 0, 1.0])
                dx, dy = f[0], -f[1]
                if flip:
                    dx = -dx
                return float(dx), float(dy), float(math.degrees(math.atan2(f[1], f[2])))
    return None


def body_metrics(p):
    """Lean, arm raise and a scale estimate from the pose skeleton; None where the skeleton wasn't found."""
    if not p['kp']:
        return {'lean_deg': None, 'arm_raise': None, 'body_px': p['size'] * 3.2}
    k = p['kp']
    sh = ((k[11][0] + k[12][0]) / 2, (k[11][1] + k[12][1]) / 2)
    hip = ((k[23][0] + k[24][0]) / 2, (k[23][1] + k[24][1]) / 2)
    torso = math.dist(sh, hip) or 1
    lean = math.degrees(math.atan2(sh[0] - hip[0], hip[1] - sh[1]))
    # Wrists above the shoulders mean the arms are up for balance or leverage in the jump.
    raise_ = max((sh[1] - k[i][1]) / torso for i in (15, 16))
    return {'lean_deg': round(lean, 1), 'arm_raise': round(raise_, 2), 'body_px': torso * 3.1}


def gaze_map(players):
    """Sum of soft sight-line tubes; where they overlap is where the players' looks converge."""
    gx = (np.arange(GW) + .5) * GRID; gy = (np.arange(GH) + .5) * GRID
    X, Y = np.meshgrid(gx, gy)
    m = np.zeros_like(X)
    for p in players:
        g = p.get('gaze')
        if not g:
            continue
        dx, dy = g[0], g[1]
        n = math.hypot(dx, dy) or 1
        ux, uy = dx / n, dy / n
        rx, ry = X - p['head'][0], Y - p['head'][1]
        along = rx * ux + ry * uy
        across = np.abs(rx * uy - ry * ux)
        width = 60 + 0.25 * np.clip(along, 0, None)
        # Fades with distance: a look matters most near the head, and one lone ray must not peak at the frame's edge.
        m += np.where(along > 0, np.exp(-0.5 * (across / width) ** 2) * np.exp(-along / 1500), 0) * (0.5 + abs(uy))
    return m / m.max() if m.max() > 0 else m


def residual_map(img):
    """Local high-pass energy. Retouching where a ball was removed smooths noise, so a low patch can mark it.
    Kept as a feature; on comps 1-28 alone it never located the judges' spot."""
    g = cv2.cvtColor(cv2.resize(img, (W // 4, H // 4), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY).astype(np.float32)
    hp = g - cv2.GaussianBlur(g, (0, 0), 2)
    e = cv2.resize(cv2.GaussianBlur(hp * hp, (0, 0), 6), (GW, GH), interpolation=cv2.INTER_AREA)
    e = np.log1p(e)
    return (e - e.min()) / (np.ptp(e) or 1)


def _unit(m):
    return (m - m.min()) / (np.ptp(m) or 1)


def forensic_map(img):
    """Three retouch signals on one grid: high-pass energy, error level analysis and local noise variance.
    An erased ball leaves a patch that is smoother (low energy, low noise) and recompresses differently (ELA)."""
    small = cv2.resize(img, (W // 4, H // 4), interpolation=cv2.INTER_AREA)
    g = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY).astype(np.float32)
    ok, enc = cv2.imencode('.jpg', small, [cv2.IMWRITE_JPEG_QUALITY, 90])
    ela = np.abs(small.astype(np.float32) - cv2.imdecode(enc, cv2.IMREAD_COLOR).astype(np.float32)).mean(2)
    fine = g - cv2.GaussianBlur(g, (0, 0), 1)
    noise = cv2.GaussianBlur(fine * fine, (0, 0), 4)
    pool = lambda m: cv2.resize(cv2.GaussianBlur(m, (0, 0), 3), (GW, GH), interpolation=cv2.INTER_AREA)
    smooth = 1 - _unit(np.log1p(pool(noise)))
    return _unit(0.4 * smooth + 0.3 * _unit(pool(ela)) + 0.3 * (1 - residual_map(img)))


def extract(img):
    players = detect_players(img)
    for p in players:
        p['gaze'] = read_gaze(img, p['head'])
        p.update(body_metrics(p))
    out = {'players': [{'head': [round(v, 1) for v in p['head']], 'src': p['src'], 'size': round(p['size'], 1),
                        'gaze': p['gaze'], 'lean_deg': p['lean_deg'], 'arm_raise': p['arm_raise'],
                        'body_px': round(p['body_px'], 1),
                        'kp': [[round(a, 1), round(b, 1)] for a, b in p['kp']] if p['kp'] else None} for p in players],
           'image_width': int(img.shape[1])}
    bp = [p['body_px'] for p in players]
    # A size-5 ball is 22 cm across; scale it by the players' body size in the photo.
    out['ball_radius_px'] = round(float(np.median(bp)) * BALL_M / PERSON_M / 2, 1) if bp else None
    maps = {'gaze': gaze_map(players), 'residual': forensic_map(img)}
    return out, maps


def features_for(comp, image_path, refresh=False):
    os.makedirs(FEAT, exist_ok=True)
    j, z = os.path.join(FEAT, f'comp_{comp:02d}.json'), os.path.join(FEAT, f'comp_{comp:02d}.npz')
    if not refresh and os.path.exists(j) and os.path.exists(z):
        d = np.load(z)
        return json.load(open(j)), {k: d[k] for k in d.files}
    img, _ = remove_reveal_marks(load(image_path))
    out, maps = extract(img)
    json.dump(out, open(j, 'w'))
    np.savez_compressed(z, **maps)
    return out, maps


if __name__ == '__main__':
    import sys
    from .ingest_and_mine import load_master
    from .config import ROOT
    for r in load_master()['comps']:
        f, _ = features_for(r['comp'], os.path.join(ROOT, r['image']), refresh='--refresh' in sys.argv)
        heads = [(round(p['head'][0]), round(p['head'][1]), 'gaze' if p['gaze'] else '-') for p in f['players']]
        print(r['comp'], heads, 'hand:', r['hand_marked_eyes'])
