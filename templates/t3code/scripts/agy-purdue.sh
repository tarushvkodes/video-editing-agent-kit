#!/bin/zsh
# agy-purdue: run the Antigravity CLI (`agy`) against Purdue Gemini Enterprise
# (`purdue-prod-geminienterprise`, location `us`) WITHOUT overwriting a personal Gmail login.
#
# Why this exists:
#   `agy` keeps one login per $HOME and stores credentials in $HOME/Library/Keychains on macOS.
#   This wrapper creates an isolated HOME (~/.agy-purdue/home) that symlinks all real dotfiles
#   (git, ssh, shell configs) EXCEPT `.gemini` and `Library/Keychains`, forcing `agy` to use
#   file-based auth storage inside ~/.agy-purdue/home/.gemini while keeping plain `agy` untouched.
#
# Optional directory guard:
#   Export AGY_PURDUE_DENY_RE (zsh ERE regex) to refuse starting inside sensitive directories.
#   Example: export AGY_PURDUE_DENY_RE='/(private-repo|secrets)(/|$)'

set -e
real_home="${HOME}"
agy_bin="${AGY_BIN:-$real_home/.local/bin/agy}"

if [[ ! -x "$agy_bin" ]]; then
  agy_bin="$(command -v agy 2>/dev/null || true)"
fi
if [[ -z "$agy_bin" || ! -x "$agy_bin" ]]; then
  print -u2 "agy-purdue: could not find 'agy' binary (checked \$AGY_BIN, ~/.local/bin/agy, and PATH)."
  exit 127
fi

if [[ -n "${AGY_PURDUE_DENY_RE:-}" ]]; then
  for dir in "${PWD:A}" ${(M)@:#/*}; do
    if [[ ${dir:A} =~ $AGY_PURDUE_DENY_RE ]]; then
      print -u2 "agy-purdue: refused — $dir matches AGY_PURDUE_DENY_RE."
      exit 64
    fi
  done
fi

profile="$real_home/.agy-purdue/home"
mkdir -p "$profile/.gemini" "$profile/Library"

link_children() { # $1 source dir, $2 target dir, rest: names to skip
  local src=$1 dst=$2; shift 2
  for entry in "$src"/.*(N) "$src"/*(N); do
    local name=${entry:t}
    (( ${@[(Ie)$name]} )) && continue
    [[ -e $dst/$name || -L $dst/$name ]] || ln -s "$entry" "$dst/$name"
  done
}

link_children "$real_home" "$profile" .gemini .agy-purdue Library
link_children "$real_home/Library" "$profile/Library" Keychains
[[ -e $profile/.gemini/AGENTS.md || ! -e $real_home/.gemini/AGENTS.md ]] || ln -s "$real_home/.gemini/AGENTS.md" "$profile/.gemini/AGENTS.md"

# `gh` reads its auth token from ~/Library/Keychains; capture it before overriding HOME so gh & git HTTPS keep working.
if [[ -z "${GH_TOKEN:-}" ]] && command -v gh >/dev/null 2>&1; then
  _gh_tok=$(gh auth token 2>/dev/null || true)
  [[ -n "$_gh_tok" ]] && export GH_TOKEN="$_gh_tok"
fi

HOME="$profile" exec "$agy_bin" "$@"
