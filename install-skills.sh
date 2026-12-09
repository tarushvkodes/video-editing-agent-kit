#!/usr/bin/env bash
# Install all bundled skills into ~/.agents/skills/ and symlink them into Claude, Codex, and Gemini/Antigravity.
# T3 Code's Antigravity provider instances symlink their config/skills -> ~/.gemini/config/skills automatically.
#
# Usage:
#   ./install-skills.sh [--home /path/to/home] [--dry-run] [--install-agy-purdue]
set -euo pipefail

KIT_DIR="$(cd "$(dirname "$0")" && pwd)"
TARGET_HOME="$HOME"
DRY_RUN=0
INSTALL_AGY_PURDUE=0

while [[ $# -gt 0 ]]; do
  case "$1" in
    --home)
      TARGET_HOME="$2"
      shift 2
      ;;
    --dry-run)
      DRY_RUN=1
      shift
      ;;
    --install-agy-purdue)
      INSTALL_AGY_PURDUE=1
      shift
      ;;
    -h|--help)
      sed -n '2,8p' "$0"
      exit 0
      ;;
    *)
      echo "Unknown option: $1" >&2
      exit 2
      ;;
  esac
done

CANONICAL_DIR="${TARGET_HOME}/.agents/skills"
LINK_ROOTS=(
  "${TARGET_HOME}/.claude/skills"
  "${TARGET_HOME}/.codex/skills"
  "${TARGET_HOME}/.gemini/config/skills"
)

run() {
  if [[ "$DRY_RUN" -eq 1 ]]; then
    printf '[dry-run] %s\n' "$*"
  else
    "$@"
  fi
}

run mkdir -p "$CANONICAL_DIR"
for root in "${LINK_ROOTS[@]}"; do
  run mkdir -p "$root"
done

installed=0
for skill_path in "$KIT_DIR"/skills/*; do
  [[ -d "$skill_path" ]] || continue
  name="$(basename "$skill_path")"
  dest="${CANONICAL_DIR}/${name}"
  if [[ -L "$dest" ]]; then
    run rm -f "$dest"
  fi
  run mkdir -p "$dest"
  if [[ "$DRY_RUN" -eq 1 ]]; then
    printf '[dry-run] cp -R %s/. %s/\n' "$skill_path" "$dest"
  else
    cp -R "$skill_path"/. "$dest"/
  fi
  for root in "${LINK_ROOTS[@]}"; do
    link="${root}/${name}"
    if [[ -L "$link" || ! -e "$link" ]]; then
      run ln -sfn "$dest" "$link"
    else
      echo "SKIP: $link already exists as a real directory/file (not overwriting)."
    fi
  done
  installed=$((installed + 1))
done

if [[ "$INSTALL_AGY_PURDUE" -eq 1 ]]; then
  run mkdir -p "${TARGET_HOME}/.local/bin"
  run cp "${KIT_DIR}/templates/t3code/scripts/agy-purdue.sh" "${TARGET_HOME}/.local/bin/agy-purdue"
  run chmod +x "${TARGET_HOME}/.local/bin/agy-purdue"
  echo "Installed ${TARGET_HOME}/.local/bin/agy-purdue"
fi

echo "Done: installed ${installed} skill(s) into ${CANONICAL_DIR} and linked across Claude, Codex, and Gemini/Antigravity."
