#!/usr/bin/env python3
"""Grab one frame of a video clip (or still image) with a labelled 100 px grid for reading EDL coordinates.

Usage:
  python3 grid.py <clip-or-image> [seconds=0] [out.png]

Coordinates are source pixels, matching EDL `crop`, `box`, `at`, and `redact`.
Requires: opencv-python, numpy, ffmpeg.
"""
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np

if len(sys.argv) < 2:
    sys.exit("Usage: python3 grid.py <clip-or-image> [seconds=0] [out.png]")

src = sys.argv[1]
t = float(sys.argv[2]) if len(sys.argv) > 2 else 0.0
out = Path(sys.argv[3]) if len(sys.argv) > 3 else Path.cwd() / "qa" / "grid" / f"{Path(src).stem}@{t:g}.png"
out.parent.mkdir(parents=True, exist_ok=True)

if src.lower().endswith((".png", ".jpg", ".jpeg", ".webp")):
    img = cv2.imread(src)
else:
    raw = subprocess.run(
        ["ffmpeg", "-loglevel", "error", "-ss", str(t), "-i", src, "-frames:v", "1", "-f", "image2pipe", "-c:v", "png", "-"],
        capture_output=True,
        check=True,
    ).stdout
    img = cv2.imdecode(np.frombuffer(raw, np.uint8), cv2.IMREAD_COLOR)

assert img is not None, f"no frame from {src} at {t}"
h, w = img.shape[:2]
ov = img.copy()
for x in range(0, w, 100):
    cv2.line(ov, (x, 0), (x, h), (0, 0, 255), 1)
for y in range(0, h, 100):
    cv2.line(ov, (0, y), (w, y), (0, 0, 255), 1)
img = cv2.addWeighted(ov, 0.45, img, 0.55, 0)
for x in range(0, w, 100):
    cv2.putText(img, str(x), (x + 3, 14), cv2.FONT_HERSHEY_SIMPLEX, 0.42, (0, 0, 200), 1, cv2.LINE_AA)
for y in range(100, h, 100):
    cv2.putText(img, str(y), (3, y + 14), cv2.FONT_HERSHEY_SIMPLEX, 0.42, (0, 0, 200), 1, cv2.LINE_AA)
cv2.imwrite(str(out), img)
print(out, f"{w}x{h}")
