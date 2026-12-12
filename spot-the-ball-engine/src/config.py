import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, 'raw_data')
DATA = os.path.join(ROOT, 'data')
FEAT = os.path.join(DATA, 'features')
MODELS = os.path.join(ROOT, 'models')
REPORTS = os.path.join(ROOT, 'reports')
# Dream Drive scores on a 4416 x 3336 grid whatever size the photo you hold is, so every coordinate here uses it.
W, H = 4416, 3336
# Winners in comps 1-28 were 0-6 px from the Judges' Position.
WIN_RADIUS = 6
MP_MODELS = {
    'pose': ('pose_landmarker_full.task',
             'https://storage.googleapis.com/mediapipe-models/pose_landmarker/pose_landmarker_full/float16/latest/pose_landmarker_full.task'),
    'face': ('face_landmarker.task',
             'https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/latest/face_landmarker.task'),
}


def model_path(kind):
    name, url = MP_MODELS[kind]
    p = os.path.join(MODELS, name)
    if not os.path.exists(p):
        import urllib.request
        os.makedirs(MODELS, exist_ok=True)
        urllib.request.urlretrieve(url, p)
    return p
