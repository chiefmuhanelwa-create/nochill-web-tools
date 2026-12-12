"""Prediction as a service, shared by the FastAPI server and the Streamlit app."""
import base64, math, os, pickle
import cv2
import numpy as np
from .config import MODELS, W, H, DATA
from .vision_features import extract, read_gaze, body_metrics, gaze_map, forensic_map, GRID
from .enrich import enrich
from .biomech import dominance

_engine = None


def engine():
    global _engine
    if _engine is None:
        _engine = pickle.load(open(os.path.join(MODELS, 'engine.pkl'), 'rb'))
    return _engine


def features(img, heads=None, vlines=None):
    """Automatic players, or the heads the user tapped: tapping overrides detection for that image."""
    feats, maps = _base(img, heads)
    return enrich(img, feats, vlines), maps


def _base(img, heads):
    if heads:
        ps = []
        for x, y in heads:
            p = {'head': [float(x), float(y)], 'kp': None, 'vis': None, 'size': 300.0, 'src': 'tapped'}
            p['gaze'] = read_gaze(img, p['head'])
            p.update(body_metrics(p))
            ps.append(p)
        feats = {'players': ps, 'image_width': int(img.shape[1]),
                 'ball_radius_px': round(float(np.median([p['body_px'] for p in ps])) * 0.22 / 1.8 / 2, 1)}
        return feats, {'gaze': gaze_map(ps), 'residual': forensic_map(img)}
    return extract(img)


def png(m, cmap, alpha_scale=1.0):
    m = (m - m.min()) / (np.ptp(m) or 1)
    rgb = cv2.applyColorMap((m * 255).astype(np.uint8), cmap)
    a = (np.clip(m * alpha_scale, 0, 1) * 220).astype(np.uint8)
    ok, buf = cv2.imencode('.png', np.dstack([rgb, a]))
    return 'data:image/png;base64,' + base64.b64encode(buf).decode()


def predict(img, heads=None, n_tickets=5, rounds_db=None, vlines=None):
    eng = engine()
    feats, maps = features(img, heads, vlines)
    out = eng.predict(feats, maps, tickets=(1, 3, 5, 10, 16))
    px, py = out['pred']
    dom = {id(q): w for q, w in dominance(feats['players'])}
    g = out['layers']['gaze']
    iy, ix = np.unravel_index(np.argmax(maps['gaze']), maps['gaze'].shape) if maps['gaze'].max() > 0 else (None, None)
    db = {r['comp']: r for r in (rounds_db or {}).get('rounds', [])}
    return {
        'pred': [round(px, 1), round(py, 1)],
        'branch_b': [round(v, 1) for v in out['branch_b']],
        'players': [{'head': p['head'], 'gaze': p.get('gaze2d') or p['gaze'], 'lean_deg': p.get('lean_deg'), 'arm_raise': p.get('arm_raise'),
                     'src': p['src'], 'kp': p.get('kp'), 'pose3d': p.get('pose3d'), 'mech': p.get('mech'),
                     'dominance': round(dom.get(id(p), 0), 2)} for p in feats['players']],
        'ball_radius_px': feats.get('ball_radius_px'),
        'head_h_px': feats.get('head_h_px'),
        'archetype': out['archetype'],
        'ellipse': out['ellipse'],
        'zones': out['zones'],
        'vertical': feats.get('vcal'),
        'sigma_hu': [round(v, 1) for v in eng.sigma_hu],
        'loo_hu_median': [round(v, 1) for v in eng.loo_hu_median],
        'cone_deg': round(eng.cone_deg, 1),
        'offset_model': {'anchor': eng.cfg[0], 'height': eng.cfg[1], 'features': 'full' if eng.cfg[2] else 'base'},
        'neighbour_residuals': out['neighbour_residuals'],
        'tickets': {str(k): [{'x': round(x), 'y': round(y), 'from_centre_px': round(math.dist((x, y), (px, py)))}
                             for x, y in v] for k, v in out['tickets'].items()},
        'gaze_hotspot': [round((ix + .5) * GRID), round((iy + .5) * GRID)] if ix is not None else None,
        'calibration_shift': [round(v, 1) for v in out['calibration_shift']],
        'neighbours': [db.get(c, {'comp': c}) for c in out['neighbours']],
        'heat_png': png(out['heat'], cv2.COLORMAP_INFERNO, 1.6),
        'forensic_png': png(maps['residual'], cv2.COLORMAP_OCEAN, 1.0),
        'weights': {'prior': eng.w[0], 'gaze': eng.w[1], 'height_band': eng.w[2], 'forensic': eng.w[3],
                    'heatmap_vs_regressor': eng.alpha, 'calibrator': eng.lam},
    }
