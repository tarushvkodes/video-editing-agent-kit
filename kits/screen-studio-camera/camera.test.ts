// node kits/screen-studio-camera/camera.test.ts [path/to/edl.json ...]  (Node 22+ strips types natively)
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import path from 'node:path';
import { between, camEase, clampView, frameFor, framing, glide, viewAt, W, H } from './camera.ts';
import { cues, layout, mediaSize, MOVE, type Edl, type Shot } from './edl.ts';

const f = frameFor(1920, 1080);
const near = (a: number, b: number, e = 1e-6) => assert.ok(Math.abs(a - b) < e, `${a} != ${b}`);
const ease = (p: number) => p;

// 1. Full framing shows the whole scene, centred
const full = clampView(framing({ t: 0 }, f), f);
assert.deepEqual(full, { x: W / 2, y: H / 2, z: 1 });

// 2. Box zoom centres the box and respects MAXZ cap
const box = framing({ t: 0, box: [100, 100, 400, 100] }, f);
near(box.z, 3.2);
near(box.x, f.left + 300 * f.s);

// 3. Zoomed endpoint views never leave the footage bounds
const corner = clampView({ x: 0, y: 0, z: 2 }, f);
near(corner.x, f.left + W / 4);
near(corner.y, f.top + H / 4);

// 4. between() hits both endpoints and keeps the optical fixed point stationary on screen
const a = { x: 960, y: 540, z: 1 };
const b = { x: 1500, y: 300, z: 2.5 };
for (const p of [0, 0.5, 1]) {
  const v = between(a, b, p);
  if (p === 0) assert.deepEqual(v, a);
  if (p === 1) (near(v.x, b.x), near(v.y, b.y), near(v.z, b.z));
}
const F = (a.x * a.z - b.x * b.z) / (a.z - b.z);
const screen = (v: { x: number; z: number }) => (F - v.x) * v.z;
near(screen(between(a, b, 0.3)), screen(a));

// 5. viewAt: hold, move, hold; interrupting a running move starts smoothly from current pose
const keys = [{ t: 0 }, { t: 1, box: [800, 400, 320, 180] as [number, number, number, number] }, { t: 1.5, z: 1 }];
near(viewAt(keys, 0.5, f, ease).z, 1);
const mid = viewAt(keys, 1.5, f, ease);
assert.ok(mid.z > 1 && mid.z < 3.2);
near(viewAt(keys, 2.5, f, ease).z, 1);

// 6. EDL layout & cue extraction
const sampleEdl = {
  items: [
    { type: 'title' as const, dur: 3, title: ['A'] },
    { type: 'shot' as const, src: 'x.mp4', size: [1920, 1080] as [number, number], in: 2, out: 6, speed: 2, cam: keys },
    { type: 'step' as const, dur: 1.5, title: ['B'] },
    { type: 'shot' as const, src: 'y.png', size: [100, 100] as [number, number], dur: 2, enter: 'fade' as const },
  ],
};
const l = layout(sampleEdl);
assert.deepEqual(l.map((i) => [i.from, i.to]), [[0, 3], [3, 5], [4.5, 6], [5.5, 7.5]]);
assert.equal(l[2].step, 1);
const c = cues(sampleEdl);
assert.deepEqual(c.map((x) => x.role), ['text', 'move', 'move', 'tick']);
near(c[1].t, 3 + 1 + 0.45);

// 7. Cursor glide: teleports (>120 px) turn into 0.45 s eased glides landing on the target timestamp
const g = glide([[0, 0, 0], [2, 1000, 0], [2.01, 1002, 0]]);
assert.equal(g[0][0], 0);
near(g[1][0], 2 - 0.45);
assert.ok(g.some((p) => p[1] > 400 && p[1] < 600 && p[0] > 1.6 && p[0] < 2));
assert.deepEqual(g[g.length - 1], [2.01, 1002, 0]);
assert.ok(g.every((p, i) => i === 0 || p[0] >= g[i - 1][0]));

// 8. Smooth-move invariants at 30 & 60 fps: monotonicity + bounded jerk (<= 0.4 * peak) + zero endpoint velocity
assert.ok(camEase(0) === 0 && camEase(1) === 1 && camEase(0.001) < 0.001 && camEase(0.999) > 0.999);
const SMOOTH = 0.4;
const edlFiles = process.argv.slice(2).length
  ? process.argv.slice(2)
  : [path.resolve(import.meta.dirname, 'example-edl.json')];

let moves = 0;
for (const file of edlFiles) {
  const e: Edl = JSON.parse(readFileSync(file, 'utf8'));
  const name = path.basename(file);
  for (const it of e.items) {
    if (it.type !== 'shot' || !it.cam) continue;
    const sh = it as Shot;
    const fr = frameFor(...mediaSize(sh));
    const cam = sh.cam!;
    cam.forEach((k, i) => {
      if (i === 0 && k.t <= 0.01) return;
      const end = Math.min(k.t + (k.move ?? MOVE), cam[i + 1]?.t ?? Infinity);
      for (const fps of [30, 60]) {
        const vs = [];
        for (let n = Math.ceil(k.t * fps - 1e-9); n <= Math.floor(end * fps + 1e-9); n++) {
          vs.push(viewAt(cam, n / fps, fr));
        }
        const chans: [string, number[]][] = [
          ['x', vs.map((v) => v.x)],
          ['y', vs.map((v) => v.y)],
          ['log z', vs.map((v) => Math.log(v.z))],
        ];
        for (const [ch, s] of chans) {
          const d = s.slice(1).map((v, j) => v - s[j]);
          const peak = Math.max(...d.map(Math.abs));
          if (Math.abs(s[s.length - 1] - s[0]) < (ch === 'log z' ? 1e-3 : 0.5)) continue;
          const at = `${name} ${sh.src}@${sh.in ?? 0} cam[${i}] ${ch} at ${fps} fps`;
          const dir = Math.sign(s[s.length - 1] - s[0]);
          assert.ok(d.every((x) => x * dir >= -1e-9 * peak), `${at}: reverses (${d.map((x) => x.toFixed(2)).join(' ')})`);
          const jerk = Math.max(...d.slice(1).map((x, j) => Math.abs(x - d[j])));
          assert.ok(jerk <= SMOOTH * peak, `${at}: speed jumps ${jerk.toFixed(3)} per frame vs peak step ${peak.toFixed(3)}`);
        }
      }
      moves++;
    });
  }
}
assert.ok(moves >= 8, `only ${moves} camera moves found`);
console.log(`camera + edl + glide + smooth moves (${moves}): ok`);
