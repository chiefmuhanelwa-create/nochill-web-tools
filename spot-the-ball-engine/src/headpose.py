"""Head pose from a native-resolution 512 x 512 crop around each head.

The whole-frame pass works on a 1400 px copy, where a zoomed-out player's eyes are a handful of pixels.
Here the crop is cut from the image as uploaded, at the grid scale (512 grid px square), so the face mesh
sees the most detail the photo has.
"""
import math
import cv2
import numpy as np
from .config import W
from .vision_features import _models, _rgb

CROP = 512
# Size-5 ball 0.22 m across. MediaPipe landmarks 234/454 sit at the cheek edges (about 0.145 m apart on an
# adult face) and 10/152 at upper forehead and chin (about 0.18 m). Those give pixels per metre at the
# player's depth, so the ball's apparent size there.
BALL_R_M, FACE_W_M, FACE_H_M = 0.11, 0.145, 0.18


def _angles(R):
    """Yaw (turn), pitch (nod) and roll (tilt) in degrees from the face mesh rotation."""
    yaw = math.degrees(math.atan2(R[0, 2], R[2, 2]))
    pitch = math.degrees(math.asin(max(-1.0, min(1.0, -R[1, 2]))))
    roll = math.degrees(math.atan2(R[1, 0], R[1, 1]))
    return yaw, pitch, roll


def head_pose(img, head, offsets=((0, 0), (0, -60), (0, 60))):
    """Pose for the player whose eyes are near `head` (grid px). None if no face is found in any crop."""
    _, face = _models()
    k = img.shape[1] / W
    for ox, oy in offsets:
        cx, cy = (head[0] + ox) * k, (head[1] + oy) * k
        half = CROP / 2 * k
        x0, y0 = int(round(cx - half)), int(round(cy - half))
        side = int(round(2 * half))
        # Pad instead of clipping so the crop stays centred and the landmark mapping stays exact at the edges.
        pad = cv2.copyMakeBorder(img, side, side, side, side, cv2.BORDER_REPLICATE)
        crop = pad[y0 + side:y0 + 2 * side, x0 + side:x0 + 2 * side]
        if crop.shape[0] != side or crop.shape[1] != side or side < 8:
            continue
        crop = cv2.resize(crop, (CROP, CROP), interpolation=cv2.INTER_CUBIC if side < CROP else cv2.INTER_AREA)
        for flip in (False, True):
            c2 = cv2.flip(crop, 1) if flip else crop
            r = face.detect(_rgb(c2))
            if not (r.face_landmarks and r.facial_transformation_matrixes):
                continue
            # Several faces can sit in one crop; take the one nearest the centre.
            j = min(range(len(r.face_landmarks)), key=lambda i: math.dist(
                ((r.face_landmarks[i][33].x + r.face_landmarks[i][263].x) / 2, (r.face_landmarks[i][33].y + r.face_landmarks[i][263].y) / 2), (.5, .5)))
            lm = r.face_landmarks[j]
            M = np.array(r.facial_transformation_matrixes[j])
            R = M[:3, :3]
            f = R @ np.array([0, 0, 1.0])
            dx, dy = float(f[0]), float(-f[1])
            yaw, pitch, roll = _angles(R)
            to = lambda l: ((1 - l.x if flip else l.x) * CROP, l.y * CROP)
            if flip:
                dx, yaw, roll = -dx, -yaw, -roll
            # Crop px back to grid px: the crop spans CROP grid px exactly.
            g = lambda p: (head[0] + ox - CROP / 2 + p[0], head[1] + oy - CROP / 2 + p[1])
            eye = g(((to(lm[33])[0] + to(lm[263])[0]) / 2, (to(lm[33])[1] + to(lm[263])[1]) / 2))
            fw = math.dist(to(lm[234]), to(lm[454]))
            fh = math.dist(to(lm[10]), to(lm[152]))
            # Yaw shrinks width and pitch shrinks height; the larger of the two estimates is the less foreshortened.
            ppm = max(fw / FACE_W_M, fh / FACE_H_M)
            top = g(to(lm[10]))
            return {'eye': [round(eye[0], 1), round(eye[1], 1)], 'gaze2d': [round(dx, 4), round(dy, 4)],
                    'yaw': round(yaw, 1), 'pitch': round(pitch, 1), 'roll': round(roll, 1),
                    'face_w_px': round(fw, 1), 'face_h_px': round(fh, 1), 'head_h_px': round(fh / 0.8, 1),
                    'forehead': [round(top[0], 1), round(top[1], 1)],
                    'ball_r_px': round(BALL_R_M * ppm, 1), 'crop_native_px': side, 'mirrored': flip}
    return None
