# Video Editing Agent Kit (+ Purdue Antigravity & T3 Code Setup)

A complete, portable bundle of AI-agent **video editing & audio post-production skills**, reusable **Remotion / audio / capture kits**, and a verified guide to setting up **Purdue Antigravity (`antigravity_purdue`) + T3 Code** (no local proxy required).

Designed so you can either install it by hand in 5 minutes or hand the unzipped/cloned folder directly to an AI agent using [PROMPT.txt](./PROMPT.txt) and [AGENT_SETUP.md](./AGENT_SETUP.md).

---

## What's Inside

### 1. Skills (`skills/`)
Run `./install-skills.sh` to install all 8 skills into `~/.agents/skills/` and symlink them across Claude Code (`~/.claude/skills/`), Codex (`~/.codex/skills/`), and Gemini/Antigravity (`~/.gemini/config/skills/`, which T3 Code's Antigravity provider instances symlink automatically):

| Skill | Purpose |
|---|---|
| [`video-editing`](skills/video-editing/SKILL.md) | Master playbook for Screen Studio-style edits, Remotion motion-graphics films, neural speech denoising, forced-aligned captions, audio mastering, and mandatory end-to-end verification. Includes [`references/toolchain.md`](skills/video-editing/references/toolchain.md) & [`references/camera-and-motion.md`](skills/video-editing/references/camera-and-motion.md). |
| [`earshot`](skills/earshot/SKILL.md) | "Ears for an agent" — measure LUFS/dBTP, rank/trim SFX, check `p_real` realness, render SFX kits, generate annotated audio-sync sheets, and critique mixes against launch-film norms (MIT, Leon Lin). |
| [`real-sound`](skills/real-sound/SKILL.md) | Full multi-agent sound supervision workflow for building licensed real-recording soundtracks (foley, SFX, bar-locked music edits, licence audit, 5-lens critique, mastering, credits, muxing) (MIT, Leon Lin). |
| [`watch`](skills/watch/SKILL.md) | Frame-by-frame local video inspection (`watch.py` via `ffmpeg` + `yt-dlp` + optional WhisperX / Gemini engine) so agents actually watch every zoom, transition, and caption before delivering (MIT, Bradley Bonanno). |
| [`motion-design`](skills/motion-design/SKILL.md) | Choreography, Disney principles, timing/easing tables, motion personalities, and multi-element stagger patterns (MIT, LottieFiles). |
| [`ui-smell-audit`](skills/ui-smell-audit/SKILL.md) | Restraint audit that strips AI-tell gradients, monospace eyebrows, fake pulsing telemetry, nested cards, and marketing slop from overlays, title cards, and product UIs. |
| [`juice`](skills/juice/SKILL.md) | Design-direction workflow using the Juice taste model over MCP (optional; skipped gracefully when no Juice MCP is connected). |
| [`antigravity-purdue-scaling`](skills/antigravity-purdue-scaling/SKILL.md) | Two-lane concurrency sizing, Little's Law shared-RPM math, and `HTTP 429` load shedding for orchestrating parallel multi-agent swarms on Purdue Antigravity (`antigravity_purdue`). |

### 2. Reusable Production Kits (`kits/`)
- **`kits/screen-studio-camera/`** — Pure-TypeScript Screen Studio camera engine (`camera.ts`, `edl.ts`) with fixed-point optical zoom (`between()`), asymmetric `cubic-bezier(0.4, 0, 0.2, 1)` easing, endpoint-only clamping (eliminating mid-move clamp kinks), cursor teleport smoothing (`glide()`), and a self-contained Node 22+ smooth-move unit test (`node kits/screen-studio-camera/camera.test.ts`).
- **`kits/motion-tokens/`** — Calibrated Remotion easing curves (`out`, `inOut`, `in`, `back`), spring presets (`snap`, `pop`, `tick`, `soft`), and crisp flat hard-shadow card helpers (`motion-tokens.ts`).
- **`kits/audio-scripts/`** —
  - `mix.py`: EDL cue-driven soundtrack mixer (earshot kit takes + music bed with section lift + sidechain ducking + lookahead peak limiter + LUFS mastering)
  - `words.py`: `whisper-cli -ojf` JSON token-to-word merger
  - `align.py`: `torchaudio` `WAV2VEC2_ASR_BASE_960H` CTC forced aligner for frame-accurate kinetic captions
  - `enhance.sh`: Two-pass EBU R128 `loudnorm` speech cleanup presets (`lav`, `cam`, `phone`)
  - `render.sh`: Remotion PCM-in-MOV → two-pass `loudnorm` MP4 (`+faststart`, `ffprobe` + `ebur128` verification)
- **`kits/capture/`** —
  - `cursorlog.swift`: Zero-permission macOS 125 Hz cursor & click logger using `systemUptime` (same `mach` clock as `ffmpeg avfoundation`)
  - `rec.py`: Retina screen + synchronized `cursorlog` recorder outputting EDL-ready JSON
  - `grid.py`: Labelled 100 px coordinate overlay generator for reading exact zoom/redaction boxes

### 3. Purdue Antigravity & T3 Code Setup (`docs/` & `templates/t3code/`)
- **[`docs/PURDUE_ANTIGRAVITY_AND_T3CODE_SETUP.md`](docs/PURDUE_ANTIGRAVITY_AND_T3CODE_SETUP.md)** — Exact end-to-end guide for:
  - Adding **`antigravity_purdue`** natively to T3 Code (`driver: "antigravity"`, `authMethod: "oauth-business"`, `gcpProject: "purdue-prod-geminienterprise"`, `gcpLocation: "us"`) — direct `businessaicode.googleapis.com`, zero local proxy.
  - Installing the isolated **`agy-purdue`** macOS terminal wrapper (`templates/t3code/scripts/agy-purdue.sh`) that omits `Library/Keychains` so your personal `agy` login is never overwritten while forwarding `GH_TOKEN` so `gh`/`git` keep working.
  - Wiring T3 Code multi-provider orchestration (`~/.t3/AGENTS.md` + thin provider entry pointers, `pstack` + `~/.config/t3-pstack/{models.md,overlay.md}`, `tstack`, cross-family reviews, and shared-RPM swarm scaling).
- **[`docs/VIDEO_TOOLCHAIN_SETUP.md`](docs/VIDEO_TOOLCHAIN_SETUP.md)** — Step-by-step installation for `ffmpeg`, `yt-dlp`, `whisper-cpp`, `earshot`, `wav2vec2` forced alignment, Resemble Enhance denoiser (`--denoise_only`), and Remotion.

---

## Quick Start

### Option 1: Let an AI agent set it up for you
Open this folder in T3 Code (or Claude Code / Codex / Antigravity) and paste the contents of [PROMPT.txt](./PROMPT.txt). The agent will follow [AGENT_SETUP.md](./AGENT_SETUP.md) step-by-step and pause only when browser SSO / Duo login is required.

### Option 2: Manual quick install (macOS)
```bash
# 1. Install all 8 skills across Claude, Codex, and Gemini/Antigravity (plus optional agy-purdue CLI wrapper)
./install-skills.sh --install-agy-purdue

# 2. Verify the Screen Studio camera smooth-move unit tests pass (Node 22+)
node kits/screen-studio-camera/camera.test.ts

# 3. Follow the two setup guides:
#    - docs/PURDUE_ANTIGRAVITY_AND_T3CODE_SETUP.md
#    - docs/VIDEO_TOOLCHAIN_SETUP.md
```
