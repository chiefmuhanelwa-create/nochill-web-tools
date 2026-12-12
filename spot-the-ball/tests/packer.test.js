// node tests/packer.test.js — checks the Sniper hex packer's coverage claim and the spine's spacing.
const P = require('../packer.js');
let fail = 0;
const ok = (c, msg) => { console.log((c ? 'PASS ' : 'FAIL ') + msg); if (!c) fail++; };

for (const r of [5, 6]) {
  const L = P.intLattice(r);
  ok(L.R <= r + 1e-9, `r=${r}: whole-pixel lattice ${L.a} x ${L.h} px, worst gap ${L.R.toFixed(3)} px <= ${r}`);
  for (const n of [1, 3, 5, 10, 16]) {
    const zone = { cx: 2141.9, cy: 1158.5, a: 200.9, b: 175.9, angle_deg: -114.4 };
    const t = P.hexPack([zone.cx, zone.cy], n, r, zone);
    const ints = t.every(([x, y]) => Number.isInteger(x) && Number.isInteger(y));
    const keys = new Set(t.map(p => p.join(',')));
    let minGap = Infinity;
    for (let i = 0; i < t.length; i++) for (let j = i + 1; j < t.length; j++) minGap = Math.min(minGap, Math.hypot(t[i][0] - t[j][0], t[i][1] - t[j][1]));
    ok(t.length === n && ints && keys.size === n, `r=${r} n=${n}: ${n} distinct whole-pixel tickets, #1 at the pick (${t[0]})`);
    if (n > 1) ok(minGap >= Math.min(L.a, Math.hypot(L.a / 2, L.h)) - 1e-9, `r=${r} n=${n}: closest pair ${minGap.toFixed(2)} px apart (no overlap of centres)`);
    if (n >= 5) {
      // The covered core: the biggest copy of the 50% zone the block holds with no point farther than r.
      const core = P.coveredCore(t, r, zone, 0.25);
      // Check it independently at a finer step than the search used.
      const pts = [], th = zone.angle_deg * Math.PI / 180;
      for (let v = -core.b; v <= core.b; v += 0.05) for (let u = -core.a; u <= core.a; u += 0.05) {
        if ((u / core.a) ** 2 + (v / core.b) ** 2 > 1) continue;
        pts.push([core.cx + u * Math.cos(th) - v * Math.sin(th), core.cy + u * Math.sin(th) + v * Math.cos(th)]);
      }
      const gap = P.worstGap(t, pts);
      ok(gap <= r + 1e-9, `r=${r} n=${n}: every one of ${pts.length} points in the covered core (${(2 * core.a).toFixed(1)} x ${(2 * core.b).toFixed(1)} px) is within ${gap.toFixed(3)} px <= ${r}`);
    }
  }
  // A big block: every point of a whole target ellipse must be covered, not just a core.
  const target = { cx: 2000, cy: 1000, a: 40, b: 25, angle_deg: 70 };
  const big = P.hexPack([target.cx, target.cy], 200, r, target);
  const pts = [], th = target.angle_deg * Math.PI / 180;
  for (let v = -target.b; v <= target.b; v += 0.1) for (let u = -target.a; u <= target.a; u += 0.1) {
    if ((u / target.a) ** 2 + (v / target.b) ** 2 > 1) continue;
    pts.push([target.cx + u * Math.cos(th) - v * Math.sin(th), target.cy + u * Math.sin(th) + v * Math.cos(th)]);
  }
  const g = P.worstGap(big, pts);
  ok(g <= r + 1e-9, `r=${r}: 200 tickets cover all ${pts.length} points of an 80 x 50 px target zone, worst ${g.toFixed(3)} px`);
}
for (const n of [5, 10, 16]) {
  const s = P.spinePack([2000, 1000], n, 219, [0, -1]), step = 2.4 * 219 / (n - 1);
  const ys = s.map(p => p[1]).sort((a, b) => a - b), d = ys.slice(1).map((y, i) => y - ys[i]);
  const reach = n % 2 ? 1.2 * 219 : 1.2 * 219 + step / 2;
  ok(s[0][0] === 2000 && s[0][1] === 1000 && Math.max(...d) - Math.min(...d) < 1e-9 && Math.abs(d[0] - step) < 1e-9 &&
     Math.max(...ys.map(y => Math.abs(y - 1000))) <= reach + step / 2 + 1e-9 && s.every(p => p[0] === 2000),
    `spine n=${n}: #1 on the pick, evenly spaced ${step.toFixed(1)} px along the vertical, out to ${Math.max(...ys.map(y => Math.abs(y - 1000))).toFixed(1)} px (1.2 sigma = ${(1.2 * 219).toFixed(1)})`);
}
process.exit(fail ? 1 : 0);
