"""Assemble ./raw_data/ from the files this study gathered (images, result pages, transcripts, notes).

Usage: python tools/collect_raw.py --src <scratchpad folder> --study ../spot-the-ball/study --names <judge_names.json>
The source folder holds dd/ (images, result pages), tr/ (transcripts) and jj/picks.py (named picks).
"""
import argparse, html, json, math, os, re, shutil, sys
import cv2

TRANSCRIPT_COMP = {'t00': 28, 't01': 23, 't02': 27, 't03': 20, 't04': 18, 't05': 19, 't06': 21, 't07': 22, 't08': 13,
                   't09': 14, 't10': 15, 't11': 16, 't12': 11, 't13': 8, 't14': 9, 't15': 10, 't16': 12}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--src', required=True)
    ap.add_argument('--study', required=True)
    ap.add_argument('--out', default='raw_data')
    ap.add_argument('--names', help='JSON of judge letter -> name spellings, kept outside the repo')
    a = ap.parse_args()
    sys.path.insert(0, os.path.abspath(a.study))
    from feat import D
    from judges import PICKS
    out = a.out
    for d in ('images', 'transcripts', 'notes'):
        os.makedirs(os.path.join(out, d), exist_ok=True)

    res = {r['comp']: r for r in json.load(open(os.path.join(a.src, 'dd/results.json')))}
    # Comps 9, 11 and 13 have their own result pages; their text reads "Judges' pick X n / Y n Winner's pick X n / Y n".
    for f in os.listdir(os.path.join(a.src, 'dd/new')):
        txt = html.unescape(re.sub(r'<[^>]+>', ' ', open(os.path.join(a.src, 'dd/new', f), errors='ignore').read()))
        m = re.search(r"Judges' pick X (\d+) / Y (\d+)\s+Winner's pick X (\d+) / Y (\d+)", re.sub(r'\s+', ' ', txt))
        c = int(re.search(r'comp-(\d+)', f).group(1))
        if not m:
            continue
        v = list(map(int, m.groups()))
        # Comp 11 had two car winners; keep the ticket closest to the Judges' Position.
        old = res.get(c, {}).get('winner')
        if old is None or math.dist(v[2:], v[:2]) < math.dist(old, v[:2]):
            res[c] = {'comp': c, 'judges': v[:2], 'winner': v[2:], 'size': [4416, 3336]}
    rows = []
    for c in sorted(D):
        r = res.get(c, {})
        judge = r.get('judges') or list(D[c][2])
        rows.append({'comp': c, 'judge_x': judge[0], 'judge_y': judge[1],
                     'winner_x': (r.get('winner') or [None, None])[0], 'winner_y': (r.get('winner') or [None, None])[1],
                     'width': 4416, 'height': 3336})
        best, bw = None, 0
        for sub in ('hi', 'img'):
            p = os.path.join(a.src, 'dd', sub, f'c{c:02d}')
            im = cv2.imread(p) if os.path.exists(p) else None
            if im is not None and im.shape[1] > bw:
                best, bw = im, im.shape[1]
        if best is not None:
            cv2.imwrite(os.path.join(out, 'images', f'comp_{c:02d}.jpg'), best, [cv2.IMWRITE_JPEG_QUALITY, 95])
    json.dump(rows, open(os.path.join(out, 'results.json'), 'w'), indent=1)

    for t, c in TRANSCRIPT_COMP.items():
        p = os.path.join(a.src, 'tr', t + '.txt')
        if os.path.exists(p):
            raw = open(p).read()
            text = json.loads(raw)['transcription'] if raw.lstrip().startswith('{') else raw
            open(os.path.join(out, 'transcripts', f'comp_{c:02d}.txt'), 'w').write(text)

    json.dump({str(c): [[x, y] for x, y, _ in D[c][0]] for c in D}, open(os.path.join(out, 'notes/eyes_hand_marked.json'), 'w'))
    shutil.copy(os.path.join(a.study, 'gaze.json'), os.path.join(out, 'notes/gaze.json'))
    json.dump({str(c): [{'judge': n, 'x': x, 'y': y, 'solved_from_average': r} for n, x, y, r in p] for c, p in PICKS.items()},
              open(os.path.join(out, 'notes/judge_picks.json'), 'w'), indent=1)
    # The name-to-letter map stays outside the repo; only the anonymised letters are ever written to tracked files.
    if a.names:
        shutil.copy(a.names, os.path.join(out, 'notes/judge_names.json'))
    print(f'{len(rows)} comps, {len(os.listdir(os.path.join(out, "images")))} images, '
          f'{len(os.listdir(os.path.join(out, "transcripts")))} transcripts -> {out}/')


if __name__ == '__main__':
    main()
