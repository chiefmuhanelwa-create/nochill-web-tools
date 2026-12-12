"""Ingest raw_data/ into data/master_dataset.json and .csv, mining the judging transcripts for rules.

  python -m src.ingest_and_mine build
  python -m src.ingest_and_mine edit 9 --judge 2022 1026 --winner 2021 1025
  python -m src.ingest_and_mine show 9
Edits go to data/overrides.json so a rebuild never loses them.
"""
import argparse, csv, glob, json, os, re
from collections import Counter, defaultdict
from .config import RAW, DATA, W, H

ACTION = {
    'header_contest': r'\bhead(er|ing|ed)?\b|forehead',
    'aerial_duel': r'in the air|aerial|jump(ing|ed)?|leap|challeng',
    'volley_strike': r'volley|strike|shot|kick',
    'goalkeeper_save': r'goal ?keeper|keeper|save|gloves',
    'cross_pass': r'\bcross(ed|ing)?\b|\bpass\b',
}
CUES = {
    'attacker_eye_gaze': r'\beyes?\b|eye ?line|eyeball|looking|line of sight|sight',
    'head_position': r'\bhead\b|forehead|neck',
    'body_shape': r'\bbody\b|shoulder|chest|torso|posture',
    'limb_extension': r'\barms?\b|\bhands?\b|elbow|\blegs?\b|\bfeet\b|\bfoot\b|knee',
    'jump_elevation': r'jump|leap|in the air|elevat',
    'face_tension': r'mouth|expression|\bface\b|tense|grimace|teeth|squint',
    'who_wins_the_ball': r'attack|momentum|first to|winning the ball|dominan|aggress',
    'experience_feel': r'experience|instinct|gut|feel\b',
}
OFFSET_RULES = {
    'above_and_ahead_of_forehead': r'(above|in front of|ahead of|top of|over) (his|the|their|her) (head|forehead)',
    'between_contested_heads': r'between (the two|both|them|the players)|in the middle of (the two|both|them)',
    'ball_still_far_so_higher': r'still (rising|going up|coming)|further up|bit higher|quite high|far away',
    'ball_close_so_lower': r'about to (make )?contact|close to (his|the) head|bit lower|quite low|on top of him',
    'follow_one_player_for_height': r'(use|used|follow|followed) .{0,30}(height|how high)',
}


def load_names():
    p = os.path.join(RAW, 'notes/judge_names.json')
    return json.load(open(p)) if os.path.exists(p) else {}


def anonymise(text, names):
    for letter, variants in names.items():
        for v in sorted(variants, key=len, reverse=True):
            text = re.sub(rf'\b{re.escape(v)}\b(\s+[A-Z][a-z]+)?', f'Judge {letter}', text)
    return text


def clean(text):
    text = re.sub(r'\[\d+:\d+(:\d+)?\]\s*', ' ', text)
    text = re.sub(r'\d+\s*\n\d\d:\d\d:\d\d[,.]\d+ --> .*\n', ' ', text)
    return re.sub(r'\s+', ' ', text)


def read_transcript(path):
    raw = open(path, errors='ignore').read()
    if path.endswith('.json'):
        raw = json.loads(raw).get('transcription', '')
    return clean(raw)


def count(patterns, text):
    t = text.lower()
    return {k: len(re.findall(r, t)) for k, r in patterns.items()}


def judge_segments(text):
    """Split an anonymised transcript into the parts each judge speaks about their own pick."""
    out = defaultdict(str)
    marks = [(m.start(), m.group(1)) for m in re.finditer(r'Judge ([A-L])', text)]
    for (s, j), (e, _) in zip(marks, marks[1:] + [(len(text), None)]):
        out[j] += ' ' + text[s:e]
    return out


def mine(text, names):
    text = anonymise(text, names)
    a, c, o = count(ACTION, text), count(CUES, text), count(OFFSET_RULES, text)
    per_judge = {j: count(CUES, seg) for j, seg in judge_segments(text).items()}
    top = lambda d: max(d, key=d.get) if any(d.values()) else None
    return {
        'primary_action_type': top(a), 'dominant_cue': top(c), 'spatial_offset_rule': top(o),
        'action_counts': a, 'cue_counts': c, 'offset_rule_counts': o,
        'judge_cues': {j: top(v) for j, v in per_judge.items() if top(v)},
        'judge_cue_counts': per_judge,
    }


def build():
    names = load_names()
    over = json.load(open(os.path.join(DATA, 'overrides.json'))) if os.path.exists(os.path.join(DATA, 'overrides.json')) else {}
    results = json.load(open(os.path.join(RAW, 'results.json')))
    notes = {}
    for f in glob.glob(os.path.join(RAW, 'notes', '*.json')):
        if not f.endswith('judge_names.json'):
            notes[os.path.basename(f)[:-5]] = json.load(open(f))
    trans = {}
    for f in glob.glob(os.path.join(RAW, 'transcripts', '*')):
        m = re.search(r'(\d+)', os.path.basename(f))
        if m:
            trans[int(m.group(1))] = f
    imgs = {int(re.search(r'(\d+)', os.path.basename(f)).group(1)): os.path.relpath(f, os.path.dirname(RAW))
            for f in glob.glob(os.path.join(RAW, 'images', '*')) if re.search(r'\d+', os.path.basename(f))}
    rows, judge_rules = [], defaultdict(Counter)
    for r in results:
        c = r['comp']
        r = {**r, **over.get(str(c), {})}
        row = {'comp': c, 'image': imgs.get(c), 'width': W, 'height': H,
               'judge_x': r['judge_x'], 'judge_y': r['judge_y'], 'winner_x': r.get('winner_x'), 'winner_y': r.get('winner_y'),
               'hand_marked_eyes': notes.get('eyes_hand_marked', {}).get(str(c)),
               'judge_picks': notes.get('judge_picks', {}).get(str(c)), 'transcript': bool(c in trans)}
        if c in trans:
            m = mine(read_transcript(trans[c]), names)
            row.update(m)
            for j, cnt in m['judge_cue_counts'].items():
                judge_rules[j].update(cnt)
        if row['judge_picks']:
            xs = [p['x'] for p in row['judge_picks']]; ys = [p['y'] for p in row['judge_picks']]
            row['panel_spread_x'] = round((max(xs) - min(xs)), 1)
            row['panel_spread_y'] = round((max(ys) - min(ys)), 1)
        rows.append(row)
    os.makedirs(DATA, exist_ok=True)
    # Every judge leads with the eyes, so the second and third cues are what tell them apart.
    panel = {j: {'top_cues': [f'{k} ({n})' for k, n in v.most_common(3)],
                 'rounds': sum(1 for r in rows if r.get('judge_cue_counts', {}).get(j))}
             for j, v in sorted(judge_rules.items()) if sum(v.values())}
    json.dump({'comps': rows, 'judge_panel_notes': panel}, open(os.path.join(DATA, 'master_dataset.json'), 'w'), indent=1)
    flat = ['comp', 'image', 'width', 'height', 'judge_x', 'judge_y', 'winner_x', 'winner_y', 'transcript',
            'primary_action_type', 'dominant_cue', 'spatial_offset_rule', 'panel_spread_x', 'panel_spread_y']
    with open(os.path.join(DATA, 'master_dataset.csv'), 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=flat, extrasaction='ignore')
        w.writeheader()
        for row in rows:
            w.writerow(row)
    print(f"{len(rows)} comps, {sum(r['transcript'] for r in rows)} with transcripts, "
          f"{sum(bool(r['judge_picks']) for r in rows)} with all five judges' picks -> data/master_dataset.json")
    return rows


def load_master():
    return json.load(open(os.path.join(DATA, 'master_dataset.json')))


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest='cmd', required=True)
    sub.add_parser('build')
    e = sub.add_parser('edit'); e.add_argument('comp', type=int)
    e.add_argument('--judge', nargs=2, type=int); e.add_argument('--winner', nargs=2, type=int)
    s = sub.add_parser('show'); s.add_argument('comp', type=int)
    a = ap.parse_args()
    if a.cmd == 'build':
        build()
    elif a.cmd == 'edit':
        p = os.path.join(DATA, 'overrides.json')
        over = json.load(open(p)) if os.path.exists(p) else {}
        o = over.setdefault(str(a.comp), {})
        if a.judge: o['judge_x'], o['judge_y'] = a.judge
        if a.winner: o['winner_x'], o['winner_y'] = a.winner
        json.dump(over, open(p, 'w'), indent=1)
        build()
    else:
        row = next(r for r in load_master()['comps'] if r['comp'] == a.comp)
        print(json.dumps({k: v for k, v in row.items() if not k.endswith('_counts')}, indent=1))


if __name__ == '__main__':
    main()
