---
name: video-editing
description: Edit, polish, or produce videos, screen recordings, product demos, presentations, and noisy video audio. Use whenever asked to edit a video, make a Screen Studio-style edit, build a Remotion motion-graphics film, isolate/master speech audio, add word-synced captions, track faces or cursors, synthesize SFX/music with earshot or soundgen, or compress and verify a video render.
---

# Video Editing & Audio Post-Production

Unified production workflow distilled from real product demos, launch films, technical presentations, and Screen Studio-style screen-recording repairs. Read [references/toolchain.md](./references/toolchain.md) for local tool paths/commands and [references/camera-and-motion.md](./references/camera-and-motion.md) before writing any camera, zoom, or Remotion motion code.

## 0. Load Companion Skills
Always pull in the relevant companion skills instead of improvising:
- **Sound design & audio QA (`earshot`):** Read `~/.agents/skills/earshot/SKILL.md` before choosing/synthesizing SFX or judging any mix. Never guess how audio sounds—quote earshot numbers (`LUFS`, `dBTP`, `z`, `p_real`, sync `offset_ms`).
- **Real recorded soundtracks (`real-sound`):** Read `~/.agents/skills/real-sound/SKILL.md` when a film requires real licensed recordings, foley, bar-locked music edits, and licence audits instead of synthesized kits.
- **Frame-by-frame review (`watch`):** Read `~/.agents/skills/watch/SKILL.md` whenever you cannot natively ingest and watch the full `.mp4` end-to-end.
- **Choreography & easing (`motion-design`):** Read `~/.agents/skills/motion-design/SKILL.md` for motion-graphics timing, rhythm, and transitions.
- **Design restraint (`ui-smell-audit`):** Read `~/.agents/skills/ui-smell-audit/SKILL.md` to strip AI-tell gradients, monospace eyebrows, and decorative slop from cards/overlays.
- **Fresh visual direction (`juice`):** Read `~/.agents/skills/juice/SKILL.md` when designing brand-new title/product visuals from scratch (skip if no `juice` MCP server is connected).
- **Parallel film production (`pstack` / `poteto-mode`):** On multi-scene films, split independent lanes (motion kit, individual scenes, tracking, sound/SFX, audio audit) via T3 `delegate_task` with one owner per folder and a single shared timeline/EDL contract.

## 1. Visual Taste & Design Rules
- **Match the product or slide deck's real design system — no AI-tell gradients.** Flat surfaces, crisp hairlines, and hard offset shadows (or an understated, cohesive studio gradient for Screen Studio wraps—never purple/teal AI glows). Use Liquid Glass at most once if explicitly warranted.
- **No decorative slop.** No redundant eyebrow/kicker labels or vestigial captions. Use minimal hairline progress segments instead of "STEP 1 OF 5" pills.
- **Footage fills the frame by default.** Do not shrink screen recordings to 2/3 width with dead margins or open presentations with a giant full-screen facecam (dock the presenter in a small card inside a clean title/motion-graphics frame).
- **The caption target must be the biggest, clearest thing on screen.** Whenever narration or a caption names a field, toast, or metric, frame/zoom it so it is effortlessly readable at 1024 px.
- **Decisive ease-in / ease-out motion, then HOLD.** Accelerate decisively, land with a long soft settle, and hold rock-steady while reading. Never add constant tiny 1.0→1.06 drifts on every shot.
- **Dynamic slides, not static PNG dumps.** When editing presentations from a slide deck, pull the deck's real fonts, palette, and layout into animated motion graphics rather than cutting raw slide screenshots.
- **Redaction:** Use opaque flat paper blocks moving with the camera—never blur (small text remains guessable).
- **Identity & truth:** Show a numbered face contact sheet for user confirmation before burning presenter names to headshots. Pull product stats/numbers from real data files, never invented figures.

## 2. Camera, Zoom & Compositing Invariants
Read [references/camera-and-motion.md](./references/camera-and-motion.md) for the exact math, constants, and `camera.test.ts` check.
1. **Default framework:** Prefer **Remotion**—port the Screen Studio camera kit (`kits/screen-studio-camera/camera.ts` + `edl.ts`) for product/screen edits or `kits/motion-tokens/motion-tokens.ts` for high-energy motion graphics—over ad-hoc OpenCV integer-stepping pipelines.
2. **Never clamp intermediate camera frames.** Clamp ONLY keyframe endpoints (`start`, `target`). Per-frame clamping kinks the camera toward center whenever `W/z ≈ CARD_W`, causing linear edge-wall drags and velocity reversals.
3. **Fixed-point optical zoom + asymmetric ease:** Interpolate `log(z)` around the move's fixed point (`between()`) with Screen Studio's `cubic-bezier(0.4, 0, 0.2, 1)` (or motion-graphics `out (0.16,1,0.3,1)` / `inOut (0.65,0,0.35,1)`). Run a monotonicity + jerk check at 30 & 60 fps (`x`, `y`, `log z` never reverse; frame-to-frame jerk `<= 0.4 * peak`) before rendering.
4. **Motion blur on moves only:** Wrap shots in `<CameraMotionBlur samples={6} shutterAngle={180}>` only while `moving(cam, t) || moving(cam, t - 1/fps)`. Held frames stay sharp.
5. **Tracked overlays ride the camera:** Render face/hand/cursor tags inside the same transform wrapper as the footage so they never drift off subjects during zooms or left-docked card moves.
6. **Purposeful zooms & clean pacing:** Zoom 2–3× only when a specific word, tooltip, toast, or number must be read (or 1.3–1.6× for floating windows/tables), hold, then ease back. Finish zoom-outs *before* tab or window switches, and hold overview while a window is being dragged across the screen. Speed up only verified narrator-silent spans (prefer smooth speed ramps or 40 ms equal-power audio crossfades; never time-stretch speech).
7. **Screen-recording crops:** Strip redundant macOS menubars and RDP title bars, but keep the OS taskbar/tray when tray popups, tooltips, or toast notifications appear there.

## 3. Audio Repair, Captions & Sound Design
- **Multi-mic footage:** Cross-correlate external mics to camera audio, A/B against embedded camera audio (lavs can clip/drop lines), and select the best source per scene.
- **Noisy speech (café, background voices, clatter, HVAC):** `afftdn` alone fails on competing voices. Benchmark local neural denoisers on a noisy 30 s slice (DNSMOS / earshot):
  - **First choice for heavy chatter:** **Resemble Enhance denoiser stage only** (`--denoise_only` / `denoise()`). **Reject the generative `enhance` stage**—it hallucinates words.
  - **Compare against:** DeepFilterNet3 (fast 48 kHz; cap attenuation ~18 dB so quiet lines aren't swallowed) and MossFormer2 48k.
  - **Light room noise only:** ffmpeg chain (`highpass=80 → afftdn → -2.5 dB @ 220 Hz → +3 dB @ 3.2 kHz → deesser → 3:1 comp → alimiter → loudnorm`).
- **Mastering:** Always measure two-pass EBU R128 `loudnorm` on the **exact output channel layout** (measuring mono overshoots dual-mono stereo by +3 dB). Target `-16 LUFS` for demos/presentations or `-14 LUFS` for YouTube/launch films, true peak `<= -1.0 dBTP`. Level every speaker to match. If neural denoising drops pauses below `-90 dBFS` ("vacuum silence"), blend subtle `-62 dBFS` warm pink room tone.
- **Word-level captions:** Draft with `whisper-cli` (`ggml-medium.en.bin`), fix names/acronyms by hand, then force-align with wav2vec2 CTC (`torchaudio` `WAV2VEC2_ASR_BASE_960H` + `SPOKEN` map). Guard against zero-confidence words parked >0.5 s away in silence.
- **Music & SFX:** Build SFX via `earshot kit init/render/check` (never keep a warned take). Use licensed real recordings (`earshot realness` `p_real >= 0.77`—avoid low-realness synth pads) or procedural bar-locked music beds, ducked cleanly under speech from aligned word times.

## 4. Mandatory Verification Gate (Before Delivering)
1. **Decode & container check:** `ffmpeg -v error -i <out> -f null -` exits 0; `ffprobe` confirms expected resolution, constant fps, `bt709` color tags, `yuv420p`, `+faststart`, and exact A/V duration match. (Note: Remotion cannot write PCM into `.mp4`; render `.mov` with `pcm-16` and two-pass loudnorm mux to `.mp4`.)
2. **Audio & word-integrity audit:** Run `earshot measure`, `earshot timeline --video`, `earshot sheet` (open the PNG), and `earshot critique` (plus cross-correlation A/V sync check after speed-ups). If pauses were trimmed or sped up, re-transcribe the final rendered audio to prove zero clipped words.
3. **Watch the actual rendered video — never stop at a static contact sheet.**
   - If your model supports native multimodal video/audio reads, ingest and watch the final `.mp4` end-to-end, checking every zoom onset, mid-pan frame, window drag, caption, and cut boundary.
   - Otherwise run `claude-video /watch` locally (`python3 -I ~/.agents/skills/watch/scripts/watch.py <mp4> --engine local --detail balanced --resolution 1024 --no-whisper`) plus targeted `--timestamps` on transitions, and confirm key text is readable at 1024 px.
4. **Delivery & hygiene:** Delete bulky raw frame dumps; keep scripts, EDL, and final outputs. For strict file-size caps (e.g., <100 MB), use targeted CRF/two-pass encoding saturating CPU cores without crushing UI text; for >100 MB git repos, attach final cuts as GitHub Releases.
