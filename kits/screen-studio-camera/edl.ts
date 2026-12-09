// The edit decision list (EDL) and its timeline. Pure TS (no Remotion imports) so scripts can run it in
// plain Node to validate an EDL and export sound cues: picture and sound always share this one layout.

export type Box = [number, number, number, number]; // x, y, w, h in media px (after crop)

// A camera keyframe. At shot time `t` (output seconds from the shot's start) the camera starts moving to this
// framing and arrives `move` seconds later, then holds. `box`: frame this region (zoom fits it, max 3.2x).
// `z` + `at`: explicit zoom about a media point. Neither: the full shot.
export type CamKey = { t: number; box?: Box; z?: number; at?: [number, number]; move?: number; quiet?: boolean };

export type Cursor = {
  src: string; // JSON from kits/capture/cursorlog (or a Playwright log): { points: [t,x,y][], clicks: t[] } in source px / s
  mode: 'overlay' | 'rings'; // overlay: draw a smoothed cursor (footage has none); rings: click emphasis only
  offset?: number; // seconds added to the track's times to line it up with the footage
  origin?: [number, number]; // track px that map to the media's (0,0) before crop (e.g. a window capture)
};

export type Label = { text: string; meta?: string; t: number; dur: number; corner?: 'bl' | 'br' | 'tl' | 'tr' };

export type Shot = {
  type: 'shot';
  src: string; // under film/public, e.g. "raw/demo/take-01.mp4" or a still "raw/demo/slide-01.png"
  size: [number, number]; // the source's pixel size (from ffprobe)
  crop?: Box; // in source px; media size becomes crop w x h
  in?: number; // source seconds (video)
  out?: number;
  speed?: number; // playback rate; 1 = real time
  dur?: number; // output seconds; required for stills, overrides (out-in)/speed for video
  cam?: CamKey[];
  cursor?: Cursor;
  label?: Label;
  redact?: { box: Box; from?: number; to?: number }[]; // cover media regions with opaque flat blocks (shot time); rides the camera
  sfx?: { t: number; role: string }[]; // extra sound cues, shot time
  enter?: 'cut' | 'fade';
  note?: string; // editor's note, ignored
};

export type Card = { type: 'title' | 'end' | 'step'; dur: number; title: string[]; sub?: string; enter?: 'cut' | 'fade'; note?: string };

export type Item = Shot | Card;
// motionBlur: blur shots only while the camera moves (CameraMotionBlur: samples per frame, shutter angle in degrees;
// true = 6 samples, 180°). Off by default; it multiplies the render cost of moving frames by the sample count.
export type Edl = { fps?: number; items: Item[]; audio?: { music?: string; musicDb?: number }; motionBlur?: boolean | { samples?: number; shutter?: number } };
export type Placed = Item & { from: number; to: number; index: number; step?: number; steps?: number };

export const XF = 0.5; // crossfade length, s
export const MOVE = 1.0; // default camera move, s

export const mediaSize = (s: Shot): [number, number] => (s.crop ? [s.crop[2], s.crop[3]] : s.size);
export const shotDur = (s: Shot) => s.dur ?? ((s.out ?? 0) - (s.in ?? 0)) / (s.speed ?? 1);

export const layout = (edl: Edl): Placed[] => {
  const out: Placed[] = [];
  const steps = edl.items.filter((i) => i.type === 'step').length;
  let step = 0;
  let t = 0;
  edl.items.forEach((it, index) => {
    const dur = it.type === 'shot' ? shotDur(it) : it.dur;
    const enter = it.enter ?? (it.type === 'shot' ? 'cut' : 'fade');
    const from = index === 0 ? 0 : enter === 'fade' ? t - XF : t;
    if (it.type === 'step') step++;
    out.push({ ...it, from, to: from + dur, index, ...(it.type === 'step' ? { step, steps } : {}) });
    t = from + dur;
  });
  return out;
};

export const duration = (edl: Edl) => {
  const l = layout(edl);
  return l.length ? l[l.length - 1].to : 1;
};

// Sound cues in film seconds. Roles are earshot kit roles (audio/kit.json).
export type Cue = { t: number; role: string; label: string };

export const cues = (edl: Edl, tracks: Record<string, { clicks: number[] }> = {}): Cue[] => {
  const c: Cue[] = [];
  for (const it of layout(edl)) {
    if (it.type === 'title' || it.type === 'end') c.push({ t: it.from + 0.6, role: 'text', label: `${it.type} ${it.index}` });
    if (it.type === 'step') c.push({ t: it.from + XF, role: 'tick', label: `step ${it.step}` });
    if (it.type !== 'shot') continue;
    (it.cam ?? []).forEach((k, i) => {
      if (i === 0 && k.t <= 0.01) return; // the shot's opening framing is not a move
      if (k.quiet) return;
      const m = k.move ?? MOVE;
      c.push({ t: it.from + k.t + m * 0.45, role: 'move', label: `cam ${it.index}.${i}` });
    });
    const tr = it.cursor ? tracks[it.cursor.src] : undefined;
    if (tr) {
      const sp = it.speed ?? 1;
      for (const ct of tr.clicks) {
        const s = (ct + (it.cursor!.offset ?? 0) - (it.in ?? 0)) / sp;
        if (s >= 0 && s < it.to - it.from) c.push({ t: it.from + s, role: 'click', label: `click ${it.index}` });
      }
    }
    for (const x of it.sfx ?? []) c.push({ t: it.from + x.t, role: x.role, label: `sfx ${it.index}` });
  }
  return c.sort((a, b) => a.t - b.t);
};
