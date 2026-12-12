"""Play comps 1-28 with the board's algorithm, then test changes to it.

Three ways of scoring, because they answer different questions:
  frozen   - the board's constants as shipped. Comps 12-28 were used to fit them, so those
             scores flatter the board. Shown so the board's own output can be checked.
  LOO      - each comp predicted from the other 27 only.
  forward  - each comp from 12 on predicted from earlier comps only. Closest to real play.
A change is only kept if it wins on LOO and forward, not just one.
"""
import json, math, os, sys, statistics as st
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from feat import D

G = {int(k): v for k, v in json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'gaze.json'))).items()}
cs = sorted(D)
J = {c: D[c][2] for c in cs}
BOARD = dict(ratio=0.544, a=51, b=1143)


def top(c): return min(p[1] for p in G[c])
def mid(c): return st.mean(p[0] for p in G[c])
def lean(c): return st.mean(p[3] for p in G[c])
def top_lean(c): return min(G[c], key=lambda p: p[1])[3]
def pitch(c): return st.mean(p[4] for p in G[c])


def lin(xs, ys):
    mx, my = st.mean(xs), st.mean(ys)
    v = sum((x - mx) ** 2 for x in xs)
    b = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / v if v else 0
    return my - b * mx, b


def lin2(x1, x2, ys):
    import numpy as np
    A = np.column_stack([np.ones(len(ys)), x1, x2])
    return np.linalg.lstsq(A, np.array(ys, float), rcond=None)[0]


# Each method takes the training comps and the comp to predict, and returns (X, Y).
def m_board_frozen(tr, c):
    return mid(c) + BOARD['a'] + BOARD['b'] * lean(c), BOARD['ratio'] * top(c)


def m_board(tr, c):
    ratio = st.mean(J[t][1] / top(t) for t in tr)
    a, b = lin([lean(t) for t in tr], [J[t][0] - mid(t) for t in tr])
    return mid(c) + a + b * lean(c), ratio * top(c)


def m_baseline(tr, c):
    return st.mean(J[t][0] for t in tr), st.mean(J[t][1] / top(t) for t in tr) * top(c)


def m_toplean(tr, c):
    ratio = st.mean(J[t][1] / top(t) for t in tr)
    a, b = lin([top_lean(t) for t in tr], [J[t][0] - mid(t) for t in tr])
    return mid(c) + a + b * top_lean(c), ratio * top(c)


def m_blend(tr, c):
    x1, y = m_board(tr, c)
    x0, _ = m_baseline(tr, c)
    return (x1 + x0) / 2, y


def m_clamp(tr, c):
    x, y = m_board(tr, c)
    xs = [J[t][0] for t in tr]
    lo, hi = st.quantiles(xs, n=10)[0], st.quantiles(xs, n=10)[-1]
    return min(max(x, lo), hi), y


def m_yline(tr, c):
    x, _ = m_board(tr, c)
    a, b = lin([top(t) for t in tr], [J[t][1] for t in tr])
    return x, a + b * top(c)


def m_ypitch(tr, c):
    x, _ = m_board(tr, c)
    k = lin2([top(t) for t in tr], [pitch(t) for t in tr], [J[t][1] for t in tr])
    return x, k[0] + k[1] * top(c) + k[2] * pitch(c)


def m_clamp_yline(tr, c):
    x, _ = m_clamp(tr, c)
    _, y = m_yline(tr, c)
    return x, y


METHODS = {
    'Board as shipped (frozen constants)': m_board_frozen,
    'Board algorithm, refitted': m_board,
    'Baseline: past average X, height rule': m_baseline,
    'Lean of the highest player only': m_toplean,
    'Half board X, half past average X': m_blend,
    'Board X held inside 10-90% of past X': m_clamp,
    'Y = a + b x top eye (not a pure ratio)': m_yline,
    'Y from top eye + head pitch': m_ypitch,
    'Held X + straight-line Y': m_clamp_yline,
}


def miss(p, c):
    return math.hypot(p[0] - J[c][0], p[1] - J[c][1]), abs(p[0] - J[c][0]), abs(p[1] - J[c][1])


def score(fn, pairs):
    r = [miss(fn(tr, c), c) for tr, c in pairs]
    d = [x[0] for x in r]
    return dict(med=st.median(d), mean=st.mean(d), mx=st.median(x[1] for x in r), my=st.median(x[2] for x in r),
                h6=sum(v <= 6 for v in d), h50=sum(v <= 50 for v in d), h100=sum(v <= 100 for v in d), n=len(d))


if __name__ == '__main__':
    print('== Board as shipped, comp by comp (12-28 were used to fit it)')
    print(' comp  pick (X, Y)    judges (X, Y)   miss  left-right  up-down')
    for c in cs:
        p = m_board_frozen(None, c)
        d, dx, dy = miss(p, c)
        print(f'  {c:>2}   {p[0]:5.0f}, {p[1]:5.0f}   {J[c][0]:5}, {J[c][1]:5}   {d:5.0f}   {dx:5.0f}   {dy:5.0f}')

    loo = [([t for t in cs if t != c], c) for c in cs]
    fwd = [([t for t in cs if t < c], c) for c in cs if c >= 12]
    for label, pairs in (('LOO, all 28', loo), ('Forward, comps 12-28 from earlier comps only', fwd)):
        print(f'\n== {label}')
        print('  median  mean  L-R   U-D   <=6px <=50 <=100  method')
        for k, fn in METHODS.items():
            if fn is m_board_frozen:
                s = score(lambda tr, c: fn(tr, c), [(None, c) for _, c in pairs])
            else:
                s = score(fn, pairs)
            print(f"  {s['med']:5.0f} {s['mean']:5.0f} {s['mx']:5.0f} {s['my']:5.0f}   {s['h6']:3}  {s['h50']:4} {s['h100']:4}   {k}")
