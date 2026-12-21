// The renderer from main.py, line for line: frame(angleX, angleY, width, height) -> text.
"use strict";

const RAMP = ".,-~:;=!*#$@";                                  // unlit to fully lit
const LIGHT = [-1, 1, -1].map(v => v / Math.sqrt(3));         // towards the light: left, up and the viewer's side (-z)
const DEPTH = 7;                                              // half the heart's thickness, in outline units
const ROUND = 3;                                              // rounds off the cusps at the cleft and the tip
const EYE = 4;                                                // distance from the viewer to the centre, in heart radii
const REACH = 1 / Math.sqrt(1 - 1 / EYE ** 2);                // how far from the centre the heart can appear to reach
const GAP = 1.3;                                              // widest gap between neighbouring samples, in columns
const SPIN = 0.6;                                             // starting spin about each axis, radians per second

function outline(u) {
  // The heart outline and its derivative; a little sin u in x rounds the two cusps.
  const s = Math.sin(u), c = Math.cos(u);
  return [(16 - ROUND) * s ** 3 + ROUND * s,
          13 * c - 5 * Math.cos(2 * u) - 2 * Math.cos(3 * u) - Math.cos(4 * u),
          (3 * (16 - ROUND) * s * s + ROUND) * c,
          -13 * s + 10 * Math.sin(2 * u) + 6 * Math.sin(3 * u) + 4 * Math.sin(4 * u)];
}

function linspace(start, stop, num) {
  const step = (stop - start) / (num - 1);
  return Array.from({length: num}, (_, i) => (i === num - 1 ? stop : start + i * step));
}

function interp(x, xs, ys) {                                  // numpy.interp for increasing xs
  if (x <= xs[0]) return ys[0];
  if (x >= xs[xs.length - 1]) return ys[ys.length - 1];
  let lo = 0, hi = xs.length - 1;
  while (hi - lo > 1) {
    const mid = (lo + hi) >> 1;
    if (xs[mid] <= x) lo = mid; else hi = mid;
  }
  return ys[lo] + (x - xs[lo]) * (ys[hi] - ys[lo]) / (xs[hi] - xs[lo]);
}

const hearts = new Map();

function heart(spacing) {
  // Samples of the heart, centred and shrunk to fit the unit ball, no two neighbours more than
  // `spacing` apart: positions and outward unit normals.
  if (hearts.has(spacing)) return hearts.get(spacing);
  const u = linspace(0, 2 * Math.PI, 4097);
  const rim = u.map(outline);
  const ys = rim.map(p => p[1]);
  const middle = (Math.max(...ys) + Math.min(...ys)) / 2;     // the heart turns about its middle
  const radius = Math.max(...rim.map(([x, y]) => Math.hypot(x, y - middle)));   // and its rim reaches farthest
  const reach = Math.max(...rim.map(([x, y]) => Math.hypot(x, y)));
  const along = [0];                                          // arc length round the rim
  for (let i = 1; i < rim.length; i++) {
    along.push(along[i - 1] + Math.hypot(rim[i][0] - rim[i - 1][0], rim[i][1] - rim[i - 1][1]));
  }
  for (let i = 0; i < along.length; i++) along[i] /= radius;
  const total = along[along.length - 1];
  // Rings of latitude from the rim (a = 0) to the pole, spaced for the steepest meridian.
  const lat = linspace(0, Math.PI / 2, 1025);
  const steep = lat.map(a => Math.hypot(reach * Math.sin(a), DEPTH * Math.cos(a)) / radius);
  const climb = [0];
  for (let i = 1; i < lat.length; i++) climb.push(climb[i - 1] + (steep[i] + steep[i - 1]) / 2 * (lat[i] - lat[i - 1]));
  const top = climb[climb.length - 1];
  const p = {x: [], y: [], z: [], nx: [], ny: [], nz: []};
  for (const level of linspace(0, top, Math.ceil(top / spacing) + 1)) {
    const a = interp(level, climb, lat);
    const count = Math.max(1, Math.ceil(total * Math.cos(a) / spacing));
    const shrink = Math.cos(a), rise = Math.sin(a);
    for (let j = 0; j < count; j++) {
      const [px, py, dx, dy] = outline(interp((j + 0.5) * total / count, along, u));
      for (const side of a > 0 ? [1, -1] : [1]) {             // the front ring and its mirror image behind
        const nx = -DEPTH * shrink * dy, ny = DEPTH * shrink * dx, nz = side * rise * (dx * py - px * dy);
        const length = Math.hypot(nx, ny, nz);
        p.x.push(shrink * px / radius); p.y.push((shrink * py - middle) / radius); p.z.push(side * DEPTH * rise / radius);
        p.nx.push(nx / length); p.ny.push(ny / length); p.nz.push(nz / length);
      }
    }
  }
  for (const k in p) p[k] = Float64Array.from(p[k]);
  if (hearts.size >= 8) hearts.delete(hearts.keys().next().value);
  hearts.set(spacing, p);
  return p;
}

const SHADES = Array.from({length: 256}, (_, k) => {
  // The character for each brightness step, as main.py packs it; step 0 is empty space.
  const facing = (k - 128) / 127;                             // cosine between the normal and the light
  return k ? RAMP[Math.floor(Math.min(Math.max(facing, 0), 1) * (RAMP.length - 1e-9))] : " ";
});

function frame(angleX, angleY, width, height) {
  // The heart turned by angleX about X, then by angleY about Y: `height` lines of `width` characters.
  const radius = Math.min(height / 2, (width - 1) / 4) - 1;   // how far the heart may reach, in rows, leaving a margin
  if (radius < 1) return Array(height).fill(" ".repeat(Math.max(width, 0))).join("\n");
  const scale = radius / REACH;                               // rows per unit at the centre's distance
  const h = heart(GAP * (EYE - 1) / EYE / (2 * scale));       // up close, perspective magnifies
  const cx = Math.cos(angleX), sx = Math.sin(angleX), cy = Math.cos(angleY), sy = Math.sin(angleY);
  // Turn about X, then about Y, then move EYE away from the viewer, who looks along +z.
  const turn = [[cy, sy * sx, sy * cx, 0], [0, cx, -sx, 0], [-sy, cy * sx, cy * cx, EYE]];
  // (x, y, z, 1) -> (column - 1/2, row, 1) times the distance from the viewer.
  // A row is as tall as two columns are wide.
  const lens = [[2 * scale * EYE, 0, (width - 1) / 2], [0, -scale * EYE, height / 2], [0, 0, 1]];
  const view = lens.map(r => [0, 1, 2, 3].map(j => r[0] * turn[0][j] + r[1] * turn[1][j] + r[2] * turn[2][j]));
  const lamp = [0, 1, 2].map(j => LIGHT[0] * turn[0][j] + LIGHT[1] * turn[1][j] + LIGHT[2] * turn[2][j]);
  const stride = width + 1;                                   // one spare column per row for the line break
  const nearest = new Float64Array(height * stride);          // 0: nothing drawn yet
  const shade = new Uint8Array(height * stride);
  const [c, r, d] = view;
  for (let i = 0; i < h.x.length; i++) {
    const x = h.x[i], y = h.y[i], z = h.z[i];
    const near = 1 / (d[0] * x + d[1] * y + d[2] * z + d[3]); // bigger is nearer
    const cell = Math.floor((r[0] * x + r[1] * y + r[2] * z + r[3]) * near) * stride
               + Math.floor((c[0] * x + c[1] * y + c[2] * z + c[3]) * near);
    const step = Math.floor(127 * (lamp[0] * h.nx[i] + lamp[1] * h.ny[i] + lamp[2] * h.nz[i]) + 128.5);
    for (const at of [cell, cell + 1]) {                      // each sample fills two columns side by side
      if (near > nearest[at]) { nearest[at] = near; shade[at] = step; }
    }
  }
  const lines = [];
  for (let row = 0; row < height; row++) {
    let line = "";
    for (let col = 0; col < width; col++) line += SHADES[shade[row * stride + col]];
    lines.push(line);
  }
  return lines.join("\n");
}
