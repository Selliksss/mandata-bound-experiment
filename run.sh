#!/usr/bin/env bash
# Reproduce the bound experiment against the pinned commit.
set -euo pipefail

COMMIT=0e441fbab3d141026d45c87d627ed2bf18467589
REPO=https://github.com/mandataformat/mandata
DIR=.mandata

if [ ! -d "$DIR/.git" ]; then
  git clone --quiet "$REPO" "$DIR"
fi
git -C "$DIR" fetch --quiet --depth 1 origin "$COMMIT"
git -C "$DIR" checkout --quiet "$COMMIT"
echo "target: $DIR at $(git -C "$DIR" rev-parse HEAD)"

if [ ! -d .venv ]; then
  python3 -m venv .venv
fi
# shellcheck disable=SC1091
. .venv/bin/activate
pip install --quiet -e "$DIR"

echo
python cases/run_cases.py
