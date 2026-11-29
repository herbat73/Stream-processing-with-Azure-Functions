# Execution plan: unit tests for the Function App and event generator

Source doc: .ai/specs/2026-11-29-unit-tests.md (spec PR #8)
Issue: #5

## Goal
Add the repo's first automated tests: xUnit for the Function's event parser and pytest for the generator. Both check the wire format against one shared JSON fixture, and both run in the validation gate.

## Scope
- New: `contracts/vehicle-event.sample.json`, `function-app.Tests/`, `event-generator/tests/`, `.ai/scripts/test-generator.sh`
- Changed: `function-app/EventHubsTrigger.cs` (`ParseVehicleEvent` becomes `internal`), `function-app/function-app.csproj` (`InternalsVisibleTo`), `.ai/agentic.config.json`, `AGENTS.md`, `SDLC.md`, `BACKWARD_COMPATIBILITY.md` §1

## Non-goals
- Analytics tests (spec A1)
- Coverage thresholds (A4)
- CI (#6)
- Any runtime behavior change

## Risks
- A first run of `test-generator.sh` needs network access for `pip install`.

## Implementation Plan

### Phase 1: .NET parser tests
1. Expose the parser to tests.
2. Add the fixture and the xUnit project.

### Phase 2: Python tests and wire-format contract
3. Model tests.
4. Wire-format tests.

### Phase 3: Gate and docs
5. Add the script, the gate entries and the docs.

## Progress

PR: #9

> Convention: `- [ ]` pending, `- [x]` done. Append ` — <commit sha>` when a step lands. Do not rename step titles.

### Phase 1: .NET parser tests

- [x] 1.1 Expose the parser to tests — 1eb92e8
- [x] 1.2 Add the fixture and the xUnit project — 87a5b63

### Phase 2: Python tests and wire-format contract

- [x] 2.1 Model tests — 9f70df6
- [x] 2.2 Wire-format tests — 6afbe0c

### Phase 3: Gate and docs

- [x] 3.1 Script, gate entries and docs — c79e81d

### Review fixes

- [x] R.1 Gate script reinstalls deps only when the venv is new or pyproject.toml changes — 4ec19da
