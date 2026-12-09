#!/usr/bin/env bash
# Render a Remotion composition to PCM-in-MOV, then two-pass EBU R128 loudnorm mux to final MP4.
# Why MOV first? Remotion cannot mux lossless pcm-16 audio directly into .mp4.
#
# Usage:
#   ./render.sh <composition_id> [output.mp4] [target_lufs=-14] [entry=src/index.ts]
set -euo pipefail

COMP="${1:-Film}"
OUT="${2:-out/final.mp4}"
LUFS="${3:--14}"
ENTRY="${4:-src/index.ts}"

OUT_DIR="$(dirname "$OUT")"
mkdir -p "$OUT_DIR"
RAW_MOV="${OUT_DIR}/raw.mov"
MIX_WAV="${OUT_DIR}/mix.wav"

npx remotion render "$ENTRY" "$COMP" "$RAW_MOV" \
  --codec=h264 --crf=16 --audio-codec=pcm-16 --pixel-format=yuv420p --log=error

ffmpeg -v error -y -i "$RAW_MOV" -vn -ac 2 -ar 48000 -c:a pcm_f32le "$MIX_WAV"

MEASURED=$(ffmpeg -hide_banner -i "$MIX_WAV" -af "loudnorm=I=${LUFS}:TP=-1.0:LRA=9:print_format=json" -f null - 2>&1 | sed -n '/^{/,/^}/p')
MI=$(printf '%s' "$MEASURED" | python3 -c "import json,sys;print(json.load(sys.stdin)['input_i'])")
MTP=$(printf '%s' "$MEASURED" | python3 -c "import json,sys;print(json.load(sys.stdin)['input_tp'])")
MLRA=$(printf '%s' "$MEASURED" | python3 -c "import json,sys;print(json.load(sys.stdin)['input_lra'])")
MTH=$(printf '%s' "$MEASURED" | python3 -c "import json,sys;print(json.load(sys.stdin)['input_thresh'])")
OFF=$(printf '%s' "$MEASURED" | python3 -c "import json,sys;print(json.load(sys.stdin)['target_offset'])")

ffmpeg -v error -y -i "$RAW_MOV" -i "$MIX_WAV" -map 0:v -map 1:a -c:v copy \
  -af "loudnorm=I=${LUFS}:TP=-1.0:LRA=9:measured_I=${MI}:measured_TP=${MTP}:measured_LRA=${MLRA}:measured_thresh=${MTH}:offset=${OFF}:linear=true,aresample=48000" \
  -c:a aac -b:a 320k -movflags +faststart "$OUT"

# Mandatory decode, loudness & stream probe check
ffmpeg -v error -i "$OUT" -f null -
ffmpeg -hide_banner -i "$OUT" -af ebur128=peak=true -f null - 2>&1 | grep -A12 Summary | grep -E "I:|Peak:|LRA:"
ffprobe -v error -show_entries format=duration:stream=codec_name,width,height,r_frame_rate,pix_fmt,color_space -of compact "$OUT"
