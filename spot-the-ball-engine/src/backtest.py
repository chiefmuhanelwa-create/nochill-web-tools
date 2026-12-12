"""Strict leave-one-out: every round is predicted by an engine trained on the other rounds only.

  python -m src.backtest            (writes reports/backtest_results.csv and reports/backtest_plots/)
"""
import csv, json, math, os, sys, statistics as st
import cv2
import numpy as np
from .config import ROOT, REPORTS, W, H, WIN_RADIUS
from .model import Engine
from .train import load_rows

TICKETS = (1, 3, 5, 10, 16)


def overlay(row, out, path):
    img = cv2.imread(os.path.join(ROOT, row['image']))
    img = cv2.resize(img, (1104, 834))
    k = 1104 / W
    heat = cv2.resize((out['heat'] / out['heat'].max() * 255).astype(np.uint8), (1104, 834))
    img = cv2.addWeighted(img, 0.75, cv2.applyColorMap(heat, cv2.COLORMAP_INFERNO), 0.25, 0)
    for x, y in out['tickets'][16]:
        cv2.circle(img, (int(x * k), int(y * k)), 3, (255, 255, 255), -1)
    marks = [(row['judge'], (60, 60, 255), "Judges' pick"), (out['pred'], (28, 159, 255), 'AI pick')]
    if row['winner']:
        marks.insert(1, (row['winner'], (255, 160, 60), "Winner's pick"))
    for i, ((x, y), col, label) in enumerate(marks):
        cv2.circle(img, (int(x * k), int(y * k)), 7, col, 2)
        cv2.putText(img, label, (12, 24 + 22 * i), cv2.FONT_HERSHEY_SIMPLEX, 0.6, col, 2)
    for p in row['feats']['players']:
        cv2.circle(img, (int(p['head'][0] * k), int(p['head'][1] * k)), 4, (0, 255, 0), -1)
    cv2.putText(img, f"Comp {row['comp']}: AI {math.dist(out['pred'], row['judge']):.0f} px from the judges",
                (12, 820), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
    cv2.imwrite(path, img)


def main(plots=True):
    rows = load_rows()
    os.makedirs(os.path.join(REPORTS, 'backtest_plots'), exist_ok=True)
    results, zones = [], []
    for i, r in enumerate(rows):
        train = rows[:i] + rows[i + 1:]
        eng = Engine().fit(train)
        out = eng.predict(r['feats'], r['maps'], TICKETS)
        # The plain reference everyone should beat: past average X, Y as the average fraction of the top head's height.
        base = (st.mean(t['judge'][0] for t in train),
                st.mean(t['judge'][1] / t['tab']['top_y'] for t in train) * r['tab']['top_y'])
        res = {'comp': r['comp'], 'judge_x': r['judge'][0], 'judge_y': r['judge'][1],
               'winner_x': r['winner'][0] if r['winner'] else '', 'winner_y': r['winner'][1] if r['winner'] else '',
               'pred_x': round(out['pred'][0]), 'pred_y': round(out['pred'][1]),
               'err_judge_px': round(math.dist(out['pred'], r['judge']), 1),
               'err_winner_px': round(math.dist(out['pred'], r['winner']), 1) if r['winner'] else '',
               'err_x_px': round(abs(out['pred'][0] - r['judge'][0]), 1), 'err_y_px': round(abs(out['pred'][1] - r['judge'][1]), 1),
               'baseline_err_px': round(math.dist(base, r['judge']), 1),
               'players_found': len(r['feats']['players'])}
        for k in TICKETS:
            res[f'best_of_{k}_tickets_px'] = round(min(math.dist(t, r['judge']) for t in out['tickets'][k]), 1)
        results.append(res)
        if plots:
            overlay(r, out, os.path.join(REPORTS, 'backtest_plots', f'comp_{r["comp"]}_comparison.png'))
        res['calibrator_strength'] = eng.lam
        res['offset_model'] = '/'.join([eng.cfg[0], eng.cfg[1], 'full' if eng.cfg[2] else 'base'])
        z = out['zones']
        zones.append({'comp': r['comp'], 'judge': list(r['judge']), 'pred': list(out['pred']), 'zones': z,
                      'sigma_hu': list(eng.sigma_hu), 'up': list(out['tab']['up']),
                      'in50': inside(r['judge'], z['50']), 'in80': inside(r['judge'], z['80'])})
        print(f"comp {r['comp']:>2}: AI ({res['pred_x']}, {res['pred_y']})  judges {r['judge']}  miss {res['err_judge_px']:6.1f} px  "
              f"best of 16 tickets {res['best_of_16_tickets_px']:6.1f} px", flush=True)
    with open(os.path.join(REPORTS, 'backtest_results.csv'), 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(results[0]))
        w.writeheader(); w.writerows(results)
    json.dump(zones, open(os.path.join(REPORTS, 'backtest_zones.json'), 'w'), indent=1)
    summary(results)
    print(f"Judges inside the 50% zone: {sum(z['in50'] for z in zones)} of {len(zones)}; inside the 80% zone: {sum(z['in80'] for z in zones)}")
    return results


def inside(p, e):
    a = math.radians(e['angle_deg'])
    dx, dy = p[0] - e['cx'], p[1] - e['cy']
    u = dx * math.cos(a) + dy * math.sin(a); v = -dx * math.sin(a) + dy * math.cos(a)
    return bool((u / e['a']) ** 2 + (v / e['b']) ** 2 <= 1)


def summary(results):
    e = [r['err_judge_px'] for r in results]
    print('\n=== Leave-one-out summary, %d rounds ===' % len(e))
    print(f"AI pick vs judges:   median {st.median(e):.0f} px, mean {st.mean(e):.0f} px, closest {min(e):.0f} px")
    print(f"  left-right median {st.median(r['err_x_px'] for r in results):.0f} px, up-down median {st.median(r['err_y_px'] for r in results):.0f} px")
    print(f"Best: comp {min(results, key=lambda r: r['err_judge_px'])['comp']}")
    print(f"Plain baseline:      median {st.median(r['baseline_err_px'] for r in results):.0f} px")
    for k in TICKETS:
        d = [r[f'best_of_{k}_tickets_px'] for r in results]
        print(f"Best of {k:>2} tickets: median {st.median(d):.0f} px, within {WIN_RADIUS} px (a winning distance) in {sum(v <= WIN_RADIUS for v in d)} of {len(d)}")


if __name__ == '__main__':
    main(plots='--no-plots' not in sys.argv)
