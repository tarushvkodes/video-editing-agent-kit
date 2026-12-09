# Agent Setup Runbook

Follow these steps in order when a user asks you to set up this kit on their machine. **Never copy or print any personal tokens/secrets, and pause for the user only on interactive browser SSO / Duo steps.**

## Step 1: Install skills across all agent providers
Run the bundled installer from the root of this kit:
```bash
./install-skills.sh --dry-run
./install-skills.sh --install-agy-purdue
```
Verify:
- `~/.agents/skills/` contains `video-editing`, `earshot`, `real-sound`, `watch`, `motion-design`, `ui-smell-audit`, `juice`, and `antigravity-purdue-scaling`.
- `~/.claude/skills/`, `~/.codex/skills/`, and `~/.gemini/config/skills/` contain symlinks to each skill.
- `~/.local/bin/agy-purdue` is executable (if the user wants Purdue CLI access alongside a personal `agy` login).

## Step 2: Configure Purdue Antigravity (`antigravity_purdue`) in T3 Code
Read [docs/PURDUE_ANTIGRAVITY_AND_T3CODE_SETUP.md](./docs/PURDUE_ANTIGRAVITY_AND_T3CODE_SETUP.md).
1. Back up `~/.t3/userdata/settings.json` with a timestamp before editing.
2. Merge [templates/t3code/t3-settings.antigravity-purdue.snippet.json](./templates/t3code/t3-settings.antigravity-purdue.snippet.json) into `providerInstances` (leave any existing `antigravity` personal provider untouched):
   - `driver`: `"antigravity"`
   - `authMethod`: `"oauth-business"`
   - `gcpProject`: `"purdue-prod-geminienterprise"`
   - `gcpLocation`: `"us"`
3. Ask the user to complete Purdue Google Workspace SSO + Duo in **T3 Code → Settings → Providers → Antigravity Purdue → Connect** (select **Subscriptions** → **Gemini Enterprise EDU** if prompted).
4. Once signed in, verify with `orchestrator_capabilities` and a one-word `delegate_task` smoke test on `antigravity_purdue/gemini-4-carbon` (`{"thought_level": "low"}`).

## Step 3: Optional — Wire global T3 instructions (`AGENTS.md`) & `pstack` overlay
Ask the user before overwriting existing `~/.t3/AGENTS.md` or `~/.config/t3-pstack/` files:
- Install or merge `templates/t3code/AGENTS.md.template` → `~/.t3/AGENTS.md`.
- Point `~/.gemini/AGENTS.md`, `~/.claude/CLAUDE.md`, and `~/.codex/AGENTS.md` to `~/.t3/AGENTS.md` using `templates/t3code/provider-pointers/`.
- Install `templates/t3code/t3-pstack/{models.md.template,overlay.md.template}` → `~/.config/t3-pstack/{models.md,overlay.md}` if using `pstack`.

## Step 4: Install local video & audio toolchain
Read [docs/VIDEO_TOOLCHAIN_SETUP.md](./docs/VIDEO_TOOLCHAIN_SETUP.md) and install the tools the user needs:
1. Base CLI tools: `brew install ffmpeg yt-dlp whisper-cpp uv node`
2. `earshot` venv: clone `https://github.com/Leonxlnx/earshot.git` into `~/vidwork/tools/earshot`, run `uv venv --python 3.12 .venv && uv pip install -e '.[mcp]'`, verify `.venv/bin/python -m earshot doctor`.
3. `watch` preflight: `python3 ~/.agents/skills/watch/scripts/setup.py --json`.
4. Forced alignment venv (`~/vidwork/tools/align`): `torch`, `torchaudio`, `soundfile`, `scipy`, `numpy` + download `ggml-medium.en.bin` into `~/vidwork/models/`.
5. Compile cursor logger (macOS): `mkdir -p kits/capture/bin && swiftc -O kits/capture/cursorlog.swift -o kits/capture/bin/cursorlog`.

## Step 5: Verify everything works
1. Run `node kits/screen-studio-camera/camera.test.ts` and confirm `camera + edl + glide + smooth moves (...): ok`.
2. Confirm `watch.py --help` and `earshot sfx list --kind hit` succeed.
3. Confirm `antigravity_purdue` responds to a tiny `delegate_task` smoke check and shows the installed skills in a new thread.
