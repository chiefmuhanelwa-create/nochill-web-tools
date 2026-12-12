"""Fit the engine on every historical round and save it for the app: python -m src.train"""
import json, os, pickle, sys
from .config import ROOT, MODELS
from .ingest_and_mine import load_master
from .model import Engine, tabular
from .vision_features import features_for


def synthetic_rows():
    from .vision_features import extract, load
    from .pretrain_synthetic import OUT
    p = os.path.join(OUT, 'labels.json')
    rows = []
    for i, s in enumerate(json.load(open(p)) if os.path.exists(p) else []):
        f, maps = extract(load(os.path.join(ROOT, s['image'])))
        if f['players']:
            rows.append({'comp': 1000 + i, 'judge': (s['ball_x'], s['ball_y']), 'winner': None, 'feats': f, 'maps': maps,
                         'tab': tabular(f), 'rule': None, 'cue': None, 'action': None, 'image': s['image'], 'synthetic': True})
    return rows


def load_rows():
    rows = []
    for r in load_master()['comps']:
        f, maps = features_for(r['comp'], os.path.join(ROOT, r['image']))
        rows.append({'comp': r['comp'], 'judge': (r['judge_x'], r['judge_y']),
                     'winner': (r['winner_x'], r['winner_y']) if r['winner_x'] is not None else None,
                     'feats': f, 'maps': maps, 'tab': tabular(f), 'rule': r.get('spatial_offset_rule'),
                     'cue': r.get('dominant_cue'), 'action': r.get('primary_action_type'), 'image': r['image']})
    return rows


def main():
    rows = load_rows()
    if '--with-synthetic' in sys.argv:
        rows += synthetic_rows()
    eng = Engine().fit(rows)
    for r in eng.rows:
        r.pop('maps', None)
    os.makedirs(MODELS, exist_ok=True)
    pickle.dump(eng, open(os.path.join(MODELS, 'engine.pkl'), 'wb'))
    print(f'trained on {len(rows)} rounds; heatmap weights prior/gaze/band/residual = {eng.w}, '
          f'heatmap vs regressor weight = {eng.alpha}, regressor spread = {eng.sigma_b:.0f} px')


if __name__ == '__main__':
    main()
