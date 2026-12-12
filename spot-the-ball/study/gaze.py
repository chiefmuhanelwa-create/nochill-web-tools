# Reads each player's head direction with MediaPipe's face model, then projects a 2D sight line.
import sys, os, json, math
import numpy as np, cv2, mediapipe as mp
from mediapipe.tasks import python as mpt
from mediapipe.tasks.python import vision
sys.path.insert(0, os.path.dirname(__file__))
from feat import D
S = os.environ.get('STB_DATA', os.path.expanduser('~/stb-data')) + '/'
W, H = 4416, 3336
lm = vision.FaceLandmarker.create_from_options(vision.FaceLandmarkerOptions(
    base_options=mpt.BaseOptions(model_asset_path=S + 'models/face_landmarker.task'),
    output_facial_transformation_matrixes=True, num_faces=1, min_face_detection_confidence=0.2))

def best_image(c):
    a = S + f'dd/hi/c{c:02d}'; b = S + f'dd/img/c{c:02d}'
    ia, ib = cv2.imread(a), cv2.imread(b)
    return ia if ib is None or (ia is not None and ia.shape[1] >= ib.shape[1]) else ib

def head_dir(img, ex, ey, half=320):
    k = img.shape[1] / W
    x0, y0 = int((ex - half) * k), int((ey - half) * k)
    crop = img[max(0, y0):int((ey + half) * k), max(0, x0):int((ex + half) * k)]
    if crop.size == 0: return None
    crop = cv2.resize(crop, (640, 640))
    for c2 in (crop, cv2.flip(crop, 1)):
        r = lm.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=cv2.cvtColor(c2, cv2.COLOR_BGR2RGB)))
        if r.face_landmarks:
            M = np.array(r.facial_transformation_matrixes[0])
            f = M[:3, :3] @ np.array([0, 0, 1.0])   # face forward axis in camera space
            dx, dy = f[0], -f[1]                     # image x right, y down
            if c2 is not crop: dx = -dx
            pitch = math.degrees(math.atan2(f[1], f[2]))
            return dx, dy, pitch
    return None

if __name__ == "__main__":
    out = {}
    for c in sorted(D):
        img = best_image(c); res = []
        for (x, y, t) in D[c][0]:
            g = head_dir(img, x, y)
            res.append([x, y, t] + (list(map(float, g)) if g else [None, None, None]))
        out[c] = res
        print(c, [(r[0], None if r[3] is None else (round(r[3], 2), round(r[4], 2), round(r[5]))) for r in res])
    json.dump(out, open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'gaze.json'), 'w'))
