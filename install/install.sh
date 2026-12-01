#!/usr/bin/env bash
# EB Meta Ads skill installer (Mac). Safe to run again to update.
#   bash install.sh                  full install
set -euo pipefail

SRC="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DEST="$HOME/.claude/skills/eb-meta-ads"
ENVDIR="$HOME/.eb-meta-ads"
PY="$ENVDIR/venv/bin/python"

b=$(tput bold 2>/dev/null || true); n=$(tput sgr0 2>/dev/null || true)
step() { printf "\n${b}[%s/5] %s${n}\n" "$1" "$2"; }
fail() { printf "\n${b}Setup stopped:${n} %s\nSend a screenshot of this window to Edu.\n" "$1"; exit 1; }

step 1 "Copying the skill into Claude Code"
mkdir -p "$HOME/.claude/skills"
if [ "$SRC" != "$DEST" ]; then
  rm -rf "$DEST.new"
  cp -R "$SRC" "$DEST.new"
  rm -rf "$DEST"
  mv "$DEST.new" "$DEST"
fi
echo "  ok  $DEST"

step 2 "Getting uv (installs Python for the skill, nothing system-wide)"
UV="$(command -v uv || true)"
[ -z "$UV" ] && [ -x "$HOME/.local/bin/uv" ] && UV="$HOME/.local/bin/uv"
if [ -z "$UV" ]; then
  curl -LsSf https://astral.sh/uv/install.sh | env UV_NO_MODIFY_PATH=1 sh >/dev/null || fail "could not download uv (check the internet connection)"
  UV="$HOME/.local/bin/uv"
fi
echo "  ok  $UV"

step 3 "Creating the skill's Python and installing Playwright + Pillow"
mkdir -p "$ENVDIR"
[ -x "$PY" ] || "$UV" venv "$ENVDIR/venv" --python 3.12 --quiet || fail "could not create the Python environment"
"$UV" pip install --python "$PY" --quiet --upgrade playwright pillow || fail "could not install playwright/pillow"
echo "  ok  $PY"

step 4 "Downloading the headless browser used for ad screenshots (about 150 MB, once)"
"$PY" -m playwright install chromium >/dev/null || fail "could not download Chromium"
echo "  ok  chromium"

step 5 "Self-test"
"$PY" "$DEST/scripts/selftest.py" || fail "self-test failed"


printf "\n${b}All set.${n}\n"
echo "Next: restart Claude Code, then type:   set up eb-meta-ads"
echo "Claude will check your Meta, Google Drive and ClickUp connections with you."
