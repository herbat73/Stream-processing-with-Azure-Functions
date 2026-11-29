#!/bin/sh
# Runs the event generator's pytest suite in a local venv (event-generator/.venv,
# gitignored), creating it and installing the dev extras on first use, so the
# validation gate works in a fresh checkout or agent worktree.
set -eu
cd "$(dirname "$0")/../../event-generator"
if [ ! -x .venv/bin/python ]; then
  python3 -m venv .venv
fi
.venv/bin/python -m pip install -q --disable-pip-version-check -e ".[dev]"
.venv/bin/python -m pytest -q
