"""The hybrid predictor: a spatial heatmap (branch A) fused with an offset regressor (branch B).

Small data (28 rounds) drives every choice: few parameters, weights picked by inner leave-one-out,
and a heatmap built from measured maps rather than a deep network trained from scratch.
"""
import math
import numpy as np
from sklearn.cluster import KMeans
from sklearn.ensemble import GradientBoostingRegressor
from sklearn.linear_model import Ridge
from sklearn.preprocessing import StandardScaler
from .config import W, H
from .vision_features import GRID, GW, GH
from .biomech import dominance, gaze_angle

GX, GY = np.meshgrid((np.arange(GW) + .5) * GRID, (np.arange(GH) + .5) * GRID)
EPS = 1e-6
TAB = ['lean', 'pitch', 'spread_x', 'n_players', 'arm_raise', 'body_lean', 'top_y']
TAB_FULL = TAB + ['r_ball', 'neck_ext', 'elev_gap', 'yaw_mean', 'pitch3d']
ANCHORS = ('mid', 'right', 'high', 'dom')
YMODES = ('ratio', 'rball')


def tabular(f):
    ps = f['players']
    g = [p['gaze'] for p in ps if p['gaze']]
    heads = [p['head'] for p in ps] or [[W / 2, H * .62]]
    p3 = [p['pose3d'] for p in ps if p.get('pose3d')]
    mech = [p.get('mech') or {} for p in ps]
    unit = float(np.median([q['head_h_px'] for q in p3])) if p3 else 250.0
    vc = f.get('vcal') or {'up': [0.0, -1.0]}
    dom = dominance(ps) if ps else []
    return {
        'mid_x': float(np.mean([h[0] for h in heads])),
        'top_y': float(min(h[1] for h in heads)),
        'x_mid': float(np.mean([h[0] for h in heads])),
        'x_right': float(max(h[0] for h in heads)),
        'x_high': float(min(heads, key=lambda h: h[1])[0]),
        'x_dom': float(sum(q['head'][0] * w for q, w in dom)) if dom else float(np.mean([h[0] for h in heads])),
        'r_ball': float(f.get('ball_radius_px') or 140.0),
        'neck_ext': float(np.mean([m['neck_ext_deg'] for m in mech if m.get('neck_ext_deg') is not None] or [20])),
        'elev_gap': float((max(h[1] for h in heads) - min(h[1] for h in heads)) / unit),
        'yaw_mean': float(np.mean([q['yaw'] for q in p3])) if p3 else 0.0,
        'pitch3d': float(np.mean([q['pitch'] for q in p3])) if p3 else -20.0,
        'up': (float(vc['up'][0]), float(vc['up'][1])),
        'lean': float(np.mean([v[0] for v in g])) if g else 0.0,
        'pitch': float(np.mean([v[1] for v in g])) if g else -0.4,
        'spread_x': float(max(h[0] for h in heads) - min(h[0] for h in heads)),
        'n_players': float(len(ps)),
        'arm_raise': float(np.mean([p['arm_raise'] for p in ps if p['arm_raise'] is not None] or [0])),
        'body_lean': float(np.mean([p['lean_deg'] for p in ps if p['lean_deg'] is not None] or [0])),
    }


def kde(points, bw=180.0):
    m = np.zeros_like(GX)
    for x, y in points:
        m += np.exp(-0.5 * ((GX - x) ** 2 + (GY - y) ** 2) / bw ** 2)
    return m / (m.sum() or 1)


def norm_log(m):
    m = m / (m.sum() or 1)
    return np.log(m + EPS)


def cell(x, y):
    return min(GH - 1, max(0, int(y // GRID))), min(GW - 1, max(0, int(x // GRID)))


class OffsetRegressor:
    """Branch B: the judges' spot as an offset from an anchor at the top head's height.

    anchor: which player the ball is measured from. mid = between the heads; right = the right-hand player
    (comps 7-15 put it most of the way to them); high = the higher head; dom = weighted by attacking posture.
    ymode: ratio = judges' Y as a fraction of the top head's Y (judges lift less when players sit high);
    rball = height above the top head in ball radii at the players' depth, so a smaller, further-away
    player gets a proportionally smaller lift. Offsets are taken along true vertical, not screen Y."""

    def __init__(self, anchor='mid', ymode='ratio', full=False, gbr=True):
        self.anchor, self.ymode, self.keys, self.use_gbr = anchor, ymode, TAB_FULL if full else TAB, gbr

    def _frame(self, tab):
        ux, uy = tab['up']
        return (tab['x_' + self.anchor], tab['top_y']), (ux, uy), (-uy, ux)

    def _targets(self, r):
        (ax, ay), up, hz = self._frame(r['tab'])
        vx, vy = r['judge'][0] - ax, r['judge'][1] - ay
        th = vx * hz[0] + vy * hz[1]
        tu = vx * up[0] + vy * up[1]
        ty = r['judge'][1] / r['tab']['top_y'] if self.ymode == 'ratio' else tu / r['tab']['r_ball']
        return th, ty

    def fit(self, rows):
        X = np.array([[r['tab'][k] for k in self.keys] for r in rows])
        self.sc = StandardScaler().fit(X)
        Xs = self.sc.transform(X)
        T = np.array([self._targets(r) for r in rows])
        self.m = []
        for t in T.T:
            ridge = Ridge(alpha=3.0).fit(Xs, t)
            gbr = GradientBoostingRegressor(n_estimators=60, max_depth=2, learning_rate=0.05, subsample=0.8,
                                            min_samples_leaf=4, random_state=0).fit(Xs, t) if self.use_gbr else None
            self.m.append((ridge, gbr))
        return self

    def predict(self, tab):
        x = self.sc.transform(np.array([[tab[k] for k in self.keys]]))
        th, ty = [(r.predict(x)[0] + g.predict(x)[0]) / 2 if g is not None else r.predict(x)[0] for r, g in self.m]
        (ax, ay), up, hz = self._frame(tab)
        if self.ymode == 'ratio':
            y = ty * tab['top_y']
            # Along-vertical height implied by that Y, so the horizontal part still follows true vertical.
            tu = ((y - ay) - th * hz[1]) / up[1] if abs(up[1]) > 1e-6 else 0
        else:
            tu = ty * tab['r_ball']
        return ax + th * hz[0] + tu * up[0], ay + th * hz[1] + tu * up[1]

    def cfg(self):
        return {'anchor': self.anchor, 'ymode': self.ymode, 'features': 'full' if self.keys is TAB_FULL else 'base'}


class Engine:
    W_GRID = [(wp, wg, wb, wr) for wp in (0, .5, 1) for wg in (0, .25, .5, 1) for wb in (0, .5, 1) for wr in (0, .5)]

    def _layers(self, row, prior_pts, ratio, ratio_sd):
        tab = row['tab']
        band = -0.5 * ((GY - ratio * tab['top_y']) / (ratio_sd * tab['top_y'])) ** 2
        band = band - np.log(np.exp(band).sum())
        return {'prior': norm_log(kde(prior_pts)), 'gaze': norm_log(row['maps']['gaze'] + 0.05),
                'band': band, 'residual': norm_log(1.05 - row['maps']['residual'])}

    def _heat_a(self, layers, w):
        wp, wg, wb, wr = w
        return wp * layers['prior'] + wg * layers['gaze'] + wb * layers['band'] + wr * layers['residual']

    def fit(self, rows):
        self.rows = rows
        self.pts = [r['judge'] for r in rows]
        rat = [r['judge'][1] / r['tab']['top_y'] for r in rows]
        self.ratio, self.ratio_sd = float(np.mean(rat)), float(np.std(rat) or .1)
        # Which anchor, height scale and feature set: each scored by inner leave-one-out (ridge only, for speed),
        # so a choice is kept only if it predicted rounds it hadn't seen better than the alternatives.
        def cfg_err(a, y, full):
            e = []
            for i, r in enumerate(rows):
                m = OffsetRegressor(a, y, full, gbr=False).fit(rows[:i] + rows[i + 1:])
                e.append(math.dist(m.predict(r['tab']), r['judge']))
            return float(np.median(e))
        self.cfg_scores = {(a, y, f): cfg_err(a, y, f) for a in ANCHORS for y in YMODES for f in (False, True)}
        self.cfg = min(self.cfg_scores, key=self.cfg_scores.get)
        mk = lambda: OffsetRegressor(*self.cfg)
        # Inner leave-one-out: each training round is scored by a model that never saw it.
        inner = []
        for i, r in enumerate(rows):
            rest = rows[:i] + rows[i + 1:]
            b = mk().fit(rest).predict(r['tab'])
            inner.append((r, self._layers(r, [q['judge'] for q in rest], self.ratio, self.ratio_sd), b))
        res = np.array([[b[0] - r['judge'][0], b[1] - r['judge'][1]] for r, _, b in inner])
        self.sigma_b = float(np.sqrt((res ** 2).mean()))

        def loglik(w, alpha):
            s = 0
            for r, L, b in inner:
                lp = self.fuse(self._heat_a(L, w), b, alpha)
                s += lp[cell(*r['judge'])]
            return s / len(inner)
        best = max(((w, a) for w in self.W_GRID for a in (0, .5, 1)), key=lambda wa: loglik(*wa))
        self.w, self.alpha = best
        # Context-aware calibration: how far the fused pick missed on the most similar past rounds, judged
        # out-of-sample. lam is chosen the same way, so it stays 0 if the shift doesn't help.
        self.inner_res = []
        for r, L, b in inner:
            px, py = soft_argmax(np.exp(self.fuse(self._heat_a(L, self.w), b, self.alpha)))
            self.inner_res.append((r['judge'][0] - px, r['judge'][1] - py))
        errs = {}
        for lam in (0, .25, .5, .75, 1):
            e = []
            for i, (r, _, _) in enumerate(inner):
                others = [j for j in range(len(inner)) if j != i]
                nn = knn_index(r['tab'], [rows[j]['tab'] for j in others], 3)
                sx = np.mean([self.inner_res[others[j]][0] for j in nn]); sy = np.mean([self.inner_res[others[j]][1] for j in nn])
                rx, ry = self.inner_res[i]
                e.append(math.hypot(rx - lam * sx, ry - lam * sy))
            errs[lam] = float(np.median(e))
        self.lam = min(errs, key=errs.get)
        self.b = mk().fit(rows)
        # Residuals of the final pick on unseen rounds, in each round's (horizontal, up) frame, so the zone
        # follows true vertical. The shape comes from their covariance, the size from their own quantiles
        # rather than a Gaussian assumption, because a few rounds miss far more than the rest.
        fin = []
        for i, (r, _, _) in enumerate(inner):
            others = [j for j in range(len(inner)) if j != i]
            nn = knn_index(r['tab'], [rows[j]['tab'] for j in others], 3)
            rx = self.inner_res[i][0] - self.lam * np.mean([self.inner_res[others[j]][0] for j in nn])
            ry = self.inner_res[i][1] - self.lam * np.mean([self.inner_res[others[j]][1] for j in nn])
            ux, uy = r['tab']['up']
            fin.append((rx * -uy + ry * ux, rx * ux + ry * uy))
        F = np.array(fin)
        cov = np.cov(F.T)
        vals, vecs = np.linalg.eigh(cov)
        self.zone_axes = (float(math.sqrt(vals[1])), float(math.sqrt(vals[0])))
        self.zone_angle = float(math.atan2(vecs[1][1], vecs[0][1]))   # major axis, in the (horizontal, up) frame
        maha = np.sqrt(np.einsum('ij,jk,ik->i', F, np.linalg.inv(cov), F))
        self.zone_q = {50: float(np.quantile(maha, .5)), 80: float(np.quantile(maha, .8))}
        self.sigma_hu = (float(F[:, 0].std()), float(F[:, 1].std()))
        self.loo_hu_median = (float(np.median(np.abs(F[:, 0]))), float(np.median(np.abs(F[:, 1]))))
        # How wide a gaze cone must be to hold the judges' spot for half the players (measured, not assumed).
        diffs = []
        for r in rows:
            for p in r['feats']['players']:
                g = p.get('gaze2d') or p.get('gaze')
                if g:
                    a = gaze_angle(g); b2 = gaze_angle((r['judge'][0] - p['head'][0], r['judge'][1] - p['head'][1]))
                    diffs.append(abs((b2 - a + 180) % 360 - 180))
        self.cone_deg = float(np.median(diffs)) if diffs else 30.0
        return self

    def zones(self, tab, centre):
        """50% and 80% zones as screen ellipses: centre, half-axes in px, angle in degrees from screen X."""
        ux, uy = tab['up']
        hz = (-uy, ux)
        c, s_ = math.cos(self.zone_angle), math.sin(self.zone_angle)
        # Major-axis direction: c along horizontal, s_ along up; to screen.
        mx, my = c * hz[0] + s_ * ux, c * hz[1] + s_ * uy
        ang = math.degrees(math.atan2(my, mx))
        return {str(k): {'cx': centre[0], 'cy': centre[1], 'a': q * self.zone_axes[0], 'b': q * self.zone_axes[1],
                         'angle_deg': ang} for k, q in self.zone_q.items()}

    def fuse(self, heat_a, b, alpha):
        lb = -0.5 * ((GX - b[0]) ** 2 + (GY - b[1]) ** 2) / self.sigma_b ** 2
        lp = alpha * heat_a + lb
        return lp - np.log(np.exp(lp - lp.max()).sum()) - lp.max()

    def predict(self, feats, maps, tickets=(1, 3, 5, 10, 16)):
        row = {'tab': tabular(feats), 'maps': maps}
        layers = self._layers(row, self.pts, self.ratio, self.ratio_sd)
        a = self._heat_a(layers, self.w)
        b = self.b.predict(row['tab'])
        lp = self.fuse(a, b, self.alpha)
        p = np.exp(lp)
        px, py = soft_argmax(p)
        nn = knn_index(row['tab'], [r['tab'] for r in self.rows], 3)
        shift = (self.lam * float(np.mean([self.inner_res[j][0] for j in nn])),
                 self.lam * float(np.mean([self.inner_res[j][1] for j in nn])))
        if self.lam:
            px, py = px + shift[0], py + shift[1]
            p = np.exp(-0.5 * ((GX - px) ** 2 + (GY - py) ** 2) / self.sigma_b ** 2) ** 0.3 * p
            p /= p.sum()
        return {'pred': (px, py), 'branch_b': b, 'heat': p, 'layers': layers, 'tab': row['tab'], 'calibration_shift': shift,
                'neighbours': [self.rows[j]['comp'] for j in nn],
                'neighbour_residuals': [[round(self.inner_res[j][0], 1), round(self.inner_res[j][1], 1)] for j in nn],
                'archetype': feats.get('archetype') or archetype(feats), 'zones': self.zones(row['tab'], (px, py)),
                'ellipse': ellipse(p, 0.90), 'tickets': {k: spread(p, k, (px, py)) for k in tickets}}


def soft_argmax(p):
    """The probability-weighted centre (sharpened), steadier than the single highest cell."""
    q = p ** 2 / (p ** 2).sum()
    return float((q * GX).sum()), float((q * GY).sum())


def knn_index(tab, tabs, k):
    # Biomechanical neighbours: face lean and nod, head height, spacing, head-height gap and neck extension.
    keys = ['lean', 'pitch', 'top_y', 'spread_x', 'n_players', 'elev_gap', 'neck_ext']
    M = np.array([[t[c] for c in keys] for t in tabs])
    sd = M.std(0) + 1e-9
    d = np.sqrt((((M - np.array([tab[c] for c in keys])) / sd) ** 2).sum(1))
    return list(np.argsort(d)[:k])


def hpd_mask(p, mass):
    """Cells inside the smallest region holding `mass` of the probability."""
    flat = np.sort(p.ravel())[::-1]
    cut = flat[np.searchsorted(np.cumsum(flat), mass * flat.sum())]
    return p >= cut


def ellipse(p, mass):
    """The confidence ellipse of the surface: its centre, half-axes and angle, from the weighted covariance."""
    w = p / p.sum()
    mx, my = (w * GX).sum(), (w * GY).sum()
    cov = np.array([[(w * (GX - mx) ** 2).sum(), (w * (GX - mx) * (GY - my)).sum()],
                    [(w * (GX - mx) * (GY - my)).sum(), (w * (GY - my) ** 2).sum()]])
    vals, vecs = np.linalg.eigh(cov)
    k = -2 * math.log(1 - mass)          # chi-square, 2 degrees of freedom
    return {'cx': float(mx), 'cy': float(my), 'a': float(math.sqrt(vals[1] * k)), 'b': float(math.sqrt(vals[0] * k)),
            'angle_deg': float(math.degrees(math.atan2(vecs[1][1], vecs[0][1])))}


def archetype(feats):
    ps = sorted(feats['players'], key=lambda q: q['head'][1])
    if len(ps) >= 2 and abs(ps[0]['head'][0] - ps[1]['head'][0]) < 1200:
        # Judges say the ball goes nearer whoever gets up first; the higher head is our proxy for that.
        return {'name': 'aerial_header_duel', 'label': 'Contested aerial header',
                'advantage_head': ps[0]['head'], 'advantage_margin_px': round(ps[1]['head'][1] - ps[0]['head'][1])}
    if ps:
        return {'name': 'uncontested_header', 'label': 'Single player under the ball', 'advantage_head': ps[0]['head'],
                'advantage_margin_px': None}
    return {'name': 'unknown', 'label': 'No players found', 'advantage_head': None, 'advantage_margin_px': None}


def spread(p, k, centre, mass=0.90):
    """k tickets by probability-weighted k-means inside the 90% region, then pushed apart until no two sit
    closer than the spacing a fair share of that area allows (Poisson-disk style), so none is wasted."""
    if k == 1:
        return [centre]
    mask = hpd_mask(p, mass)
    pts = np.column_stack([GX[mask], GY[mask]])
    if len(pts) < k:
        mask = p > 0; pts = np.column_stack([GX[mask], GY[mask]])
    km = KMeans(n_clusters=k, n_init=4, random_state=0).fit(pts, sample_weight=p[mask])
    c = km.cluster_centers_.copy()
    d_min = 0.8 * math.sqrt(mask.sum() * GRID * GRID / (k * math.pi))
    for _ in range(50):
        moved = False
        for i in range(k):
            for j in range(i + 1, k):
                v = c[j] - c[i]; d = float(np.hypot(*v)) or 1e-6
                if d < d_min:
                    push = (d_min - d) / 2 * v / d
                    c[i] -= push; c[j] += push; moved = True
        if not moved:
            break
    order = np.argsort(-np.bincount(km.labels_, weights=p[mask], minlength=k))
    return [(float(c[i][0]), float(c[i][1])) for i in order]


def nearest_rounds(tab, rows, n=3):
    keys = ['lean', 'pitch', 'top_y', 'spread_x']
    M = np.array([[r['tab'][k] for k in keys] for r in rows])
    sd = M.std(0) + 1e-9
    d = np.sqrt((((M - np.array([tab[k] for k in keys])) / sd) ** 2).sum(1))
    return [rows[i] for i in np.argsort(d)[:n]]
