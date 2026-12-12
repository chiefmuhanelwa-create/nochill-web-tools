// Ticket packing on Dream Drive's 4416 x 3336 grid. Shared by the board (window.Packer) and the Node tests.
(function (root) {
  // Hexagonal lattice: spacing s = r * sqrt(3) is the widest spacing at which disks of radius r leave no gap,
  // because the farthest point from every lattice point is a triangle's centre, s / sqrt(3) away.
  const spacingFor = r => r * Math.sqrt(3);

  // Entries are whole pixels, and rounding an 8.66 px grid can open gaps over 5 px. So use the hex-like lattice
  // with whole-pixel steps: rows h apart, points a apart, alternate rows shifted a/2 (a even). Its worst gap is
  // the circumradius of the triangle (a, d, d) with d = hypot(a/2, h). Pick the sparsest one still within r.
  function intLattice(r) {
    let best = null;
    for (let a = 2; a <= 4 * r; a += 2) for (let h = 1; h <= 3 * r; h++) {
      const d = Math.hypot(a / 2, h), R = a * d * d / (4 * (a * h / 2));
      if (R <= r + 1e-9 && (!best || a * h > best.a * best.h)) best = { a, h, R };
    }
    return best;
  }

  // Density of the zone ellipse at (x, y): a = major half-axis, b = minor, angle in degrees from screen X.
  function zoneDensity(zone, x, y) {
    const t = zone.angle_deg * Math.PI / 180, dx = x - zone.cx, dy = y - zone.cy;
    const u = dx * Math.cos(t) + dy * Math.sin(t), v = -dx * Math.sin(t) + dy * Math.cos(t);
    return Math.exp(-0.5 * ((u / zone.a) ** 2 + (v / zone.b) ** 2));
  }

  // Sniper cluster: the n lattice points with the highest probability, so the block grows from the pick
  // along the zone's long axis first. Ticket 1 is the pick itself. Whole-pixel coordinates, because entries are.
  function hexPack(centre, n, r, zone) {
    const L = intLattice(r), c = [Math.round(centre[0]), Math.round(centre[1])];
    const zz = Object.assign({ a: 1, b: 1, angle_deg: 0 }, zone || {}, { cx: c[0], cy: c[1] });
    const rings = Math.ceil(Math.sqrt(n)) + 3, pts = [];
    for (let j = -rings; j <= rings; j++) for (let i = -rings; i <= rings; i++) {
      const x = c[0] + i * L.a + (j & 1) * L.a / 2, y = c[1] + j * L.h;
      pts.push([x, y, zoneDensity(zz, x, y)]);
    }
    pts.sort((p, q) => q[2] - p[2] || Math.hypot(p[0] - c[0], p[1] - c[1]) - Math.hypot(q[0] - c[0], q[1] - c[1]));
    return pts.slice(0, n).map(p => [p[0], p[1]]);
  }

  // Vertical spine scout: ticket 1 on the pick, the rest stepping out along true vertical in equal steps,
  // up then down. Steps are 2.4 sigma / (n - 1), so an odd count spans exactly -1.2 to +1.2 sigma; an even
  // count reaches one step further on the up side. `up` is the unit up vector (screen: [0, -1]).
  function spinePack(centre, n, sigmaUp, up) {
    if (n === 1) return [centre.slice()];
    const u = up || [0, -1], step = 2.4 * sigmaUp / (n - 1), out = [centre.slice()];
    for (let k = 1; out.length < n; k++) {
      out.push([centre[0] + k * step * u[0], centre[1] + k * step * u[1]]);
      if (out.length < n) out.push([centre[0] - k * step * u[0], centre[1] - k * step * u[1]]);
    }
    return out;
  }

  const round = pts => pts.map(p => [Math.round(p[0]), Math.round(p[1])]);

  // Worst-case distance from any point of `region` (a list of sample points) to its nearest ticket.
  function worstGap(tickets, region) {
    let worst = 0;
    for (const [x, y] of region) {
      let best = Infinity;
      for (const [tx, ty] of tickets) best = Math.min(best, Math.hypot(x - tx, y - ty));
      worst = Math.max(worst, best);
    }
    return worst;
  }

  // The largest copy of the zone ellipse (scale t, same centre and shape) that the tickets cover completely
  // within radius r, found by bisection on sampled points. Tells you how much of the zone a block really holds.
  function coveredCore(tickets, r, zone, step = 0.25) {
    // Centred on ticket 1 (the rounded pick). Interior on a grid plus a dense rim, because a growing ellipse
    // first escapes the block at its edge, which a coarse grid alone can step over.
    const z = Object.assign({}, zone, { cx: tickets[0][0], cy: tickets[0][1] });
    const th = z.angle_deg * Math.PI / 180, cos = Math.cos(th), sin = Math.sin(th);
    const put = (u, v) => [z.cx + u * cos - v * sin, z.cy + u * sin + v * cos];
    const sample = t => {
      const pts = [], A = z.a * t, B = z.b * t;
      for (let v = -B; v <= B; v += step) for (let u = -A; u <= A; u += step) if ((u / A) ** 2 + (v / B) ** 2 <= 1) pts.push(put(u, v));
      for (let k = 0; k < 4000; k++) { const w = 2 * Math.PI * k / 4000; pts.push(put(A * Math.cos(w), B * Math.sin(w))); }
      return pts;
    };
    let lo = 0, hi = 1;
    if (worstGap(tickets, sample(hi)) <= r) return { cx: z.cx, cy: z.cy, scale: 1, a: z.a, b: z.b };
    for (let k = 0; k < 30; k++) { const m = (lo + hi) / 2; (worstGap(tickets, sample(m)) <= r ? lo = m : hi = m); }
    // Step back 0.2 px on each axis so a gap the grid stepped over can't sit just inside the reported edge.
    const t = Math.max(0, lo - 0.2 / Math.min(z.a, z.b));
    return { cx: z.cx, cy: z.cy, scale: t, a: z.a * t, b: z.b * t };
  }

  const api = { spacingFor, intLattice, hexPack, spinePack, round, worstGap, coveredCore, zoneDensity };
  if (typeof module !== 'undefined' && module.exports) module.exports = api; else root.Packer = api;
})(typeof window !== 'undefined' ? window : globalThis);
