# Execution plan: CI workflow that runs the validation gate

Source doc: .ai/specs/2026-11-29-ci-validation.md (spec PR #10)
Issue: #6

## Goal
Run the validation gate (read from `.ai/agentic.config.json`) plus a CI-only Bicep compile on GitHub Actions for every PR and every push to `main`, failing closed.

## Scope
- New: `.github/workflows/validate.yml`, plus `.ai/scripts/run-validation.sh`, the fail-closed gate loop, kept as a script so the exact CI code can be run and tested locally
- Changed: the CI row in `AGENTS.md`, and the Validation gate section of `SDLC.md`

## Non-goals
- Branch protection (A1)
- Caching (A2)
- SHA-pinning (A3)
- Adding Bicep to `validation.commands` (A4)

## Risks
- The Bicep step can't be run locally: there's no Azure CLI. Its success path is proven by this PR's own run.

## Implementation Plan

### Phase 1: CI workflow
1. Add the gate script and the workflow.
2. Update the docs.
3. Prove it on this PR.

## Progress

PR: #11

> Convention: `- [ ]` pending, `- [x]` done. Append ` — <commit sha>` when a step lands. Do not rename step titles.

### Phase 1: CI workflow

- [x] 1.1 Gate script and workflow — 78770ff
- [x] 1.2 Docs — 540feb1
- [x] 1.3 Proven on this PR — run 46276368230 (green, 4/4 commands)
