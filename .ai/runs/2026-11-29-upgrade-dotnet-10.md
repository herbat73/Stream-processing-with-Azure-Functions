# Execution plan: upgrade the Function App to .NET 10

Source doc: .ai/specs/2026-11-29-upgrade-dotnet-10.md (spec PR #3)
Issue: #2

## Goal
Retarget the Function App from `net8.0` to `net10.0` and deploy it on Flex Consumption `dotnet-isolated` `10.0`, with no change to event processing, analytics behavior or any `BACKWARD_COMPATIBILITY.md` surface.

## Scope
- `function-app/function-app.csproj`: target framework, plus `Microsoft.Azure.Functions.Worker` ≥ 2.50.0 and any package bump the build forces
- `infra/main.bicep`: `runtime.version` changes from `'8.0'` to `'10.0'`
- `README.md`, `AGENTS.md`, `CODE_REVIEW.md`: .NET version references

## Non-goals
- Upgrading packages beyond what .NET 10 requires (spec A1)
- Targeting .NET 11 (A2)
- Adding a test project (A3)
- Adding `global.json` (A4)
- Any change to `event-generator/`

## Risks
- The OpenTelemetry worker preview may not resolve against Worker 2.52.0. The fix is to raise it to the lowest stable version that builds.
- Validation can't reach Azure: there's no CI and no tests. End-to-end processing needs a manual `azd up` check.

## Implementation Plan

### Phase 1: Upgrade the Function App to .NET 10
1. Retarget and resolve packages (csproj). Build and publish must show 0 errors and 0 warnings.
2. Set the deploy runtime to `10.0` in `infra/main.bicep`.
3. Update the .NET version references in the docs; `git grep` for .NET 8 must come back clean.
4. Run the full validation gate.

## Progress

PR: #4

> Convention: `- [ ]` pending, `- [x]` done. Append ` — <commit sha>` when a step lands. Do not rename step titles.

### Phase 1: Upgrade the Function App to .NET 10

- [x] 1.1 Retarget and resolve packages — b4d8ef8
- [x] 1.2 Deploy runtime — edd39e5
- [x] 1.3 Docs — 4616f97
- [x] 1.4 Full gate — 4616f97
