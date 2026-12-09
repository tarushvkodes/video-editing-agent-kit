# Camera Math, Easing & Motion Invariants

Reference implementation: `kits/screen-studio-camera/camera.ts`, `kits/screen-studio-camera/camera.test.ts`, `kits/screen-studio-camera/edl.ts`, and `kits/motion-tokens/motion-tokens.ts`.

## 1. Approved Easing Curves & Springs

### Screen Studio Camera Curve (`camera.ts`)
- **`camEase = cubic-bezier(0.4, 0, 0.2, 1)`**
  - Zero velocity at both ends (no start/stop jolt), moves decisively early (88% done by `0.6t`), peak speed `2.7×` average, long soft settle.
  - Default move duration: `0.75–1.0 s` for overview↔zoom; `0.55–0.70 s` for short hops.
- Avoid symmetric `smootherstep` (`6t^5 - 15t^4 + 10t^3`) for zooms—it feels sluggish on takeoff and abruptly flat/linear in the middle.

### High-Energy Motion-Graphics Curves & Springs (`motion-tokens.ts`)
```ts
export const ease = {
  out:   Easing.bezier(0.16, 1, 0.3, 1),    // arrivals: hard accel, long crisp landing
  inOut: Easing.bezier(0.65, 0, 0.35, 1),   // card moves, layout shifts
  in:    Easing.bezier(0.7, 0, 0.84, 0),    // exits
  back:  Easing.bezier(0.34, 1.56, 0.64, 1),// playful pops / badges
};

export const SPRING = {
  snap: { damping: 18, stiffness: 240, mass: 0.6 },
  pop:  { damping: 10, stiffness: 320, mass: 0.55 },
  tick: { damping: 12, stiffness: 420, mass: 0.4 },
  soft: { damping: 24, stiffness: 110, mass: 1 },
};
```

## 2. Fixed-Point Optical Zoom (Zero Curved Drift, Zero Clamp Kinks)

Two bugs recur in naive zoom pipelines and are permanently eliminated by this pattern:
1. **Per-frame clamping bug:** Clamping `(cx, cy)` on every intermediate frame of a zoom forces the camera to lock onto dead center whenever `W / z ≈ cardWidth`, then drag linearly along the clamp boundary and reverse direction when crossing the threshold. **Rule: clamp ONLY keyframe start and target views (`clampView`), NEVER intermediate frames.**
2. **Linear pan + log zoom mismatch:** Interpolating `(cx, cy)` linearly while interpolating `log(z)` bends the focal point along an S-arc. **Rule: interpolate around the move's fixed point (`between()`):**

```ts
export const between = (a: View, b: View, p: number): View => {
  const z = Math.exp(Math.log(a.z) * (1 - p) + Math.log(b.z) * p);
  if (Math.abs(b.z - a.z) < 1e-3) {
    return { z, x: a.x + (b.x - a.x) * p, y: a.y + (b.y - a.y) * p };
  }
  const fx = (a.x * a.z - b.x * b.z) / (a.z - b.z);
  const fy = (a.y * a.z - b.y * b.z) / (a.z - b.z);
  return { z, x: fx - ((fx - a.x) * a.z) / z, y: fy - ((fy - a.y) * a.z) / z };
};
```

- **Interrupting a running move:** If key `i` fires while move `i-1` is still running, compute `start = viewAt(keys.slice(0, i), k.t, f, ease)` so the camera never jumps.
- **Box framing (`framing()`):** Fit a target UI box `[bx, by, bw, bh]` to `FILL = 0.82` of the viewport, capped at `MAXZ = 3.2` (use `1.3–1.6×` for whole windows/tables, `2.0–3.0×` for single fields, tooltips, or toast notifications).

## 3. Mandatory Smooth-Move Unit Test (`camera.test.ts`)

Before rendering any Screen Studio or camera-driven edit, assert on EVERY move in the EDL at both `30 fps` and `60 fps`:
1. **Monotonicity:** Each channel (`x`, `y`, `log z`) moves in one direction only—no sign reversal (`d * dir >= -1e-9 * peak`).
2. **Bounded jerk:** No frame-to-frame velocity jump exceeds `0.4 * peak` (`max(|d[j+1] - d[j]|) <= 0.4 * peak`).
3. **Zero endpoint velocity:** `camEase(0) === 0`, `camEase(1) === 1`, `camEase(0.001) < 0.001`, `camEase(0.999) > 0.999`.

## 4. Compositing, Motion Blur & Cursor Polish

- **Continuous resampling (no integer stepping):** In Remotion, keep `cssTransform(v)` subpixel float (`translate(W/2 - x*z, H/2 - y*z) scale(z)` on `transformOrigin: 0 0`). If ever rendering in Python/OpenCV, never step `cv2.resize(..., (round(SRC_W * s), ...))` across zoom frames or flip `INTER_AREA ↔ INTER_CUBIC` mid-move; use continuous mipmapped/supersampled warps.
- **Motion blur on moves only:**
  ```tsx
  if (!blur || !(moving(cam, t) || moving(cam, t - 1 / fps))) return <ShotView shot={shot} />;
  return <CameraMotionBlur samples={6} shutterAngle={180}><ShotView shot={shot} /></CameraMotionBlur>;
  ```
  Held frames render once with full sharpness; camera moves get silky shutter motion blur.
- **Cursor smoothing & click rings:**
  - Turn agent cursor teleports (`> 120 px`) into `0.45 s` cubic ease-in-out glides landing right on the click (`glide()`).
  - Apply time-symmetric Gaussian smoothing (`sigma = 0.07 s`) to hand-recorded pointer tracks (removes jitter with zero trailing lag).
  - Scale cursor by `1 / (scale * sqrt(z))` so it grows gently with zoom without becoming huge; render a `0.55 s` cubic-out hairline ring on clicks and a subtle `12%` press dip.
- **Card move (signature presentation/explainer transition):** Full-frame presenter shot eases (`inOut`) into a rounded card docked on the left while motion graphics build cleanly in the freed right-side canvas. Keep all tracked speaker tags inside the camera wrapper so they ride the transition without detaching.
- **Pacing & speed-ups:** Prefer smooth speed ramps (`1× → 2.5× → 1×` over ~0.3 s) over abrupt speed jumps during silent loading waits; always finish zoom-outs before tab switches; stay in overview while windows are being dragged.
