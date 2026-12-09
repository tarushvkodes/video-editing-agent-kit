#!/usr/bin/env python3
"""CTC forced alignment (torchaudio WAV2VEC2_ASR_BASE_960H) for kinetic word-level captions.

Why: Whisper DTW word offsets drift 0.4-1.4 s. Draft with whisper-cli, fix proper nouns/acronyms
in plain text, then run wav2vec2 CTC forced alignment for frame-accurate word timestamps.

Usage:
  ~/vidwork/tools/align/bin/python align.py audio.wav transcript.txt out.json [--spoken spoken.json]

Optional emphasis prefixes in transcript.txt:
  *word -> emph="accent", ~word -> emph="brand", +word -> emph="fact", ^word -> emph="hi"
"""
import argparse
import json
import re
from pathlib import Path

import numpy as np
import soundfile as sf
import torch
import torchaudio
from scipy.signal import resample_poly

EMPH = {"*": "accent", "~": "brand", "+": "fact", "^": "hi"}
DEFAULT_SPOKEN = {
    "TOS": "TEE OH ESS",
    "HTML": "AYCH TEE EM EL",
    "CSS": "SEE ESS ESS",
    "API": "AY PEE EYE",
    "APIs": "AY PEE EYES",
    "Nodejs": "NODE JAY ESS",
    "AI": "AY EYE",
    "UI": "YOU EYE",
    "CLI": "SEE EL EYE",
    "MCP": "EM SEE PEE",
    "A": "AY",
    "B": "BEE",
}


def parse_words(text: str, spoken_map: dict[str, str]) -> list[dict]:
    out = []
    for raw in text.split():
        emph = EMPH.get(raw[0])
        disp = raw[1:] if emph else raw
        core = re.sub(r"[^A-Za-z']", "", disp)
        spoken = spoken_map.get(core, core).upper().replace(" ", "|")
        cleaned = re.sub(r"[^A-Z'|]", "", spoken)
        if not cleaned:
            continue
        out.append({"t": disp, "emph": emph, "spoken": cleaned})
    return out


def align_audio(audio_path: Path, transcript_text: str, spoken_map: dict[str, str]) -> list[dict]:
    x, sr = sf.read(str(audio_path), always_2d=False)
    if x.ndim > 1:
        x = x.mean(axis=1)
    if sr != 16000:
        g = int(np.gcd(sr, 16000))
        x = resample_poly(x, 16000 // g, sr // g)
    x = x.astype(np.float32)

    bundle = torchaudio.pipelines.WAV2VEC2_ASR_BASE_960H
    model = bundle.get_model().eval()
    labels = bundle.get_labels()
    idx = {c: i for i, c in enumerate(labels)}

    words = parse_words(transcript_text, spoken_map)
    if not words:
        raise SystemExit("align: transcript contains no alignable words")

    with torch.inference_mode():
        emissions, _ = model(torch.from_numpy(x)[None])
        emissions = torch.log_softmax(emissions, -1)

    tokens: list[int] = []
    owner: list[int] = []
    for wi, w in enumerate(words):
        for ch in w["spoken"]:
            if ch == "|":
                tokens.append(idx["|"])
                owner.append(-1)
            else:
                tokens.append(idx[ch])
                owner.append(wi)
        tokens.append(idx["|"])
        owner.append(-1)
    tokens = tokens[:-1]
    owner = owner[:-1]

    ali, scores = torchaudio.functional.forced_align(emissions, torch.tensor([tokens]), blank=0)
    spans = torchaudio.functional.merge_tokens(ali[0], scores[0].exp())
    assert len(spans) == len(tokens), f"span count mismatch: {len(spans)} != {len(tokens)}"

    ratio = len(x) / emissions.shape[1] / 16000.0
    for w in words:
        w["s"] = None
        w["e"] = 0.0
    conf: dict[int, list[float]] = {}
    for sp, o in zip(spans, owner):
        if o < 0:
            continue
        w = words[o]
        s, e = sp.start * ratio, sp.end * ratio
        w["s"] = s if w["s"] is None else min(w["s"], s)
        w["e"] = max(w["e"], e)
        conf.setdefault(o, []).append(float(sp.score))

    res: list[dict] = []
    for i, w in enumerate(words):
        c = round(float(np.mean(conf[i])), 2)
        s = round(float(w["s"]), 3)
        e = round(float(w["e"]), 3)
        # Guard against zero-confidence words parked >0.5 s away in silence
        if c < 0.05 and res and (s - res[-1]["e"]) > 0.5:
            dur = max(0.08, min(0.35, e - s))
            s = round(res[-1]["e"] + 0.02, 3)
            e = round(s + dur, 3)
        item = {"t": w["t"], "s": s, "e": e, "c": c}
        if w["emph"]:
            item["emph"] = w["emph"]
        res.append(item)
    return res


def main() -> None:
    ap = argparse.ArgumentParser(description="Force-align transcript words to audio with wav2vec2 CTC")
    ap.add_argument("audio", type=Path)
    ap.add_argument("transcript", type=Path)
    ap.add_argument("output", type=Path)
    ap.add_argument("--spoken", type=Path, help="Optional JSON dict mapping acronyms/proper nouns to spoken spellings")
    args = ap.parse_args()

    spoken_map = dict(DEFAULT_SPOKEN)
    if args.spoken:
        spoken_map.update(json.loads(args.spoken.read_text(encoding="utf-8")))

    words = align_audio(args.audio, args.transcript.read_text(encoding="utf-8"), spoken_map)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(words, indent=2) + "\n", encoding="utf-8")

    low = [f"{w['t']}@{w['s']:.2f}({w['c']})" for w in words if w["c"] < 0.35]
    print(f"Aligned {len(words)} words ({words[0]['s']}s..{words[-1]['e']}s) -> {args.output}")
    if low:
        print("Low confidence (<0.35):", " ".join(low))


if __name__ == "__main__":
    main()
