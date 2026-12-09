---
name: antigravity-purdue-scaling
description: >-
  Generalized capacity formulas, two-lane concurrency sizing, shared RPM quota math,
  and macOS resource optimization for orchestrating large multi-agent swarms on
  Purdue Antigravity / Gemini Enterprise (`antigravity_purdue`, `businessaicode.googleapis.com`).
  Use whenever sizing parallel worker waves, maximizing token throughput (TPS),
  separating heavy local-compute builds from pure-LLM agents, or recovering from
  `HTTP 429 RESOURCE_EXHAUSTED` per-user RPM limits.
---

# Antigravity Purdue Multi-Agent Scaling & TPS Playbook

Use this playbook to size concurrent `delegate_task` waves on `antigravity_purdue` (`businessaicode.googleapis.com`) for **maximum effective tokens/sec (TPS)** with **zero critical-path `429` failures** and **zero host swap thrash** on any workstation.

## 1. Core Queueing & Concurrency Formulas

### Effective Throughput Under a Shared RPM Cap
`businessaicode.googleapis.com` enforces a **single shared per-user RPM bucket** (`Requests per minute per user`) across **all** routed models (`gemini-4-neon`, `gemini-4-carbon`, `claude-opus-5-5`). Model diversity improves review quality, **not** aggregate RPM capacity. Swarms hit RPM long before TPM or daily token caps.

```text
Effective_TPS = (RPM_cap * Mean_Tokens_per_Request) / 60
```

### Little's Law Equilibrium Concurrency (`L*`)
Let `W_turn` be mean wall-clock seconds per LLM request-response turn (streaming + thinking + batched tool execution):

```text
L* = (RPM_cap / 60) * W_turn
```

- **Never spawn a 1,000-agent client-paced swarm.** Once live agents `N >= L*`, extra agents add **0 TPS**, trigger a convoy effect (10–15x slower time-to-first-result), evict provider prompt caches between spaced turns, and blow up local RAM/swap (`~60 MB/agent * 1,000 = ~60 GB` working set).
- **Scale the task queue, not the live process count:** keep `N ≈ 0.65 * L* .. 0.85 * L*` continuously active workers pulling from an unbounded task queue.

### Host-Parameterized Two-Lane Sizing
Separate **Class A (Heavy Local Compute)** from **Class B (Pure-LLM / Lightweight Probes `< 60 MB`)** into two independent concurrency pools:

```text
Lane_A_cap (Heavy Compute: CadQuery, MuJoCo, FEA, pytest, compilers)
  = min(P_cores, floor(0.35 * RAM_GiB / Peak_Proc_GiB))

Lane_B_cap (Pure-LLM / Read-Only / Review / Synthesis `agy` procs)
  = min(floor(0.80 * L*), floor(0.40 * RAM_GiB / 0.10))
```

**Measured Apple Silicon Reference (`15 cores = 5P + 10E`, `24.0 GiB` RAM, Purdue GE):**
- **Lane A (Heavy Compute):** `4–6` concurrent workers max (`600–2,426 MB` RSS, `1–3` cores/proc).
- **Lane B (Pure-LLM `agy`):** `45–80` concurrent agents sweet spot (`~60–127 MB` compressed RSS/agent, `< 0.1` core/agent → `0` HTTP 429s, `< 9 GB` total `agy` RSS, `< 15` load avg).
- **Empirical Saturation Ceiling:** `~130` `agy` procs trips both `load > 15` (`20.43`) and `HTTP 429 RESOURCE_EXHAUSTED`.

## 2. Five-Lever Execution Recipe

Apply all five levers before launching large swarms:

1. **Pin numerical threads on every heavy local-compute command** (prevents nested OpenBLAS/OpenMP arenas from multiplying RSS and starving P-cores):
   ```bash
   export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 NUMEXPR_NUM_THREADS=1
   ```
2. **Enforce max reasoning budgets on substantive tasks** (`Tokens_per_Request` multiplier):
   - `gemini-4-neon`: `{"thought_level": "xhigh"}`
   - `claude-opus-5-5`: `{"thought_level": "max"}`
   - `gemini-4-carbon`: `{"thought_level": "high"}`
3. **Mandate batched parallel tool calls in every delegated brief** (prevents short chattering 1-line turns that collapse `L*` to `< 20` agents and waste RPM):
   > Include verbatim in briefs: *"Execution efficiency rule (shared upstream RPM budget): batch independent parallel file reads, greps, and read-only probe commands into multi-tool turns instead of issuing sequential single-file turns."*
4. **Reclaim filesystem cache & git metadata between waves:**
   - Prune finished temporary build exports (`/tmp/...`) and completed worktrees (`git worktree prune`) before expanding concurrency.
5. **Partition waves into Priority-0 vs. Priority-1 for deterministic load shedding:**
   - **Priority-0 (Protected Critical Path):** active fixers, blind review councils, integration/merge gates.
   - **Priority-1 (Sheddable Exploration):** wide speculative audits and late-wave discovery fan-outs.
   - **On first `HTTP 429` or `load > N_cores`:** immediately cancel excess Priority-1 tasks via `task_cancel` (remember `taskId` uses `node:...`, mapped from `threadId` via `.replace("thread:", "node:", 1)`) until active count drops back into the `45–80` sweet spot. `429` uses a rolling 1-minute window and does **not** lock the account.

## 3. Quick Health & Recovery Check

```bash
# Live host & agy footprint snapshot (macOS)
ps -eo rss,pcpu,comm | awk '/agy/{n++; r+=$1; c+=$2} END{printf "agy_procs=%d total_rss=%.2fGB per_agent=%.1fMB cpu=%.1f%%\n", n, r/1048576, (n?r/1024/n:0), c}'
sysctl -n vm.loadavg vm.swapusage
```

- **Green:** `agy_procs <= 80`, `load_1m < N_cores`, `0` recent `HTTP 429`s.
- **Yellow:** `agy_procs 85–100` or `load_1m >= N_cores` → hold new speculative waves; let active turns finish.
- **Red:** Any `HTTP 429 RESOURCE_EXHAUSTED` or `fetchConfig` deadline spike → immediately shed Priority-1 threads back to `<= 80` and retry any failed Priority-0 task once.
