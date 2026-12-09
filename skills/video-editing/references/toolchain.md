# Local Video & Audio Toolchain Reference

Verified local tools, Python venvs, and reusable kits for macOS (Apple Silicon). See `docs/VIDEO_TOOLCHAIN_SETUP.md` in the kit repo for one-time installation commands.

## 1. Sound Design & Audio QA — `earshot`
- **Upstream repo:** `https://github.com/Leonxlnx/earshot` (default local checkout: `~/vidwork/tools/earshot`)
- **Skill docs (read first):** `~/.agents/skills/earshot/SKILL.md` and `~/.agents/skills/real-sound/SKILL.md`
- **Run CLI:** `~/vidwork/tools/earshot/.venv/bin/python -m earshot <cmd>`
  - Sound bank (fast, no ML models): `sfx list`, `sfx render ID -o x.wav`, `kit init --preset calm|crisp|minimal -o audio/kit.json`, `kit render`, `kit check`
  - Mix & sync QA: `measure`, `realness`, `ab`, `timeline film.mp4 --cues cues.json`, `sheet film.mp4 -o sheet.png --cues cues.json`, `critique film.mp4`
- **Cost tip:** Each CLI invocation loads CLAP + AST (~20–40 s). For >2 calls, run one Python script (`from earshot import api`) or the MCP server (`-m earshot mcp --warm`, `EARSHOT_THREADS=3`).
- **Build/rebuild venv:** `uv venv --python 3.12 .venv && uv pip install -e '.[mcp]'`

## 2. Video Review — `claude-video /watch`
- **Upstream repo:** `https://github.com/bradautomates/claude-video` (skill installed at `~/.agents/skills/watch`)
- **Skill doc:** `~/.agents/skills/watch/SKILL.md`
- **Local review command (1024 px, no upload):**
  ```bash
  python3 -I ~/.agents/skills/watch/scripts/watch.py <video.mp4> \
    --engine local --detail balanced --resolution 1024 --no-whisper
  ```
- Add `--timestamps 0:16,0:53,1:23` or `--start T --end T` to inspect transitions and tight UI text. (Note: `setup.py` fails under `-I` due to sibling imports, but `watch.py` works cleanly with `-I`.)

## 3. Word-Level Captions — `whisper.cpp` + `wav2vec2` Forced Alignment
- **Draft transcript (`whisper-cli`):**
  ```bash
  whisper-cli -m ~/vidwork/models/ggml-medium.en.bin \
    -f audio_16k.wav -ojf -ml 1 -of out -np -t 8
  ```
  - Merge tokens into words with `kits/audio-scripts/words.py`.
  - Whisper DTW offsets can drift 0.4–1.4 s—never trust raw Whisper timestamps for kinetic word-by-word captions.
- **Forced alignment (`torchaudio` `WAV2VEC2_ASR_BASE_960H`):**
  - **Recommended venv:** `~/vidwork/tools/align/bin/python` (`torch`, `torchaudio`, `soundfile`, `scipy`, `numpy`)
  - **Reference script:** `kits/audio-scripts/align.py`
  - **Workflow:** Fix proper nouns and acronyms in the transcript by hand; map acronyms/names in a `SPOKEN` JSON dictionary (e.g., `"TOS": "TEE OH ESS"`, `"CSS": "SEE ESS ESS"`, `"API": "AY PEE EYE"`, `"Nodejs": "NODE JAY ESS"`); inspect low-confidence words (`c < 0.35`); guard against zero-confidence words parked >0.5 s away in silence (snap adjacent to preceding word).
- **Acoustic verification of disputed words:** Score candidate transcripts with the forced aligner rather than biasing Whisper with prompts.

## 4. Neural Speech Denoising (Heavy Café / Chatter / Clatter)
- **Winning model (benchmarked on heavy public-space chatter):** **Resemble Enhance denoiser stage only** (`denoise()`, NOT `enhance()`—the generative enhance stage hallucinates words).
  - Achieved DNSMOS `SIG 3.34 / BAK 4.05 / OVRL 3.08`, floor `-86 dB` vs speech, zero swallowed quiet phrases.
- **Comparison benchmarks (install in a scratch `uv` venv as needed):**
  - **DeepFilterNet3:** Fast native 48 kHz; cap attenuation (`~18 dB`) or it can swallow quiet speech lines.
  - **MossFormer2 48k** (`clearvoice`): Strong runner-up (`OVRL 2.98`, floor `-84.5 dB`).
  - **Demucs** / cascades (`Demucs → DF3`, `MossFormer2 → DF3`): Scored below Resemble denoiser and MossFormer2 alone on noisy voice.
- **Light noise / studio lavs:** Reference ffmpeg chains in `kits/audio-scripts/enhance.sh` (separate `lav`, `cam`, and `phone` presets).

## 5. Tracking, Screen Capture & Recording
- **Face / hand / pose tracking:** MediaPipe + YuNet in a dedicated `uv` venv (`~/vidwork/tools/track`). Use multi-speaker seat boxes + mouth openness for presenter cuts.
- **Native Retina screen + cursor/click logger:** `kits/capture/rec.py` + `kits/capture/cursorlog.swift` (compile with `swiftc -O cursorlog.swift -o bin/cursorlog`; records `avfoundation` video + cursor/clicks on the same `mach` host clock; requires Screen Recording permission).
  - Always pass `-flush_packets 1` when recording live with `ffmpeg` if stopping with signals, or send `q` over stdin cleanly so stopping preserves the tail.
  - Avoid cutting timelines with ffmpeg `select=between()`—output time drifts from the sum of spans; cut by explicit frame indices or Remotion segments instead.
- **Pixel-grid coordinate helper:** `kits/capture/grid.py` (renders a labelled 100 px grid over any frame to read exact zoom/redaction boxes).

## 6. Reusable Remotion Kits & Audio Scripts
- **Screen Studio camera & EDL kit:** `kits/screen-studio-camera/` (`camera.ts`, `edl.ts`, `camera.test.ts`, `example-edl.json`)
- **Motion-graphics easing & spring tokens:** `kits/motion-tokens/motion-tokens.ts`
- **Cue-driven ducking mixer:** `kits/audio-scripts/mix.py` (runs in `earshot` venv; section lift + sidechain ducking + lookahead peak limiter + LUFS targeting)
- **Remotion two-pass mastered render:** `kits/audio-scripts/render.sh` — Remotion renders `out/raw.mov` (`--codec=h264 --crf=16 --audio-codec=pcm-16 --pixel-format=yuv420p`) because Remotion cannot put PCM audio in `.mp4`, then ffmpeg two-pass `loudnorm` muxes `-c:v copy -c:a aac -b:a 320k -movflags +faststart` into the final `.mp4`.
- **Stand-in TTS (when no human narration yet):** Kokoro TTS (`am_michael` / `af_heart`), always replaceable by the user's own WAV take.
