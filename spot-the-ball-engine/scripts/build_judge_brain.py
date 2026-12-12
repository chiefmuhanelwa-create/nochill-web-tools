"""Build rounds_db.json, the database the board loads on start: every past round's Judges' Position, winner,
play type, the judges' main cue and placement rule, short word-for-word lines from the judging videos'
auto-captions (judges as letters), and the engine's leave-one-out score.

  python scripts/build_judge_brain.py          (after src.ingest_and_mine build and src.backtest)
"""
import csv, json, os, re, statistics as st, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from src.config import ROOT, RAW, DATA, REPORTS
from src.ingest_and_mine import load_master, read_transcript, anonymise, load_names, CUES, judge_segments

ARCHETYPE = {'header_contest': 'aerial_header_duel', 'aerial_duel': 'aerial_header_duel', 'volley_strike': 'volley_half_volley',
             'goalkeeper_save': 'goalkeeper_dive', 'cross_pass': 'cross_in_flight', None: 'unknown'}
OUT = os.path.join(os.path.dirname(ROOT), 'spot-the-ball', 'rounds_db.json')


def quotes(text, n=2):
    """One sentence per judge that names a cue, copied exactly as the captions have it, at most 30 words."""
    out = []
    for j, seg in judge_segments(text).items():
        for sent in re.split(r'(?<=[.?!])\s+', seg):
            words = sent.split()
            low = sent.lower()
            # Reasoning only: no introductions or career lines, and no capitalised word that could be a person,
            # club or place (the auto-captions also mangle names into other real-looking ones).
            caps = [w for w in words[1:] if re.match(r'^[A-Z][a-z]', w) and w.strip('.,?!') not in ('Judge', 'I', "I'm", "I've", "I'd")]
            if (6 <= len(words) <= 30 and re.search(r'\beyes?\b|eye ?line|looking|forehead|body|shoulder|jump|momentum|arm|neck|mouth|face', low)
                    and not re.search(r'coach|club|captain|currently|my name|former|career|caps|appearances|played|years|thank|welcome', low)
                    and not caps and not re.search(r'\d{3,}', sent)):
                out.append({'judge': j, 'text': sent.strip()})
                break
        if len(out) >= n:
            break
    return out


def browser_zone():
    """The browser-mode face guess's own leave-one-out misses: zone shape (covariance axes and angle) and size
    (quantiles of those misses), so its ellipse is as honest as the engine's."""
    import math
    import numpy as np
    sys.path.insert(0, os.path.join(os.path.dirname(ROOT), 'spot-the-ball', 'study'))
    import backtest as B
    def guess(tr, c):
        ratio = st.mean(B.J[t][1] / B.top(t) for t in tr)
        a, b = B.lin([B.lean(t) for t in tr], [B.J[t][0] - B.mid(t) for t in tr])
        # The board blends 2/3 of the face pick with 1/3 of the past average X (SHRINK in index.html).
        return 2 / 3 * (B.mid(c) + a + b * B.lean(c)) + 1 / 3 * st.mean(B.J[t][0] for t in tr), ratio * B.top(c)
    R = []
    for c in B.cs:
        g = guess([t for t in B.cs if t != c], c)
        R.append((B.J[c][0] - g[0], B.J[c][1] - g[1]))
    R = np.array(R)
    cov = np.cov(R.T)
    vals, vecs = np.linalg.eigh(cov)
    m = np.sqrt(np.einsum('ij,jk,ik->i', R, np.linalg.inv(cov), R))
    return {'axes': [round(float(math.sqrt(vals[1])), 1), round(float(math.sqrt(vals[0])), 1)],
            'angle_deg': round(math.degrees(math.atan2(vecs[1][1], vecs[0][1])), 1),
            'q': {'50': round(float(np.quantile(m, .5)), 3), '80': round(float(np.quantile(m, .8)), 3)},
            'sigma_xy': [round(float(v), 1) for v in R.std(0)],
            'median_x_px': round(float(np.median(np.abs(R[:, 0])))), 'median_y_px': round(float(np.median(np.abs(R[:, 1]))))}


def engine_cone():
    import pickle
    p = os.path.join(ROOT, 'models', 'engine.pkl')
    return round(pickle.load(open(p, 'rb')).cone_deg, 1) if os.path.exists(p) else None


def main():
    names = load_names()
    trans = {int(re.search(r'(\d+)', f).group(1)): os.path.join(RAW, 'transcripts', f)
             for f in os.listdir(os.path.join(RAW, 'transcripts'))} if os.path.isdir(os.path.join(RAW, 'transcripts')) else {}
    bt = {int(r['comp']): r for r in csv.DictReader(open(os.path.join(REPORTS, 'backtest_results.csv')))}
    rounds = []
    for r in load_master()['comps']:
        c = r['comp']
        row = {'comp': c, 'judge': [r['judge_x'], r['judge_y']],
               'winner': [r['winner_x'], r['winner_y']] if r['winner_x'] is not None else None,
               'archetype': ARCHETYPE.get(r.get('primary_action_type'), 'unknown') if r['transcript'] else 'aerial_header_duel',
               'dominant_cue': r.get('dominant_cue'), 'offset_rule': r.get('spatial_offset_rule'),
               'panel_spread': [r.get('panel_spread_x'), r.get('panel_spread_y')] if r.get('panel_spread_x') else None,
               'quotes': quotes(anonymise(read_transcript(trans[c]), names)) if c in trans else []}
        if c in bt:
            row['loo'] = {'pred': [int(bt[c]['pred_x']), int(bt[c]['pred_y'])], 'err_px': float(bt[c]['err_judge_px'])}
        rounds.append(row)
    e = [float(b['err_judge_px']) for b in bt.values()]
    badge = {'rounds': len(e), 'median_px': round(st.median(e)), 'mean_px': round(st.mean(e)), 'best_px': round(min(e)),
             'best_of': {k: round(st.median(float(b[f'best_of_{k}_tickets_px']) for b in bt.values())) for k in (1, 3, 5, 10, 16)},
             'within_6px': {k: sum(float(b[f'best_of_{k}_tickets_px']) <= 6 for b in bt.values()) for k in (1, 3, 5, 10, 16)}}
    badge['median_x_px'] = round(st.median(float(b['err_x_px']) for b in bt.values()))
    badge['median_y_px'] = round(st.median(float(b['err_y_px']) for b in bt.values()))
    zp = os.path.join(REPORTS, 'backtest_zones.json')
    if os.path.exists(zp):
        z = json.load(open(zp))
        badge['zone_hits'] = {'50': sum(r['in50'] for r in z), '80': sum(r['in80'] for r in z)}
    mp = os.path.join(REPORTS, 'ticket_modes.json')
    if os.path.exists(mp):
        badge['modes'] = json.load(open(mp))
    badge['browser_zone'], badge['cone_deg'] = browser_zone(), engine_cone()
    db = {'source': 'Dream Drive result pages and judging videos (auto-captions; judges shown as letters)',
          'grid': [4416, 3336], 'badge': badge, 'rounds': rounds}
    json.dump(db, open(OUT, 'w'), indent=1)
    json.dump(db, open(os.path.join(DATA, 'rounds_db.json'), 'w'), indent=1)
    print(f'{len(rounds)} rounds, {sum(bool(r["quotes"]) for r in rounds)} with judges\' lines -> {OUT}')


if __name__ == '__main__':
    main()
