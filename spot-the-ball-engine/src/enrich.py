"""Adds native head pose, upper-body mechanics, true vertical and the archetype to a features dict."""
import json, os
import numpy as np
from .biomech import archetype, upper_body
from .config import FEAT
from .headpose import head_pose
from .perspective import calibrate
from .vision_features import load, remove_reveal_marks

VERSION = 1


def enrich(img, feats, vlines=None):
    ps = feats['players']
    for p in ps:
        p['pose3d'] = head_pose(img, p['head'])
        p['gaze2d'] = p['pose3d']['gaze2d'] if p['pose3d'] else None
        p['mech'] = upper_body(p)
    at = (float(np.mean([p['head'][0] for p in ps])), float(min(p['head'][1] for p in ps)) - 600) if ps else (2208, 1100)
    feats['vcal'] = calibrate(img, at, vlines)
    rb = [p['pose3d']['ball_r_px'] for p in ps if p['pose3d']]
    hh = [p['pose3d']['head_h_px'] for p in ps if p['pose3d']]
    if rb:
        feats['ball_radius_px'] = round(float(np.median(rb)), 1)
    feats['head_h_px'] = round(float(np.median(hh)), 1) if hh else None
    feats['archetype'] = archetype(ps)
    feats['enriched'] = VERSION
    return feats


def enrich_cached(comp, image_path, feats):
    """Past rounds: enrich once (reveal marks painted out first) and keep it in the features cache."""
    if feats.get('enriched') == VERSION:
        return feats
    img, _ = remove_reveal_marks(load(image_path))
    enrich(img, feats)
    json.dump(feats, open(os.path.join(FEAT, f'comp_{comp:02d}.json'), 'w'))
    return feats
