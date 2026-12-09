#!/usr/bin/env bash
# Speech cleanup ffmpeg chains for light room noise (lav, cam, phone).
# For heavy café chatter / background voices, use Resemble Enhance denoiser stage only (--denoise_only), NOT afftdn.
#
# Usage:
#   ./enhance.sh <preset: lav|cam|phone> <input.wav> <output.wav> [lufs=-16]
set -euo pipefail

if [[ $# -lt 3 ]]; then
  echo "Usage: $0 <lav|cam|phone> <input> <output.wav> [target_lufs=-16]" >&2
  exit 2
fi

PRESET="$1"
IN="$2"
OUT="$3"
LUFS="${4:--16}"

LAV="highpass=f=80,afftdn=nr=8:nf=-62:tn=1,equalizer=f=220:t=q:w=1.2:g=-2.5,equalizer=f=3300:t=q:w=1.0:g=3,highshelf=f=7000:g=4,deesser=i=0.35,acompressor=threshold=-24dB:ratio=3:attack=5:release=110:makeup=3,alimiter=limit=0.89:level=false"
CAM="highpass=f=110,afftdn=nr=14:nf=-42:tn=1,equalizer=f=250:t=q:w=1.2:g=-3,equalizer=f=3000:t=q:w=1.0:g=3.5,highshelf=f=8000:g=1.5,deesser=i=0.3,acompressor=threshold=-24dB:ratio=3.5:attack=4:release=100:makeup=3,alimiter=limit=0.89:level=false"
PHONE="highpass=f=90,afftdn=nr=10:nf=-60:tn=1,equalizer=f=230:t=q:w=1.2:g=-2.5,equalizer=f=3200:t=q:w=1.0:g=3,highshelf=f=7500:g=2,deesser=i=0.3,acompressor=threshold=-26dB:ratio=3:attack=5:release=110:makeup=4,alimiter=limit=0.89:level=false"

case "$PRESET" in
  lav)   CHAIN="$LAV" ;;
  cam)   CHAIN="$CAM" ;;
  phone) CHAIN="$PHONE" ;;
  *)
    echo "Unknown preset: $PRESET (expected lav, cam, or phone)" >&2
    exit 2
    ;;
esac

mkdir -p "$(dirname "$OUT")"

# Two-pass EBU R128 loudnorm on stereo/exact layout (never measure mono for a stereo output: +3 dB overshoot)
TMP_CLEAN="$(mktemp "${TMPDIR:-/tmp}/enhance-XXXXXX.wav")"
trap 'rm -f "$TMP_CLEAN"' EXIT

ffmpeg -v error -y -i "$IN" -af "$CHAIN" -ar 48000 -ac 2 -c:a pcm_f32le "$TMP_CLEAN"

MEASURED=$(ffmpeg -hide_banner -i "$TMP_CLEAN" -af "loudnorm=I=${LUFS}:TP=-1.5:LRA=7:print_format=json" -f null - 2>&1 | sed -n '/^{/,/^}/p')
MI=$(printf '%s' "$MEASURED" | python3 -c "import json,sys;print(json.load(sys.stdin)['input_i'])")
MTP=$(printf '%s' "$MEASURED" | python3 -c "import json,sys;print(json.load(sys.stdin)['input_tp'])")
MLRA=$(printf '%s' "$MEASURED" | python3 -c "import json,sys;print(json.load(sys.stdin)['input_lra'])")
MTH=$(printf '%s' "$MEASURED" | python3 -c "import json,sys;print(json.load(sys.stdin)['input_thresh'])")
OFF=$(printf '%s' "$MEASURED" | python3 -c "import json,sys;print(json.load(sys.stdin)['target_offset'])")

ffmpeg -v error -y -i "$TMP_CLEAN" \
  -af "loudnorm=I=${LUFS}:TP=-1.5:LRA=7:measured_I=${MI}:measured_TP=${MTP}:measured_LRA=${MLRA}:measured_thresh=${MTH}:offset=${OFF}:linear=true,aresample=48000" \
  -ar 48000 -ac 2 -c:a pcm_s24le "$OUT"

ffmpeg -hide_banner -i "$OUT" -af ebur128=peak=true -f null - 2>&1 | grep -A12 Summary | grep -E "I:|Peak:|LRA:"
echo "Wrote $OUT"
