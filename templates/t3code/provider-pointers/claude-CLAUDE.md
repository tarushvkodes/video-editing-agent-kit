# Claude Code in T3

Read and follow `~/.t3/AGENTS.md` first. It is the source of truth for every T3 provider. This file adds only Claude Code quirks.

## pstack in Claude Code

Load `pstack` skills by reading `<pstack>/skills/<name>/SKILL.md` where `<pstack>` is the highest version directory under `${CLAUDE_CONFIG_DIR:-$HOME/.claude}/plugins/cache/cursor-plugins/pstack/`. On the first call in a session, also read `<pstack>/docs/harness/claude-code.md`, mapping subagent `Agent` / `Task` calls to T3 `delegate_task`.
