#!/bin/sh
# Runs the event generator's pytest suite in a local venv (event-generator/.venv,
# gitignored), creating it and installing the dev extras on first use, so the
# validation gate works in a fresh checkout or agent worktree.
#
# pip only runs when the venv is new or pyproject.toml changed since the last
# install (tracked by a stamp file), so later runs need no network access.
set -eu
cd "$(dirname "$0")/../../event-generator"
STAMP=.venv/.dev-extras-installed
if [ ! -x .venv/bin/python ]; then
  python3 -m venv .venv
fi
if [ ! -f "$STAMP" ] || [ pyproject.toml -nt "$STAMP" ]; then
  .venv/bin/python -m pip install -q --disable-pip-version-check -e ".[dev]"
  touch "$STAMP"
fi
.venv/bin/python -m pytest -q
