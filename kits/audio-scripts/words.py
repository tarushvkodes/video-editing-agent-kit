#!/usr/bin/env python3
"""Merge whisper-cli (-ojf -ml 1) token JSON output into clean word-level spans.

Usage:
  python3 words.py whisper_out.json merged_words.json
"""
import argparse
import json
from pathlib import Path


def merge_tokens(data: dict) -> list[dict]:
    words: list[dict] = []
    for seg in data.get("transcription", []):
        for tok in seg.get("tokens", []):
            tx = tok.get("text", "")
            if tx.startswith("[_") or not tx.strip():
                continue
            start_s = tok["offsets"]["from"] / 1000.0
            if tx.startswith(" ") or not words:
                words.append({"t": tx.strip(), "s": start_s})
            else:
                words[-1]["t"] += tx
    for i, w in enumerate(words):
        nxt = words[i + 1]["s"] if i + 1 < len(words) else w["s"] + 0.5
        w["e"] = round(min(nxt, w["s"] + 0.9), 2)
        w["s"] = round(w["s"], 2)
    return words


def main() -> None:
    ap = argparse.ArgumentParser(description="Merge whisper-cli token JSON into words")
    ap.add_argument("input_json", type=Path)
    ap.add_argument("output_json", type=Path)
    args = ap.parse_args()

    data = json.loads(args.input_json.read_text(encoding="utf-8"))
    words = merge_tokens(data)
    args.output_json.parent.mkdir(parents=True, exist_ok=True)
    args.output_json.write_text(json.dumps(words, indent=2) + "\n", encoding="utf-8")
    print(f"Merged {len(words)} words -> {args.output_json}")


if __name__ == "__main__":
    main()
