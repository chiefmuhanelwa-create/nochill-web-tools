"""Self-supervised data from real football photos: find the real ball, erase it, keep its true centre as the label.

  python -m src.pretrain_synthetic --src data/pretrain_raw     (any .jpg/.png action photos you have rights to use)
  python -m src.train --with-synthetic                         (adds them as extra training rows)

The engine has no deep backbone to pre-train (no pretrained weights can be downloaded here, and 28 rounds
can't train one), so these rows teach the offset regressor and heatmap weights where real balls sit
relative to players' heads and gaze. They are never used as test rounds.
"""
import argparse, glob, json, math, os
import cv2
import numpy as np
from .config import DATA, W, H
from .vision_features import extract, GRID

OUT = os.path.join(DATA, 'pretrain_synthetic')


def find_ball(img, players):
    """The strongest ball-sized circle near or above the players' heads, not on a head; None if there is none."""
    k = img.shape[1] / W
    bp = [p['body_px'] for p in players]
    if not bp:
        return None
    r_exp = np.median(bp) * 0.22 / 1.80 / 2 * k
    g = cv2.medianBlur(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY), 5)
    c = cv2.HoughCircles(g, cv2.HOUGH_GRADIENT, dp=1.2, minDist=r_exp * 4, param1=120, param2=30,
                         minRadius=int(r_exp * .6), maxRadius=int(r_exp * 1.6) + 1)
    if c is None:
        return None
    top = min(p['head'][1] for p in players) * k
    heads = [(p['head'][0] * k, p['head'][1] * k) for p in players]
    # Heads are round too; drop circles sitting on a detected head, then keep the strongest vote above head level.
    cand = [(x, y, r) for x, y, r in c[0] if y < top + r_exp * 2 and min(math.dist((x, y), h) for h in heads) > 1.5 * r_exp]
    if not cand:
        return None
    x, y, r = cand[0]
    return float(x), float(y), float(r)


def erase(img, x, y, r):
    mask = np.zeros(img.shape[:2], np.uint8)
    cv2.circle(mask, (int(x), int(y)), int(r * 1.25), 255, -1)
    return cv2.inpaint(img, mask, 7, cv2.INPAINT_TELEA)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--src', default=os.path.join(DATA, 'pretrain_raw'))
    a = ap.parse_args()
    os.makedirs(OUT, exist_ok=True)
    labels, skipped = [], 0
    for i, f in enumerate(sorted(glob.glob(os.path.join(a.src, '*')))):
        img = cv2.imread(f)
        if img is None:
            continue
        feats, _ = extract(img)
        ball = find_ball(img, [dict(p, body_px=p['body_px']) for p in feats['players']])
        if ball is None or not feats['players']:
            skipped += 1
            continue
        x, y, r = ball
        clean = erase(img, x, y, r)
        name = f'synthetic_{i:05d}.jpg'
        cv2.imwrite(os.path.join(OUT, name), clean)
        k = W / img.shape[1]
        labels.append({'image': os.path.relpath(os.path.join(OUT, name), os.path.dirname(DATA)),
                       'ball_x': x * k, 'ball_y': y * H / img.shape[0], 'source': os.path.basename(f)})
    json.dump(labels, open(os.path.join(OUT, 'labels.json'), 'w'), indent=1)
    print(f'{len(labels)} photos labelled and erased, {skipped} skipped (no clear ball) -> {OUT}/labels.json')


if __name__ == '__main__':
    main()
