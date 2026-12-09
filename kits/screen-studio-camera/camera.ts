// Screen Studio-style camera: the whole scene (flat background + framed footage) is one 1920x1080 plane; the camera
// zooms and pans over it. Moves zoom about their fixed point, so the target grows straight into view instead of
// swinging past it. Pure functions (no Remotion) so camera.test.ts runs in plain Node.
import type { CamKey } from './edl.ts';
import { MOVE } from './edl.ts';

export const W = 1920;
export const H = 1080;
export const INSET = 40; // background visible around the footage at 1x
export const FILL = 0.82; // a box zoom leaves this much of the frame to the box
export const MAXZ = 3.2;

export type Frame = { left: number; top: number; w: number; h: number; s: number }; // footage rect in scene px; s = scene px per media px
export type View = { x: number; y: number; z: number }; // scene point at the frame centre, zoom

export const frameFor = (mw: number, mh: number): Frame => {
  const s = Math.min((W - 2 * INSET) / mw, (H - 2 * INSET) / mh);
  const w = mw * s;
  const h = mh * s;
  return { left: (W - w) / 2, top: (H - h) / 2, w, h, s };
};

const clamp = (v: number, lo: number, hi: number) => Math.min(Math.max(v, lo), hi);

export const framing = (k: CamKey, f: Frame): View => {
  if (k.box) {
    const [bx, by, bw, bh] = k.box;
    const z = k.z ?? clamp(Math.min(W / (bw * f.s), H / (bh * f.s)) * FILL, 1, MAXZ);
    return { x: f.left + (bx + bw / 2) * f.s, y: f.top + (by + bh / 2) * f.s, z };
  }
  if (k.at) return { x: f.left + k.at[0] * f.s, y: f.top + k.at[1] * f.s, z: k.z ?? 2 };
  return { x: W / 2, y: H / 2, z: k.z ?? 1 };
};

// Keep the view inside the footage once it is smaller than the footage; while it is larger, keep the footage inside it.
export const clampView = (v: View, f: Frame): View => {
  const hw = W / 2 / v.z;
  const hh = H / 2 / v.z;
  const ax = f.left + hw;
  const bx = f.left + f.w - hw;
  const ay = f.top + hh;
  const by = f.top + f.h - hh;
  return { z: v.z, x: clamp(v.x, Math.min(ax, bx), Math.max(ax, bx)), y: clamp(v.y, Math.min(ay, by), Math.max(ay, by)) };
};

export const between = (a: View, b: View, p: number): View => {
  const z = Math.exp(Math.log(a.z) * (1 - p) + Math.log(b.z) * p);
  if (Math.abs(b.z - a.z) < 1e-3) return { z, x: a.x + (b.x - a.x) * p, y: a.y + (b.y - a.y) * p };
  const fx = (a.x * a.z - b.x * b.z) / (a.z - b.z);
  const fy = (a.y * a.z - b.y * b.z) / (a.z - b.z);
  return { z, x: fx - ((fx - a.x) * a.z) / z, y: fy - ((fy - a.y) * a.z) / z };
};

// A CSS cubic-bezier as a pure function (same curve as Remotion's Easing.bezier and the browser's).
export const bezier = (x1: number, y1: number, x2: number, y2: number) => {
  const cx = 3 * x1, bx = 3 * (x2 - x1) - cx, ax = 1 - cx - bx;
  const cy = 3 * y1, by = 3 * (y2 - y1) - cy, ay = 1 - cy - by;
  const X = (u: number) => ((ax * u + bx) * u + cx) * u;
  const Y = (u: number) => ((ay * u + by) * u + cy) * u;
  const dX = (u: number) => (3 * ax * u + 2 * bx) * u + cx;
  return (p: number) => {
    if (p <= 0) return 0;
    if (p >= 1) return 1;
    let u = p;
    for (let n = 0; n < 8; n++) {
      const d = dX(u);
      if (Math.abs(d) < 1e-6) break;
      u -= (X(u) - p) / d;
    }
    if (!(Math.abs(X(u) - p) < 1e-7)) {
      let lo = 0, hi = 1;
      for (let n = 0; n < 50; n++) ((u = (lo + hi) / 2), X(u) < p ? (lo = u) : (hi = u));
    }
    return Y(u);
  };
};

// Camera ease (Screen Studio feel): leaves gently, does most of the move early (88% by 0.6 of it), long soft landing.
// Zero velocity at both ends, so moves start and stop without a jolt. Peak speed 2.7x the average.
export const camEase = bezier(0.4, 0, 0.2, 1);

// The camera at shot time t. Only the move's end views are clamped. The path between them is the fixed-point zoom of
// between(), so x, y and z each move one way only. Clamping every in-between view (as this did before 2026-12-04)
// yanked the camera to the footage centre for a frame or two at the zoom where the view and the footage are the same
// size, because the clamp range shrinks to one point there. That was the jitter.
export const viewAt = (keys: CamKey[], t: number, f: Frame, ease: (p: number) => number = camEase): View => {
  let i = -1;
  for (let j = 0; j < keys.length; j++) if (keys[j].t <= t) i = j;
  if (i < 0) return clampView(keys.length && keys[0].t <= 0.01 ? framing(keys[0], f) : framing({ t: 0 }, f), f);
  const k = keys[i];
  const target = clampView(framing(k, f), f);
  if (i === 0 && k.t <= 0.01) return target;
  // where the camera was when this move began (the previous move may still have been running)
  const start = i === 0 ? clampView(framing({ t: 0 }, f), f) : viewAt(keys.slice(0, i), k.t, f, ease);
  const p = ease(clamp((t - k.t) / (k.move ?? MOVE), 0, 1));
  return p >= 1 ? target : between(start, target, p);
};

// Is the camera moving at shot time t (inside a move that changes the view)? Film.tsx uses it to motion-blur only moves.
export const moving = (keys: CamKey[], t: number) =>
  keys.some((k, i) => !(i === 0 && k.t <= 0.01) && t > k.t && t < k.t + (k.move ?? MOVE));

// scene -> screen transform for a view (CSS, transform-origin 0 0)
export const cssTransform = (v: View) => `translate(${W / 2 - v.x * v.z}px, ${H / 2 - v.y * v.z}px) scale(${v.z})`;

// An agent's cursor teleports. Turn every jump into an eased glide that lands on the jump's time, so the cursor
// arrives as the click happens (the Screen Studio look); hand-made moves are left alone.
const GLIDE = 0.45;
export const glide = (pts: [number, number, number][]): [number, number, number][] => {
  const out: [number, number, number][] = [];
  for (let i = 0; i < pts.length; i++) {
    const p = pts[i];
    const q = out[out.length - 1];
    if (q && Math.hypot(p[1] - q[1], p[2] - q[2]) > 120 && p[0] - q[0] < 0.05 + GLIDE) {
      const t0 = Math.max(q[0], p[0] - GLIDE);
      for (let k = 1; k < 16; k++) {
        const u = k / 16;
        const e = u < 0.5 ? 4 * u * u * u : 1 - Math.pow(-2 * u + 2, 3) / 2;
        out.push([t0 + (p[0] - t0) * u, q[1] + (p[1] - q[1]) * e, q[2] + (p[2] - q[2]) * e]);
      }
    } else if (q && p[0] - q[0] >= 0.05 + GLIDE && Math.hypot(p[1] - q[1], p[2] - q[2]) > 120) {
      // a long still gap before the jump: hold, then glide in the last GLIDE seconds
      out.push([p[0] - GLIDE, q[1], q[2]]);
      for (let k = 1; k < 16; k++) {
        const u = k / 16;
        const e = u < 0.5 ? 4 * u * u * u : 1 - Math.pow(-2 * u + 2, 3) / 2;
        out.push([p[0] - GLIDE * (1 - u), q[1] + (p[1] - q[1]) * e, q[2] + (p[2] - q[2]) * e]);
      }
    }
    out.push(p);
  }
  return out;
};

