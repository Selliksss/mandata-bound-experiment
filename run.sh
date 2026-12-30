#!/usr/bin/env bash
# Reproduce the bound experiment against the pinned commit.
# Two halves: the registered case set (cases/), then the discrimination harness (harness.py).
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

export PYTHONPATH="$PWD/$DIR/src"

echo
echo "=== the registered case set (bounds) ==="
python cases/run_cases.py

echo
echo "=== the registered case set (confirm, decay, credentials, delegation, adapters) ==="
python cases/run_cases2.py

echo
echo "=== the discrimination harness ==="
python harness.py
