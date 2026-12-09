# Local Video & Audio Toolchain Setup (macOS Apple Silicon)

This guide installs the external binaries and Python virtual environments used by the bundled skills (`video-editing`, `earshot`, `real-sound`, `watch`) and reusable kits (`kits/`).

---

## 1. Base System Prerequisites (Homebrew)

```bash
brew install ffmpeg yt-dlp whisper-cpp uv node
```

Verify versions:
```bash
ffmpeg -version | head -n 1
ffprobe -version | head -n 1
node -v        # Node 22+ recommended (native TypeScript execution for camera.test.ts)
whisper-cli -h | head -n 5
uv --version
```

Download the `ggml-medium.en.bin` Whisper model for fast, accurate local draft transcription:
```bash
mkdir -p ~/vidwork/models
curl -L -o ~/vidwork/models/ggml-medium.en.bin \
  https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-medium.en.bin
```

---

## 2. `earshot` (Sound Design Bank, Mix QA, Sync Timelines & Realness Checks)

Upstream: [`https://github.com/Leonxlnx/earshot`](https://github.com/Leonxlnx/earshot)

```bash
mkdir -p ~/vidwork/tools
git clone https://github.com/Leonxlnx/earshot.git ~/vidwork/tools/earshot
cd ~/vidwork/tools/earshot
uv venv --python 3.12 .venv
uv pip install -e '.[mcp]'
.venv/bin/python -m earshot doctor
```

### Optional: Wire `earshot` as an MCP server (avoids 20–40 s cold model loads)
```json
{
  "mcpServers": {
    "earshot": {
      "command": "/Users/<you>/vidwork/tools/earshot/.venv/bin/python",
      "args": ["-m", "earshot", "mcp"],
      "env": { "EARSHOT_THREADS": "3" }
    }
  }
}
```

Quick smoke test (fast SFX bank, no ML models loaded):
```bash
~/vidwork/tools/earshot/.venv/bin/python -m earshot sfx list --kind hit | head -n 15
```

---

## 3. `claude-video` / `/watch` (Frame-by-Frame Video Review)

The full `watch` skill (including all stdlib Python scripts) is already bundled in `skills/watch/` and installed to `~/.agents/skills/watch/` by `./install-skills.sh`.

Upstream repo (for updates/tests): [`https://github.com/bradautomates/claude-video`](https://github.com/bradautomates/claude-video)

Preflight check:
```bash
python3 ~/.agents/skills/watch/scripts/setup.py --json
```

Local 1024 px review of any rendered `.mp4` (zero cloud upload):
```bash
python3 -I ~/.agents/skills/watch/scripts/watch.py path/to/video.mp4 \
  --engine local --detail balanced --resolution 1024 --no-whisper
```

Inspect exact zoom transitions or tight UI text:
```bash
python3 -I ~/.agents/skills/watch/scripts/watch.py path/to/video.mp4 \
  --engine local --detail transcript --timestamps 0:16,0:53,1:23 --resolution 1024 --no-whisper
```

---

## 4. Word-Level Captions (`whisper-cli` + `wav2vec2` Forced Alignment)

Create the forced-alignment Python venv:
```bash
mkdir -p ~/vidwork/tools
uv venv --python 3.12 ~/vidwork/tools/align
uv pip install --python ~/vidwork/tools/align/bin/python torch torchaudio soundfile scipy numpy
```

Three-step frame-accurate caption workflow:
1. Extract 16 kHz mono WAV and draft transcript:
   ```bash
   ffmpeg -y -i input.mp4 -vn -ar 16000 -ac 1 audio_16k.wav
   whisper-cli -m ~/vidwork/models/ggml-medium.en.bin -f audio_16k.wav -ojf -ml 1 -of draft -np -t 8
   python3 kits/audio-scripts/words.py draft.json draft_words.json
   ```
2. Correct proper nouns/acronyms in `transcript.txt` (plain text).
3. Force-align exact word start/end times with `wav2vec2`:
   ```bash
   ~/vidwork/tools/align/bin/python kits/audio-scripts/align.py audio.wav transcript.txt aligned_words.json
   ```

---

## 5. Heavy Speech Denoising (Cafés, Background Voices, Clatter)

`ffmpeg`'s `afftdn` works for light room hum (`kits/audio-scripts/enhance.sh`), **not** competing human voices.

Benchmarked winner on heavy public-space chatter: **Resemble Enhance — denoiser stage ONLY** (`--denoise_only` / `denoise()`).
- **Never use the generative `enhance` stage** — it hallucinates words.
- Achieved DNSMOS `SIG 3.34 / BAK 4.05 / OVRL 3.08`, `-86 dB` noise floor vs speech, zero swallowed quiet phrases.
- If pauses drop below `-90 dBFS` ("vacuum silence"), blend subtle `-62 dBFS` warm pink room tone.

Install in an isolated venv when needed:
```bash
uv venv --python 3.11 ~/vidwork/tools/denoise
uv pip install --python ~/vidwork/tools/denoise/bin/python resemble-enhance
```

Alternatives for benchmarking on a 30 s noisy slice:
- **DeepFilterNet3** (`deepfilternet`): fast native 48 kHz; cap attenuation around `18 dB` (`--atten-lim-db 18`) so quiet speech is not swallowed.
- **MossFormer2 48k** (`clearvoice`): strong runner-up (`OVRL 2.98`).

---

## 6. Screen Recording + Cursor Logger + Pixel Grid (`kits/capture/`)

Compile the zero-permission 125 Hz macOS cursor/click logger:
```bash
mkdir -p kits/capture/bin
swiftc -O kits/capture/cursorlog.swift -o kits/capture/bin/cursorlog
```

Record a Retina take (requires Screen Recording permission for your terminal app in **System Settings → Privacy & Security → Screen Recording**):
```bash
# Dry-run test pattern (no screen permission required):
REC_TEST=1 python3 kits/capture/rec.py test 00-dryrun --fps 30

# Live screen take (Ctrl-C to stop):
python3 kits/capture/rec.py demo 01-intro --fps 30
```

Read exact `[x, y, w, h]` coordinates for EDL zooms or opaque redaction boxes:
```bash
# Needs opencv-python + numpy (e.g. inside a track venv):
uv venv --python 3.12 ~/vidwork/tools/track
uv pip install --python ~/vidwork/tools/track/bin/python opencv-python numpy mediapipe
~/vidwork/tools/track/bin/python kits/capture/grid.py raw/demo/01-intro.mp4 4.5
```

---

## 7. Remotion Video Projects & Smooth Camera Verification

Bootstrap a Remotion project and drop in `kits/screen-studio-camera/` or `kits/motion-tokens/`:
```bash
npx create-video@latest my-film
```

Always run the smooth-move invariant test before rendering:
```bash
node kits/screen-studio-camera/camera.test.ts path/to/your-edl.json
```

Render to lossless PCM `.mov` and two-pass EBU R128 `loudnorm` `.mp4` (`-16 LUFS` for demos, `-14 LUFS` for launch films):
```bash
./kits/audio-scripts/render.sh Film out/final.mp4 -14
```
