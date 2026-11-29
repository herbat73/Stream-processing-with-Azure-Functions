# Move the Functions Worker OpenTelemetry package off its preview release

Refs: #7

## 📝 TLDR
The Function App's telemetry wiring depends on a prerelease package, `Microsoft.Azure.Functions.Worker.OpenTelemetry` `1.1.0-preview6`. The proposal moves it to the stable `1.2.0`, so the telemetry path depends only on supported, stable packages. No code or configuration changes, and no other package is expected to move (dependency check below; a forced bump is handled under Edge Cases).

## 📝 Problem Statement
- `function-app/function-app.csproj:17` references `1.1.0-preview6`. Stable `1.1.0` and `1.2.0` are published on NuGet. Preview packages carry no support guarantee, and they were deliberately left out of the .NET 10 upgrade (issue #2, implemented in PR #4; that spec's assumption A1) to keep that PR small.
- It's the only prerelease package left in the Function App.

## 📝 Proposed Solution
Change the one `PackageReference` to `1.2.0`, the latest stable.

Dependency check, read from the published nuspecs on 2026-11-29: `1.2.0` requires `Microsoft.Azure.Functions.Worker.Core` ≥ 2.52.0 and `OpenTelemetry` / `OpenTelemetry.Api` / `OpenTelemetry.Extensions.Hosting` ≥ 1.13.1. The project already has `Microsoft.Azure.Functions.Worker` 2.52.0 and `OpenTelemetry.Extensions.Hosting` 1.15.3. So **no companion bump is needed**, and the explicit 1.15.3 keeps `OpenTelemetry.Api` on the advisory-patched version (GHSA-g94r-2vxg-569j, fixed in PR #4).

`Program.cs` (`AddOpenTelemetry().UseFunctionsWorkerDefaults().UseAzureMonitorExporter(...)`) compiles unchanged. A prototype build against `1.2.0` on 2026-11-29 had 0 errors and 0 warnings, with no prerelease package left and `OpenTelemetry.Api` resolved to 1.15.3. Step 1 repeats that check on the branch.

**Alternatives considered**
- *Stable `1.1.0`, the smallest step from preview6.* Rejected: `1.2.0` only adds behavior (baggage propagation, honoring `OTEL_SERVICE_NAME` and `OTEL_RESOURCE_ATTRIBUTES`), its requirements are already met, and stopping at 1.1.0 just schedules another bump.
- *Also bump `Azure.Monitor.OpenTelemetry.Exporter` 1.4.0.* Rejected: it isn't preview, nothing forces it, and #7 lists other upgrades as a non-goal.

## 📝 Architecture
- Changed: `function-app/function-app.csproj`, one version.
- What runtime telemetry changes, per the package release notes:
  - `1.1.0` aligned the worker's telemetry with OpenTelemetry semantic conventions v1.37, so worker-emitted span attributes may be renamed relative to preview6.
  - `1.2.0` adds baggage propagation to the worker, and `FunctionsResourceDetector` stops adding `service.name` / `service.version` when `OTEL_SERVICE_NAME` or `OTEL_RESOURCE_ATTRIBUTES` is set. Neither variable is set anywhere in this repo (`infra/`, `host.json`, the app settings), so resource attributes stay as they are.
- **Known consumers of telemetry names:** the two KQL queries in `README.md` (around line 320). They filter `operation_Name == 'EventHubsTrigger'` and read `customDimensions['messaging.batch.message_count']`. These must still return data after deploy.

## 📝 Edge Cases & Failure Scenarios
- **Renamed attribute under semconv v1.37:** the README query's `NumberOfEvents` column comes back empty. Step 3 runs before merge so this is found on the PR, and the README query is updated there to the observed attribute name. There's no code impact.
- **The build reports a new NU190x advisory or a version conflict:** raise only the offending package to the lowest version that clears it, and record why in the PR (the same rule as #4).

## 📝 Risks & Impact Review
- No contract in `BACKWARD_COMPATIBILITY.md` changes. `CODE_REVIEW.md` requires the OpenTelemetry wiring to stay intact; `Program.cs` and `host.json` are untouched.
- **Verification limit:** telemetry export (managed identity → Application Insights) can't be exercised by the test suites or CI. It needs `azd up` plus the README queries, run by a human. The implementation PR carries `needs-qa` for this. `qaGate` is off, so it's advisory.
- Rollback: revert the one-line change and redeploy.

## Resolved assumptions (autonomous defaults)

| # | Question | Default chosen | Rationale |
|---|---|---|---|
| A1 | Target stable `1.1.0` or `1.2.0`? | `1.2.0` | Its requirements are already met and it only adds behavior |
| A2 | Update `README.md` KQL queries proactively? | No. The pre-merge deploy check (Step 3) decides; if a column comes back empty, the query is fixed in the same PR | The rename risk is real: semconv v1.37 can rename `messaging.batch.message_count`. But the replacement name, and whether the host or the worker emits it, can only be read from real telemetry, so editing now would be a guess |
| A3 | Add a test for the telemetry wiring? | No | The existing suites cover parsing and the generator; telemetry export needs a live Azure resource, so the manual check stands |

## 📋 Phasing
- **Phase 1:** Bump the package and verify.

## 📋 Implementation Plan

**Phase 1: Stable OpenTelemetry worker package**

1. **Bump** `Microsoft.Azure.Functions.Worker.OpenTelemetry` to `1.2.0` in `function-app/function-app.csproj`. Check: `dotnet build` and `dotnet publish -c Release` show 0 errors and 0 warnings (including NuGet audit); `dotnet list package --include-transitive` shows no `-preview`/`-beta`/`-rc` direct references and `OpenTelemetry.Api` ≥ 1.15.3.
2. **Full gate:** run `.ai/scripts/run-validation.sh` (all `validation.commands`). The PR's `validate` CI run must be green. The gate's `dotnet build` doesn't fail on warnings, so the 0-warnings check stays an explicit part of Step 1. Making warnings fatal in the gate is a pre-existing gap, out of scope here.
3. **Pre-merge deploy check (human):** label the PR `needs-qa`. Its body lists the check: `azd up` from the PR branch, run the generator, and confirm both README KQL queries return rows, including a non-empty `NumberOfEvents`. If a column is empty, update the README query to the observed attribute name in this PR before merge. Automation can't run this step (no Azure access). It is reported as pending, never as passed.
