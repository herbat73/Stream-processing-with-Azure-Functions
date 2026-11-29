#!/usr/bin/env bash
# Runs every command in .ai/agentic.config.json `validation.commands`, in order,
# and fails closed. CI calls this script (.github/workflows/validate.yml); run it
# locally from any directory to get the same result.
#
# - A missing, non-array or empty command list is an error, never a green run.
# - The list is read from a temp file, not a pipe, so exit codes are not lost.
# - Each command gets </dev/null: without it a command that reads stdin would
#   consume the rest of the list and the skipped commands would go unnoticed.
# - The number of commands executed must equal the number listed.
set -euo pipefail

cd "$(dirname "$0")/../.."
CONFIG=.ai/agentic.config.json
LIST="$(mktemp)"
trap 'rm -f "$LIST"' EXIT

jq -er '.validation.commands
  | if type == "array" and length > 0 and all(.[]; type == "string" and length > 0)
    then .[] else error("validation.commands must be a non-empty array of strings") end' \
  "$CONFIG" > "$LIST"

expected=$(wc -l < "$LIST" | tr -d ' ')
ran=0
group() { if [ -n "${GITHUB_ACTIONS:-}" ]; then echo "::group::$1"; else echo "==> $1"; fi; }
endgroup() { if [ -n "${GITHUB_ACTIONS:-}" ]; then echo "::endgroup::"; fi; }

while IFS= read -r cmd; do
  group "$cmd"
  sh -c "$cmd" </dev/null
  endgroup
  ran=$((ran + 1))
done < "$LIST"

if [ "$ran" -ne "$expected" ]; then
  echo "validation: ran $ran of $expected commands" >&2
  exit 1
fi
echo "validation: all $ran commands passed"
