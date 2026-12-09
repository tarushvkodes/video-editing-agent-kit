# Setting Up Purdue Antigravity & T3 Code

This guide documents our exact working setup for running **Purdue Gemini Enterprise** (`purdue-prod-geminienterprise`) natively inside **T3 Code** via the `antigravity` driver (`antigravity_purdue`) **and** from the macOS terminal via an isolated `agy-purdue` wrapper—without clobbering a personal Antigravity/Gmail login and without running a local browser-cookie proxy.

---

## Architecture Overview

```text
T3 Code Desktop / CLI
  ├── providerInstances.antigravity         (oauth-personal -> personal Gmail quota)
  │     └── ~/.t3/userdata/providers/antigravity/<hash-1>/
  │           ├── AGENTS.md      -> symlink to ~/.gemini/AGENTS.md
  │           └── config/skills  -> symlink to ~/.gemini/config/skills
  │
  └── providerInstances.antigravity_purdue  (oauth-business -> purdue-prod-geminienterprise, location: us)
        └── ~/.t3/userdata/providers/antigravity/<hash-2>/
              ├── AGENTS.md      -> symlink to ~/.gemini/AGENTS.md
              └── config/skills  -> symlink to ~/.gemini/config/skills
                    └── antigravity-acp -> businessaicode.googleapis.com (direct, no local proxy)

Terminal CLI (isolated from personal macOS Keychain login)
  ├── ~/.local/bin/agy         -> personal Gmail login (uses ~/Library/Keychains)
  └── ~/.local/bin/agy-purdue  -> Purdue EDU login (HOME=~/.agy-purdue/home, omits Keychains so agy uses file auth)
```

### Why native `antigravity_purdue` replaced the legacy OpenCode proxy
Earlier setups routed Purdue Gemini Enterprise through a local OpenCode OpenAI-compatible proxy (`127.0.0.1:8788`, `opencode/purdue-gemini/*`) using a dedicated Chrome profile and prompt-emulated `<tool_call>` XML blocks. T3 Code's built-in `antigravity` driver supports **Google Cloud / Gemini Enterprise Business OAuth (`oauth-business`)** natively via `antigravity-acp`:
- **No Chrome cookie/session proxy** to maintain or keep running via `launchd`.
- **Native tool calls** (no XML tag parsing failures or stray closing-tag turn drops).
- **Separate per-instance data directory** under `~/.t3/userdata/providers/antigravity/<hash>/`, so your personal `antigravity` provider stays completely untouched.
- **Native `thought_level` controls** (`high`, `xhigh`, `max`) passed directly through `delegate_task` `target.options`.

---

## Part 1: Add `antigravity_purdue` to T3 Code

### Option A: Edit `~/.t3/userdata/settings.json` directly (recommended)
Back up `~/.t3/userdata/settings.json` first:
```bash
cp ~/.t3/userdata/settings.json ~/.t3/userdata/settings.backup.$(date +%Y%m%dT%H%M).json
```

Add the `antigravity_purdue` entry inside `"providerInstances"` (template also in [templates/t3code/t3-settings.antigravity-purdue.snippet.json](../templates/t3code/t3-settings.antigravity-purdue.snippet.json)):

```json
{
  "providerInstances": {
    "antigravity_purdue": {
      "driver": "antigravity",
      "displayName": "Antigravity Purdue",
      "enabled": true,
      "usageAccess": "allowed",
      "config": {
        "authMethod": "oauth-business",
        "apiKey": "",
        "gcpProject": "purdue-prod-geminienterprise",
        "gcpLocation": "us",
        "binaryPath": "",
        "customModels": []
      }
    }
  }
}
```

Key fields explained:
- `"driver": "antigravity"` — uses T3 Code's managed `antigravity-acp` binary (leave `"binaryPath": ""` unless overriding).
- `"authMethod": "oauth-business"` — selects Google Cloud / Gemini Enterprise OAuth instead of consumer `"oauth-personal"`.
- `"gcpProject": "purdue-prod-geminienterprise"` — Purdue's Gemini Enterprise EDU GCP project.
- `"gcpLocation": "us"` — confirmed region for Purdue's Gemini Enterprise EDU license (do **not** use `us-central1`).

### Option B: Add via T3 Code UI
1. Open **Settings → Providers → Add Provider** (or duplicate **Antigravity**).
2. Name it **Antigravity Purdue** (instance ID `antigravity_purdue`).
3. Choose **Google Cloud / Business OAuth** (`oauth-business`).
4. Set **GCP Project** = `purdue-prod-geminienterprise` and **GCP Location** = `us`.

### Sign in (Purdue SSO + Duo)
1. In T3 Code, go to **Settings → Providers → Antigravity Purdue** and click **Connect / Sign in**.
2. Complete Purdue Google Workspace SSO + Duo in your browser with your `@purdue.edu` account.
3. If prompted for a billing model, select **Subscriptions** → **Gemini Enterprise EDU** (`purdue-prod-geminienterprise`, location `us`).
4. Paste the OAuth callback code back into T3 Code if the browser flow displays one.
5. Verify the status reads **Signed in** and lists the Purdue models.

### Verified Active Models on `antigravity_purdue`

| Model Family | Active Model IDs | Recommended `target.options` | Best Role |
|---|---|---|---|
| **Claude** | `claude-opus-5-5`, `claude-sonnet-5-5` | `{"thought_level": "high"}` or `{"thought_level": "max"}` | Primary implementation, refactoring, bug fixes, swarm workers |
| **Gemini 4** | `gemini-4-neon` | `{"thought_level": "xhigh"}` | Cross-family architecture, planning, multimodal review, video QA |
| **Gemini 4 (Review)** | `gemini-4-carbon`, `gemini-4-hydrogen` | `{"thought_level": "high"}` | Cross-family narrow-slice code reviews (review only; cap reads to ~150 lines) |
| **Gemini 4 / 3.x** | `gemini-4-argon`, `gemini-3.8-flash` | `{"thought_level": "high"}` | Fast exploration / lighter tasks |

**Known model caveats:**
- `gemini-3.1-pro-preview` is **disabled** on Purdue (`400 MODEL_NOT_ENABLED`). Use `gemini-4-neon` instead.
- **Model Armor:** Purdue's upstream safety filter can block synthetic fixtures that combine a named person + SSN + pay in the same prompt. If hit, start a fresh thread with anonymized/non-PII test data.

---

## Part 2: Isolated Terminal CLI (`agy-purdue`)

If you also use the Antigravity CLI (`~/.local/bin/agy`) in your terminal with a personal Gmail account, running a business login directly in `agy` overwrites your personal login.

### Why a naive wrapper fails on macOS
During setup we discovered two subtle macOS behaviors of `agy`:
1. `agy` keeps **one login per `$HOME`** and stores credentials in the macOS Keychain found under `$HOME/Library/Keychains` (ignoring `ANTIGRAVITY_CONFIG_REL_DIR`).
2. If you symlink everything from your real `$HOME` into a fake `$HOME`, including `Library/Keychains`, `agy` still sees and shares the personal Gmail login!
3. If you omit `Library/Keychains` so `agy` falls back to isolated file storage, `gh` and `git` over HTTPS lose access to the macOS Keychain unless `GH_TOKEN` is exported before swapping `HOME`.

### The working `agy-purdue` wrapper
Install [templates/t3code/scripts/agy-purdue.sh](../templates/t3code/scripts/agy-purdue.sh) to `~/.local/bin/agy-purdue`:

```bash
./install-skills.sh --install-agy-purdue
```

What the wrapper does:
1. Creates an isolated profile directory `~/.agy-purdue/home`.
2. Symlinks all dotfiles and directories from your real `$HOME` **except** `.gemini`, `.agy-purdue`, and `Library`.
3. Symlinks all subdirectories of `~/Library` **except** `Keychains`, forcing `agy` to store Purdue credentials inside `~/.agy-purdue/home/.gemini` instead of your macOS Keychain.
4. Links `~/.gemini/AGENTS.md` into the isolated profile so global instructions match.
5. Captures `GH_TOKEN=$(gh auth token)` from your real keychain *before* overriding `HOME`, so `gh` and `git` HTTPS commands keep authenticating inside `agy-purdue` sessions.
6. Optionally blocks running in sensitive directories if you set `AGY_PURDUE_DENY_RE` (e.g. `export AGY_PURDUE_DENY_RE='/(private-client|secrets)(/|$)'`).

### First-time `agy-purdue` sign-in
```bash
cd ~ && agy-purdue
```
1. At **Select login method**, choose **2. Use a Google Cloud project**.
2. Choose **1. Continue with Google Cloud** and sign in with your `@purdue.edu` account in the browser.
3. Paste the OAuth code if prompted.
4. Select billing model **Subscriptions** → **Gemini Enterprise EDU** (`purdue-prod-geminienterprise`, location `us`).
5. Verify both profiles stay independent:
   ```bash
   agy-purdue --print "Reply with only: purdue-cli-ok"
   agy models   # personal account remains untouched
   ```

---

## Part 3: Multi-Provider T3 Code Setup (`AGENTS.md`, Skills, `pstack`, `tstack`)

Our T3 Code environment uses **one canonical source of truth** so Claude Code, Codex, Antigravity, OpenCode, and Pi all follow identical rules and see the exact same skills.

### 1. Canonical instruction file (`~/.t3/AGENTS.md`) + thin provider pointers
Put your global instructions in `~/.t3/AGENTS.md` (template: [templates/t3code/AGENTS.md.template](../templates/t3code/AGENTS.md.template)), then make each provider's entry file a 4–6 line pointer to `~/.t3/AGENTS.md`:
- `~/.claude/CLAUDE.md` (and any secondary Claude profile homes like `~/.claude-subscription/CLAUDE.md`)
- `~/.codex/AGENTS.md`
- `~/.gemini/AGENTS.md` *(T3 Code automatically symlinks `~/.t3/userdata/providers/antigravity/<hash>/AGENTS.md` → `~/.gemini/AGENTS.md`)*
- `~/.config/opencode/AGENTS.md`
- `~/.pi/agent/AGENTS.md`

Templates for all four main pointers are in [templates/t3code/provider-pointers/](../templates/t3code/provider-pointers/).

### 2. Cross-provider skills layout
Keep canonical skill folders in `~/.agents/skills/<name>/` and symlink them into every provider root:
- `~/.claude/skills/<name>` → `~/.agents/skills/<name>`
- `~/.codex/skills/<name>` → `~/.agents/skills/<name>`
- `~/.gemini/config/skills/<name>` → `~/.agents/skills/<name>` *(automatically picked up by all T3 Antigravity instances via symlink!)*

Running `./install-skills.sh` from this repo sets up all of those symlinks automatically.

### 3. Orchestration frameworks (`pstack` + `tstack`)
- **`pstack`** (Lauren Tan's original plugin from `github.com/cursor/plugins`, folder `pstack`):
  - Installed under `~/.claude/plugins/cache/cursor-plugins/pstack/<version>/`.
  - Pair with `~/.config/t3-pstack/models.md` and `~/.config/t3-pstack/overlay.md` (sanitized templates included in [templates/t3code/t3-pstack/](../templates/t3code/t3-pstack/)).
  - Map `pstack`'s `Task` / `subagent_type` calls to T3 Code's `delegate_task` (with `isolation: "worktree"` for concurrent code writers).
  - **Cross-family review invariant:** reviews always run on a different model family than the author (e.g., Claude Opus 5.5 author → Gemini 4 Neon / Carbon / Hydrogen reviewers, or vice versa) against an exact commit SHA.
- **`tstack`** (Theo's `github.com/t3dotgg/tstack`):
  - Clone cleanly into `~/src/tstack` and symlink the skills you want (`council`, `babysit-pr`, `file-pr`, `catch-up`, `modernize`, `takeover`, `sol-loop`, `leaving-pr-comments`) into `~/.agents/skills/`.
  - Keep destructive/autonomous triggers like `full-stop` and `full-send` manual-only (`disable-model-invocation: true`).

### 4. Scaling swarms on `antigravity_purdue` (Zero 429s)
Purdue Gemini Enterprise (`businessaicode.googleapis.com`) enforces a **single shared per-user RPM bucket** across all routed models (Claude + Gemini 4 share the same RPM cap). Read [skills/antigravity-purdue-scaling/SKILL.md](../skills/antigravity-purdue-scaling/SKILL.md) for the exact formulas:
- Separate **Lane A (Heavy local compute: Remotion/ffmpeg renders, builds, pytest)** (`4–6` concurrent workers max on Apple Silicon 24 GB) from **Lane B (Pure-LLM review/research `agy` agents)** (`45–80` concurrent sweet spot; saturation around `~130`).
- Use max reasoning budgets (`thought_level: xhigh` / `max` / `high`) and instruct workers to **batch independent parallel tool calls** into multi-tool turns to maximize tokens per RPM request.
- On any `HTTP 429 RESOURCE_EXHAUSTED`, shed Priority-1 speculative tasks with `task_cancel` back to `<= 80` active agents (429 uses a rolling 1-minute window and does not lock the account).

### 5. Deterministic guardrails (recommended)
Turn standing preferences into deterministic hooks rather than relying only on prose:
- Store shared policy in `~/.t3/policy.json` (banned/disabled models, allowed OpenCode models, minimum reasoning effort floors).
- Register Claude `PreToolUse` / `PostToolUse` hooks (`delegate-guard.py`, `rm-guard.py`, `ui-smell-guard.py`, `config-guard.py`).
- Keep a single verification command (`node ~/.t3/bin/verify-t3.mjs`) that validates JSON schemas, compiles hook scripts, lints skill directories, and runs unit tests after any `~/.t3` edit.

---

## Part 4: End-to-End Verification Checklist

1. **Check T3 Code provider catalog:** In a T3 thread, call `orchestrator_capabilities` and confirm `antigravity_purdue` is listed with `canRunChildTask: true` and active models (`claude-opus-5-5`, `gemini-4-neon`, `gemini-4-carbon`, `gemini-4-hydrogen`).
2. **Run a live `delegate_task` smoke test:**
   ```json
   {
     "task": "Reply with exactly: purdue-t3-ok",
     "target": {
       "providerInstanceId": "antigravity_purdue",
       "model": "gemini-4-carbon",
       "options": { "thought_level": "low" }
     }
   }
   ```
3. **Verify skill visibility:** Start a fresh thread on `antigravity_purdue` and confirm `video-editing`, `earshot`, `watch`, `ui-smell-audit`, and `antigravity-purdue-scaling` appear in the session's available skills list.
4. **Verify CLI isolation:** Run `agy-purdue --print "ok"` and confirm your personal `agy` login was not overwritten.
