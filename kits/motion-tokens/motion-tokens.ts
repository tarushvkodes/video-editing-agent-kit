// Reusable Remotion motion tokens: decisive ease-in/ease-out curves, calibrated spring presets,
// and flat hard-shadow card primitives (no blur-slop or purple-aurora glows).
import { useId, type CSSProperties } from 'react';
import { Easing, interpolate, spring, useVideoConfig, type SpringConfig } from 'remotion';

export const FPS = 30;
export const W = 1920;
export const H = 1080;

export const ease = {
  out: Easing.bezier(0.16, 1, 0.3, 1),     // arrivals: hard accel, long crisp landing
  inOut: Easing.bezier(0.65, 0, 0.35, 1),  // card moves, layout shifts
  in: Easing.bezier(0.7, 0, 0.84, 0),      // exits
  back: Easing.bezier(0.34, 1.56, 0.64, 1),// playful pops / badges
};

export const SPRING = {
  snap: { damping: 18, stiffness: 240, mass: 0.6 },
  pop: { damping: 10, stiffness: 320, mass: 0.55 },
  tick: { damping: 12, stiffness: 420, mass: 0.4 },
  soft: { damping: 24, stiffness: 110, mass: 1 },
} satisfies Record<string, Partial<SpringConfig>>;

export const sec = (s: number, fps = FPS) => Math.round(s * fps);

export const sp = (frame: number, config: Partial<SpringConfig>, fps = FPS) =>
  frame <= 0 ? 0 : spring({ frame, fps, config });

export const CLAMP = { extrapolateLeft: 'clamp', extrapolateRight: 'clamp' } as const;

export const ramp = (frame: number, from: number, to: number, easing: (t: number) => number = ease.out) =>
  interpolate(frame, [from, to], [0, 1], { ...CLAMP, easing });

export const exitRamp = (frame: number, durationInFrames: number, len: number) =>
  ramp(frame, durationInFrames - len, durationInFrames, ease.in);

export const mix = (a: number, b: number, t: number) => a + (b - a) * t;

export const alpha = (hex: string, a: number) => {
  const m = /^#([0-9a-f]{6})$/i.exec(hex);
  if (!m) return hex;
  const n = parseInt(m[1], 16);
  return `rgba(${(n >> 16) & 255},${(n >> 8) & 255},${n & 255},${a})`;
};

/** Hard offset drop shadow (zero blur) for crisp flat card styling. */
export const hardShadow = (offset = 6, ink = '#1A211F') => `${offset}px ${offset}px 0 ${ink}`;

/** Flat sticker card: solid fill, ink border, hard offset shadow. */
export const stickerCard = (
  fill = '#FFFDF7',
  ink = '#1A211F',
  border = 3,
  offset = 6,
  radius = 24,
): CSSProperties => ({
  background: fill,
  border: `${border}px solid ${ink}`,
  borderRadius: radius,
  boxShadow: hardShadow(offset, ink),
  boxSizing: 'border-box',
});

export const useSvgId = (prefix: string) => `${prefix}${useId().replace(/[^a-zA-Z0-9]/g, '')}`;

/** Duration of the enclosing <Sequence> (Remotion scopes useVideoConfig to it). */
export const useSequenceDuration = () => useVideoConfig().durationInFrames;
