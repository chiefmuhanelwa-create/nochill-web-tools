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
    db = {'source': 'Dream Drive result pages and judging videos (auto-captions; judges shown as letters)',
          'grid': [4416, 3336], 'badge': badge, 'rounds': rounds}
    json.dump(db, open(OUT, 'w'), indent=1)
    json.dump(db, open(os.path.join(DATA, 'rounds_db.json'), 'w'), indent=1)
    print(f'{len(rounds)} rounds, {sum(bool(r["quotes"]) for r in rounds)} with judges\' lines -> {OUT}')


if __name__ == '__main__':
    main()
