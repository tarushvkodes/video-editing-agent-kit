"""Mix the film's soundtrack from the EDL's cues: a music bed with ducking + the earshot kit's takes on cue times.

usage: <earshot venv python> -I audio/mix.py CUES.json OUT.wav [--lufs -16] [--duck 3.5] [--card-lift 4]
CUES.json comes from `node film/scripts/edl.ts cues <edl>`, so sound and picture share one layout.

Ducking, two kinds:
- by section: the bed sits at musicDb under footage and comes up --card-lift dB under title / step / end cards;
- sidechain: the effects bus pushes the bed down by up to --duck dB (10 ms attack, 350 ms release), so a click or a
  camera move never fights the music.
Writes OUT.wav (48 kHz, 24-bit) and OUT.cues.json ({t,label} for `earshot timeline --cues`).
"""
import argparse
import json
from pathlib import Path

import numpy as np
import pyloudnorm as pyln
import soundfile as sf
import soxr

SR = 48000
ROOT = Path(__file__).resolve().parent.parent
BED_REF = -20.0
CEIL_DB = -2.0  # sample-peak ceiling; the AAC encode then stays under -1 dBTP


def smooth_step(n_ramp, a, b, n):
    """per-sample gain stepping from a to b over n_ramp samples, length n"""
    r = np.linspace(0, 1, n_ramp)
    return a + (b - a) * (r * r * (3 - 2 * r))


def section_gain(sections, n, lift_db, ramp_s=0.8):
    lift = np.zeros(n)
    for s in sections:
        if s['type'] == 'shot':
            continue
        i0, i1 = int(s['from'] * SR), min(n, int(s['to'] * SR))
        lift[i0:i1] = lift_db
    # ease every edge (a centred moving average of the step is an S-ramp)
    k = int(ramp_s * SR)
    c = np.cumsum(np.concatenate([np.full(k, lift[0]), lift, np.full(k, lift[-1])]))
    lift = (c[2 * k:2 * k + n] - c[:n]) / (2 * k)
    return 10 ** (lift / 20)


def sidechain(fx, duck_db, attack=0.010, release=0.350):
    hop = SR // 1000  # follow the envelope at 1 kHz, then hold it per sample
    n = len(fx)
    blocks = np.abs(fx[: n - n % hop]).max(axis=1).reshape(-1, hop).max(axis=1)
    a = np.exp(-1 / (attack * 1000))
    r = np.exp(-1 / (release * 1000))
    out = np.empty_like(blocks)
    e = 0.0
    for i, x in enumerate(blocks):
        e = a * e + (1 - a) * x if x > e else r * e + (1 - r) * x
        out[i] = e
    env = np.concatenate([np.repeat(out, hop), np.full(n % hop, out[-1] if len(out) else 0.0)])
    amt = np.clip(env / 0.05, 0, 1)  # full duck once the bus reaches about -26 dBFS
    return 10 ** (-duck_db * amt / 20)


def limiter(x, ceil_db=CEIL_DB, hold_ms=6, release_ms=80):
    """Lookahead peak limiter at 1 ms resolution: gain dips just before a peak, recovers over release_ms."""
    hop = SR // 1000
    n = len(x)
    pad = (-n) % hop
    peaks = np.abs(np.concatenate([x, np.zeros((pad, x.shape[1]))])).max(axis=1).reshape(-1, hop).max(axis=1)
    need = np.minimum(1.0, 10 ** (ceil_db / 20) / np.maximum(peaks, 1e-9))
    held = np.array([need[max(0, i - hold_ms):i + hold_ms + 1].min() for i in range(len(need))])
    r = np.exp(-1 / release_ms)
    g = np.empty_like(held)
    e = 1.0
    for i, v in enumerate(held):
        e = v if v < e else r * e + (1 - r) * v
        g[i] = e
    gs = np.interp(np.arange(n + pad), np.arange(len(g)) * hop + hop / 2, g)[:n]
    return x * np.minimum(gs, np.repeat(need, hop)[:n])[:, None], 20 * np.log10(g.min())


def load_bed(path, n):
    y, sr = sf.read(path, always_2d=True)
    if y.shape[1] == 1:
        y = np.repeat(y, 2, axis=1)
    y = y[:, :2]
    if sr != SR:
        y = soxr.resample(y, sr, SR)
    loud = np.flatnonzero(np.abs(y).max(axis=1) > 10 ** (-40 / 20))
    y = y[max(0, loud[0] - int(0.02 * SR)):] if len(loud) else y  # start on the music, not the file's lead-in
    if len(y) < n:  # loop with a 2 s crossfade
        xf = 2 * SR
        out = y.copy()
        while len(out) < n:
            w = np.linspace(0, 1, xf)[:, None]
            out = np.concatenate([out[:-xf], out[-xf:] * (1 - w) + y[:xf] * w, y[xf:]])
        y = out
    y = y[:n].copy()
    meter = pyln.Meter(SR)
    y *= 10 ** ((BED_REF - meter.integrated_loudness(y)) / 20)  # musicDb is relative to the bed at BED_REF LUFS
    fi, fo = int(0.3 * SR), int(3.0 * SR)
    y[:fi] *= (np.sin(0.5 * np.pi * np.arange(fi) / fi) ** 2)[:, None]
    y[-fo:] *= (np.cos(0.5 * np.pi * np.arange(fo) / fo) ** 2)[:, None]
    return y


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('cues')
    ap.add_argument('out')
    ap.add_argument('--lufs', type=float, default=-16.0)
    ap.add_argument('--duck', type=float, default=3.5)
    ap.add_argument('--card-lift', type=float, default=4.0)
    ap.add_argument('--kit', default=str(ROOT / 'audio' / 'kit'))
    a = ap.parse_args()

    spec = json.loads(Path(a.cues).read_text())
    n = int(round(spec['duration'] * SR))
    lock = json.loads((Path(a.kit) / 'kit.lock.json').read_text())

    fx = np.zeros((n, 2))
    used, placed = {}, []
    for c in spec['cues']:
        role = lock['roles'].get(c['role'])
        if role is None:
            raise SystemExit(f"mix: cue role {c['role']!r} at {c['t']:.2f}s is not in the kit ({', '.join(lock['roles'])})")
        takes = role['takes']
        take = takes[used.get(c['role'], 0) % len(takes)]
        used[c['role']] = used.get(c['role'], 0) + 1
        y, sr = sf.read(Path(a.kit) / take['file'], always_2d=True)
        assert sr == SR, f"{take['file']}: {sr} Hz"
        if y.shape[1] == 1:
            y = np.repeat(y, 2, axis=1)
        sync = take['peak_s'] if role['align'] == 'peak' else take['onset_s']
        i0 = int(round((c['t'] - sync) * SR))
        j0, j1 = max(0, i0), min(n, i0 + len(y))
        if j1 > j0:
            fx[j0:j1] += y[j0 - i0:j1 - i0] * 10 ** (role['level_db'] / 20)
            placed.append({'t': round(c['t'], 3), 'label': f"{c['role']}: {c['label']}"})

    mix = fx.copy()
    music = spec.get('music')
    if music and (ROOT / music).exists():
        bed = load_bed(ROOT / music, n) * 10 ** ((spec.get('musicDb') if spec.get('musicDb') is not None else -4) / 20)
        bed *= (section_gain(spec['sections'], n, a.card_lift) * sidechain(fx, a.duck))[:, None]
        mix += bed
    else:
        print(f'mix: no music bed ({music} not found)')

    meter = pyln.Meter(SR)
    for _ in range(3):  # gain to target, limit, re-measure (limiting lowers loudness a little)
        mix *= 10 ** ((a.lufs - meter.integrated_loudness(mix)) / 20)
        mix, gr = limiter(mix)
    peak = 20 * np.log10(np.max(np.abs(mix)) + 1e-12)
    print(f'mix: limiter max gain reduction {-gr:.1f} dB')
    sf.write(a.out, mix, SR, subtype='PCM_24')
    Path(a.out).with_suffix('.cues.json').write_text(json.dumps(placed, indent=1))
    print(f'wrote {a.out}: {len(placed)} cues, {meter.integrated_loudness(mix):.1f} LUFS, peak {peak:.1f} dBFS')


if __name__ == '__main__':
    main()
