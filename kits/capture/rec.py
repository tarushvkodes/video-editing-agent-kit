#!/usr/bin/env python3
"""Record a macOS Retina screen take with a synchronized 125 Hz cursor & click log.

Compile cursorlog once first:
  mkdir -p bin && swiftc -O cursorlog.swift -o bin/cursorlog

Usage:
  python3 rec.py <project> <take> [--fps 30] [--screen 0] [--hide-cursor] [--out-dir ./raw]
  e.g. python3 rec.py demo 01-walkthrough -> raw/demo/01-walkthrough.mp4 + .cursor.json + .rec.json

Stop with Ctrl-C (or `kill -INT`). Requires Screen Recording permission for your terminal app.
- --hide-cursor: for automated/agent-driven takes (cursor teleports); Remotion draws a smoothed cursor via glide().
- Default (cursor shown): leave the real cursor in and add click rings in Remotion (mode: "rings").
Set REC_TEST=1 to dry-run the plumbing with a test pattern instead of the live screen.
"""
import argparse
import json
import os
import re
import signal
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
up = lambda: time.clock_gettime(time.CLOCK_UPTIME_RAW)  # noqa: E731  same mach clock as NSProcessInfo.systemUptime

ap = argparse.ArgumentParser()
ap.add_argument("project")
ap.add_argument("take")
ap.add_argument("--fps", type=int, default=30)
ap.add_argument("--screen", default="0")
ap.add_argument("--out-dir", type=Path, default=Path.cwd() / "raw")
ap.add_argument("--cursorlog", type=Path, default=HERE / "bin" / "cursorlog")
ap.add_argument(
    "--hide-cursor",
    action="store_true",
    help='leave the cursor out of the video (EDL cursor mode "overlay" draws it)',
)
a = ap.parse_args()

if not a.cursorlog.exists():
    sys.exit(f"rec: missing {a.cursorlog}; compile it with: mkdir -p {a.cursorlog.parent} && swiftc -O {HERE / 'cursorlog.swift'} -o {a.cursorlog}")

d = a.out_dir / a.project
d.mkdir(parents=True, exist_ok=True)
mkv, mp4 = d / f"{a.take}.mkv", d / f"{a.take}.mp4"
cur, meta = d / f"{a.take}.cursor.json", d / f"{a.take}.rec.json"
if mp4.exists():
    sys.exit(f"rec: {mp4} exists; pick a new take name (never overwrite a take)")

test = os.environ.get("REC_TEST") == "1"
src = (
    ["-re", "-f", "lavfi", "-i", f"testsrc2=size=1512x982:rate={a.fps}"]
    if test
    else [
        "-f",
        "avfoundation",
        "-capture_cursor",
        "0" if a.hide_cursor else "1",
        "-capture_mouse_clicks",
        "0",
        "-framerate",
        str(a.fps),
        "-pixel_format",
        "nv12",
        "-i",
        f"Capture screen {a.screen}:none",
    ]
)
enc = [
    "-c:v",
    "h264_videotoolbox",
    "-b:v",
    "45M",
    "-maxrate",
    "60M",
    "-bufsize",
    "90M",
    "-profile:v",
    "high",
    "-pix_fmt",
    "yuv420p",
    "-g",
    str(a.fps * 2),
    "-fps_mode",
    "cfr",
    "-r",
    str(a.fps),
    "-flush_packets",
    "1",
]

logger = subprocess.Popen([str(a.cursorlog), str(cur)])
launch = up()
ff = subprocess.Popen(
    ["ffmpeg", "-hide_banner", "-y", *src, *enc, str(mkv)],
    stdin=subprocess.PIPE,
    stderr=subprocess.PIPE,
    text=True,
)
print(f"rec: recording {mkv.name} ... Ctrl-C to stop", file=sys.stderr)
log = []
stop = False


def on_int(*_):
    global stop
    stop = True


signal.signal(signal.SIGINT, on_int)
signal.signal(signal.SIGTERM, on_int)
os.set_blocking(ff.stderr.fileno(), False)
while ff.poll() is None and not stop:
    line = ff.stderr.readline()
    if line:
        log.append(line)
    else:
        time.sleep(0.05)
if ff.poll() is None:
    ff.stdin.write("q")
    ff.stdin.flush()
    ff.wait(30)
os.set_blocking(ff.stderr.fileno(), True)
log.append(ff.stderr.read() or "")
logger.send_signal(signal.SIGINT)
logger.wait(10)
text = "".join(log)
if ff.returncode not in (0, 255) or not mkv.exists():
    sys.exit(f"rec: ffmpeg failed ({ff.returncode}):\n{text[-2000:]}")

subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(mkv), "-c", "copy", "-movflags", "+faststart", str(mp4)], check=True)
mkv.unlink()
probe = json.loads(
    subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height:format=duration", "-of", "json", str(mp4)],
        capture_output=True,
        text=True,
        check=True,
    ).stdout
)
w, h, dur = probe["streams"][0]["width"], probe["streams"][0]["height"], float(probe["format"]["duration"])

# Align cursor log to video time: video time = host time - first frame's host time.
m = re.search(r"Input #0, avfoundation.*?start: ([\d.]+)", text, re.S)
start = float(m.group(1)) if m else None
estimated = start is None or not (launch - 1 < start < launch + 10)
if estimated:
    start = launch + 0.5
track = json.loads(cur.read_text())
shift = track["t0"] - start
track["points"] = [[round(t + shift, 3), x, y] for t, x, y in track["points"] if 0 <= t + shift <= dur]
track["clicks"] = [round(t + shift, 3) for t in track["clicks"] if 0 <= t + shift <= dur]
track["clock"] = "video"
track["shift_estimated"] = estimated
cur.write_text(json.dumps(track))
meta.write_text(
    json.dumps(
        {
            "take": a.take,
            "cursor_in_video": not a.hide_cursor,
            "size": [w, h],
            "duration": dur,
            "fps": a.fps,
            "launch_uptime": launch,
            "first_frame_uptime": start,
            "cursor_shift_s": shift,
            "shift_estimated": estimated,
            "test_pattern": test,
        },
        indent=2,
    )
)
print(
    f'rec: {mp4} {w}x{h} {dur:.1f}s, {len(track["clicks"])} clicks'
    + (" (cursor sync ESTIMATED: check the first click ring in the edit)" if estimated else ""),
    file=sys.stderr,
)
print(
    json.dumps(
        {
            "type": "shot",
            "src": f"raw/{a.project}/{mp4.name}",
            "size": [w, h],
            "in": 0,
            "out": round(dur, 2),
            "cursor": {"src": f"raw/{a.project}/{cur.name}", "mode": "overlay" if a.hide_cursor else "rings"},
            "cam": [{"t": 0}],
        }
    )
)
