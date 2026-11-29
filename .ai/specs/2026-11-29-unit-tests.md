# Unit tests for the Function App and event generator

Refs: #5

## 📝 TLDR
Today neither component has automated tests, and the validation gate only proves the code compiles (`dotnet build`, `python3 -m compileall`). The proposal adds an xUnit project for the Function App's event parser and pytest tests for the generator's models and wire format, and adds both test runs to the validation gate. Contributors and the agent pipeline will then catch a broken parser or a generator/Function wire-format mismatch before deploy.

## 📝 Problem Statement
- There's no test file anywhere in the repo. `event-generator/pyproject.toml` configures pytest (`testpaths = ["tests"]`, `asyncio_mode = "auto"`), but `event-generator/tests/` doesn't exist.
- The event JSON is a protected contract (`BACKWARD_COMPATIBILITY.md` §1). The generator builds it in **two** places: `VehiclePosition.to_dict()` in `models.py` and the inline dict in `VehicleEventGenerator._create_event_data_optimized` in `generator.py`. The Function parses it in `EventHubsTrigger.ParseVehicleEvent`. Nothing checks that the three agree.
- `CODE_REVIEW.md` lists a generator/Function wire-format mismatch as a blocker, but there's no automated way to detect one.

## 📝 Proposed Solution
1. **.NET:** add a root-level xUnit project `function-app.Tests/` (`net10.0`, a `ProjectReference` to `function-app/function-app.csproj`). Make `ParseVehicleEvent` `internal` (from `private`) and expose internals to the test assembly with `InternalsVisibleTo`.
2. **Python:** add `event-generator/tests/` with pytest tests for `models.py` and the wire format.
3. **Wire-format contract, one source for both languages:** add one sample payload, `contracts/vehicle-event.sample.json`, at the repo root. The Python tests assert that both producers (`to_dict()` and the dict built in `_create_event_data_optimized`) emit exactly its key set. The C# test copies the same file to its output (`<None Include="../contracts/vehicle-event.sample.json" CopyToOutputDirectory="PreserveNewest" />`) and asserts the parser reads every field. A field added on one side without updating the fixture fails a test.
4. **Gate:** add `dotnet test function-app.Tests -nologo` and `sh .ai/scripts/test-generator.sh` to `validation.commands`. The script creates `event-generator/.venv` if missing (already gitignored by `.venv`), installs `-e ".[dev]"` (which already lists `pytest` and `pytest-asyncio`), and runs pytest. That way the gate works in a fresh agent worktree without a manual install.

**Alternatives considered**
- *Put the test project inside `function-app/`.* Rejected: the SDK's default compile glob would pull the test files into the Function build.
- *Make `ParseVehicleEvent` public or move it to a new parser class.* Rejected: public widens the Function's surface for tests' sake, and a new class is a refactor beyond scope. `internal` plus `InternalsVisibleTo` is the standard minimal change.
- *A key list in a Python file plus a copy hard-coded in C#.* Rejected: the two copies can drift silently, which is exactly the failure being guarded against. A committed JSON fixture both sides read has one source.
- *Run `python3 -m pytest` directly in the gate.* Rejected: it fails with `ModuleNotFoundError` in any environment without the dev extras, which includes every fresh agent worktree.

## 📝 Architecture
- New: `contracts/vehicle-event.sample.json` (the shared wire-format fixture); `function-app.Tests/` with `function-app.Tests.csproj` and `EventParsingTests.cs`; `event-generator/tests/` with `test_models.py` and `test_wire_format.py`; `.ai/scripts/test-generator.sh`.
- Changed: `function-app/EventHubsTrigger.cs` (one access modifier, plus an assembly attribute in `function-app/function-app.csproj` via `<InternalsVisibleTo Include="function-app.Tests" />`), `.ai/agentic.config.json` (`validation.commands`), `AGENTS.md` (Tests row and validation commands), `BACKWARD_COMPATIBILITY.md` §1 (fixture pointer), `SDLC.md` (the validation gate list mirrors the config).
- The Function's runtime behavior is unchanged; `internal` isn't visible outside the assembly.

## 📝 Edge Cases & Failure Scenarios
- **`DateTime.Parse` culture:** `ParseVehicleEvent` parses the ISO timestamp with the current culture. Tests use ISO-8601 UTC strings, which parse in any culture. A culture-sensitive failure found while testing is reported, not fixed, here (behavior change out of scope).
- **`_create_event_data_optimized` is async and lives on a class whose constructor takes namespace and hub names.** The test constructs `VehicleEventGenerator("ns.servicebus.windows.net", "hub")` without calling `start()`. The constructor only stores the two names and sets `producer_client = None` (`generator.py:24-35`); credentials and the client are created in `start()`, so no network or credentials are used.
- **Python environment:** `test-generator.sh` bootstraps `event-generator/.venv` on first run (about 30 s with network access) and reuses it afterwards. Offline first runs fail at `pip install`, and the gate reports it as a failure rather than a pass. CI (#6) can call the same script.

## 📝 Risks & Impact Review
- The `validation.commands` change makes every agent run and every `om-check-and-commit` slower. It's a few seconds; acceptable.
- No contract in `BACKWARD_COMPATIBILITY.md` changes. The new tests *freeze* §1 (the wire format), which is the intent.
- Rollback: delete the test folders and revert the config entries.

## Resolved assumptions (autonomous defaults)

| # | Question | Default chosen | Rationale |
|---|---|---|---|
| A1 | Test the `VehicleAnalyticsService` analytics now? | No. Parsing and generator first; analytics after a refactor makes its effects observable (it's all private methods whose only side effect is logging) | Testing log output would be brittle. Issue #5 lists this as non-blocking with the same default. |
| A2 | How is the cross-language wire format checked? | One committed sample payload, `contracts/vehicle-event.sample.json`, read by both test suites | One source, so no drift between two hand-kept lists, and no need to run both toolchains in one test |
| A3 | xUnit or another .NET test framework? | xUnit | The issue names it, and it's the most common choice for .NET Functions samples |
| A4 | Coverage thresholds in the gate? | None | No baseline exists yet. Thresholds can follow once the suite is stable. |

## 📋 Phasing
- **Phase 1:** .NET parser tests
- **Phase 2:** Python tests and the wire-format contract
- **Phase 3:** Gate and docs

Each phase leaves the gate green.

## 📋 Implementation Plan

**Phase 1: .NET parser tests**
1. Make `EventHubsTrigger.ParseVehicleEvent` `internal`, and add `<InternalsVisibleTo Include="function-app.Tests" />` to `function-app/function-app.csproj`. Its return type `VehiclePosition` is already a public top-level class, so there's no accessibility error. A prototype build confirmed this. Check: `dotnet build function-app/function-app.csproj` shows 0 warnings.
2. Add `contracts/vehicle-event.sample.json` (all nine fields, ISO-8601 UTC timestamp). Create `function-app.Tests/` (xUnit, `net10.0`, `ProjectReference` to the Function, the fixture copied to output) with tests for parsing the fixture with every field read correctly, a missing `predictable` (defaults to `true`), malformed JSON (returns null and doesn't throw), and a missing required field (returns null). Construct the trigger with `NullLogger<EventHubsTrigger>.Instance`. Check: `dotnet test function-app.Tests` passes.

**Phase 2: Python tests and wire-format contract**
3. Add `event-generator/tests/test_models.py`: `VehiclePosition.to_dict()` keys and ISO timestamp, `Route.get_distance_between_points` (known distance within tolerance, zero for the same point), and `Vehicle.advance` (moves forward, wraps to the start at the route end). Check: pytest passes.
4. Add `event-generator/tests/test_wire_format.py`: both producers emit exactly the key set of `contracts/vehicle-event.sample.json`, and the `_create_event_data_optimized` body is valid JSON. The `ce-*` message properties are out of scope here, because the Function doesn't read them. Check: pytest passes.

**Phase 3: Gate and docs**
5. Add `.ai/scripts/test-generator.sh` (create `event-generator/.venv` if missing, `pip install -q -e ".[dev]"`, `python -m pytest -q`). Add `dotnet test function-app.Tests -nologo` and `sh .ai/scripts/test-generator.sh` to `validation.commands`. Update `AGENTS.md` (the Tests row and validation commands), `BACKWARD_COMPATIBILITY.md` §1 (point to the fixture as the contract's executable form) and the `SDLC.md` validation-gate list. Check: the full gate passes in a fresh worktree.
