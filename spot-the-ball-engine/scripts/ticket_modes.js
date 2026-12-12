// Scores the board's ticket modes on the leave-one-out picks: node scripts/ticket_modes.js
// Reads reports/backtest_zones.json and reports/backtest_results.csv, writes reports/ticket_modes.json.
const fs = require('fs'), path = require('path');
const P = require(path.join(__dirname, '..', '..', 'spot-the-ball', 'packer.js'));
const R = path.join(__dirname, '..', 'reports');
const zones = JSON.parse(fs.readFileSync(path.join(R, 'backtest_zones.json'), 'utf8'));
const csv = fs.readFileSync(path.join(R, 'backtest_results.csv'), 'utf8').trim().split('\n');
const head = csv[0].split(','), rows = csv.slice(1).map(l => Object.fromEntries(l.split(',').map((v, i) => [head[i], v])));
const med = a => { const s = a.slice().sort((x, y) => x - y), m = s.length >> 1; return s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2; };
const out = { sniper: {}, spine: {}, spread: {} };
for (const n of [1, 3, 5, 10, 16]) {
  const best = { sniper: [], spine: [] };
  for (const z of zones) {
    const sn = P.hexPack(z.pred, n, 6, z.zones['50']);
    const sp = P.round(P.spinePack(z.pred, n, z.sigma_hu[1], z.up));
    for (const [k, t] of [['sniper', sn], ['spine', sp]]) best[k].push(Math.min(...t.map(([x, y]) => Math.hypot(x - z.judge[0], y - z.judge[1]))));
  }
  const sprd = rows.map(r => +r[`best_of_${n}_tickets_px`]);
  for (const [k, d] of [['sniper', best.sniper], ['spine', best.spine], ['spread', sprd]])
    out[k][n] = { median_px: Math.round(med(d)), within_6: d.filter(v => v <= 6).length, within_50: d.filter(v => v <= 50).length };
}
fs.writeFileSync(path.join(R, 'ticket_modes.json'), JSON.stringify(out, null, 1));
for (const k of Object.keys(out)) console.log(k.padEnd(7), Object.entries(out[k]).map(([n, v]) => `${n}: ${v.median_px} px (≤6: ${v.within_6}, ≤50: ${v.within_50})`).join(' | '));
