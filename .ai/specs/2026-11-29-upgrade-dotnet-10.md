# Upgrade the Function App to .NET 10

Refs: #2

## 📝 TLDR
The Function App (`function-app/`) targets .NET 8, and Azure deploys it on the `dotnet-isolated` `8.0` runtime. The proposal is to target `net10.0` and deploy on `dotnet-isolated` `10.0`. That moves the app to the current LTS release; .NET 8 LTS support ended on 10 Nov 2026. Event processing, analytics behavior and every contract in `BACKWARD_COMPATIBILITY.md` stay unchanged.

## 📝 Problem Statement
- `function-app/function-app.csproj:3` sets `<TargetFramework>net8.0</TargetFramework>`.
- `infra/main.bicep:230-231` deploys the Flex Consumption app with runtime `dotnet-isolated` / `8.0`.
- .NET 8 LTS support ends on 10 Nov 2026. .NET 10 is the current LTS and is supported for the isolated worker on Flex Consumption, which requires `Microsoft.Azure.Functions.Worker` ≥ 2.50.0 and `Microsoft.Azure.Functions.Worker.Sdk` ≥ 2.0.5 ([Microsoft isolated worker guide](https://learn.microsoft.com/azure/azure-functions/dotnet-isolated-process-guide)).
- The project pins `Microsoft.Azure.Functions.Worker` 2.1.0, below the .NET 10 minimum.
- The issue author (#2) asks for the upgrade "and all necessary changes".

## 📝 Proposed Solution
Make a version-only upgrade of the Function App, its deployment runtime and the docs, in one PR:

1. Retarget `function-app.csproj` to `net10.0`.
2. Raise `Microsoft.Azure.Functions.Worker` to the latest stable 2.x (2.52.0 at the time of writing), and confirm `Microsoft.Azure.Functions.Worker.Sdk` is at least 2.0.5 (it's 2.0.5 today, so no bump is needed). Raise any other package **only** when the .NET 10 build or the Worker bump requires it, and record each such bump with its reason in the PR.
3. Set the Flex Consumption `runtime.version` in `infra/main.bicep` to `'10.0'`.
4. Update the .NET version references in `README.md`, `AGENTS.md` and `CODE_REVIEW.md`.

**Alternatives considered**
- *Target .NET 11* (GA in Azure Functions as of Nov 2026). Rejected: the issue asks for 10, and 10 is LTS (supported to Nov 2028) while 11 is a short-term release.
- *Also move all packages to their latest versions* (e.g. the OpenTelemetry preview → stable). Deferred: it widens the blast radius beyond the runtime change and can go in a separate dependency PR. See Resolved assumptions A1.
- *Multi-target `net8.0;net10.0`*. Rejected: Azure Functions runs one runtime version per app, so a second target adds build time with no consumer.

## 📝 Architecture
Only the Function App's build target, its NuGet references and the deployed runtime change. The Python event generator, the Event Hub wire format, the bindings (`vehicle-events`, `EventHubConnection`), app settings, RBAC and the Bicep outputs are untouched.

```mermaid
flowchart LR
  gen["event-generator (Python) — unchanged"] --> hub["Event Hub vehicle-events — unchanged"]
  hub --> fn["function-app — CHANGED: net8.0 → net10.0"]
  bicep["infra/main.bicep — CHANGED: runtime 8.0 → 10.0"] -. deploys .-> fn
```

The only cross-system effect is the deployed runtime: the next `azd provision` switches the existing app to `dotnet-isolated` 10.0, and the next `azd deploy` ships the `net10.0` build.

## 📝 Edge Cases & Failure Scenarios
- **Mismatched deploy order:** deploying `net10.0` code to an app still on the 8.0 runtime fails at worker startup. Mitigation: `azd up` provisions before deploying. The PR body states that `azd provision` must run before `azd deploy` (or simply `azd up`).
- **Flex Consumption startup failure** (`dotnet exited with code 150`): reported for .NET 10 on Flex Consumption in [azure-functions-dotnet-worker#3351](https://github.com/Azure/azure-functions-dotnet-worker/issues/3351). It was closed after a platform-side fix in Aug 2026, so no repo change is expected. If it recurs, the workaround documented there is to toggle the app setting `WEBSITE_USE_PLACEHOLDER_DOTNETISOLATED`.
- **OpenTelemetry worker package compatibility:** `Microsoft.Azure.Functions.Worker.OpenTelemetry` 1.1.0-preview6 may not resolve against Worker 2.52.0. If restore or the build fails, raise it to the stable 1.1.0 or later (allowed by step 2 of the solution).
- **Developer machines with only the .NET 8 SDK:** local builds fail with a "target framework not supported" error. Mitigation: the README prerequisite changes to the .NET 10 SDK.

## 📝 Risks & Impact Review
- **Deployed environments:** every existing azd environment is moved to the 10.0 runtime on its next provision. Rollback means reverting the PR and re-running `azd up`; there is no data or schema involved.
- **Contracts:** none of the `BACKWARD_COMPATIBILITY.md` surfaces change. The runtime version is not a listed contract.
- **Validation limits:** the repo has no tests or CI. Local evidence is the validation gate (`dotnet build`) plus a `dotnet publish` of the Function App. End-to-end processing on Azure (Flex Consumption cold start, Event Hub trigger, OpenTelemetry export) needs an `azd up` against a real subscription, which automation can't run here. A human must check it before or right after merge.

## Resolved assumptions (autonomous defaults)

| # | Question | Default chosen | Rationale |
|---|---|---|---|
| A1 | Bump all packages to latest, or only what .NET 10 requires? | Only what's required: `Microsoft.Azure.Functions.Worker` → latest stable 2.x, plus any bump the build forces, each justified in the PR | Smallest blast radius. Unrelated upgrades belong in their own dependency PR. |
| A2 | Target .NET 10 or the newer .NET 11? | .NET 10 | The issue asks for 10, and it's LTS. |
| A3 | Should this PR also add a test project? | No. Verify with build + publish, and document the manual Azure check | No behavior changes, and adding test infrastructure is a separate capability. |
| A4 | Pin the SDK with `global.json`? | No | The repo has none today. Adding one forces an exact SDK on every contributor and is easy to add later. |

## 📋 Phasing
- **Phase 1:** Retarget the app, packages and runtime, then update docs. This ships the upgrade.

## 📋 Implementation Plan

**Phase 1: Upgrade the Function App to .NET 10**

All steps ship in one PR. The code target and the Bicep runtime must reach an environment together (via `azd up`), so intermediate commits are not deployed on their own.

1. **Retarget and resolve packages.** In `function-app/function-app.csproj`, set `TargetFramework` to `net10.0` and `Microsoft.Azure.Functions.Worker` to the latest stable 2.x (≥ 2.50.0). Confirm `Microsoft.Azure.Functions.Worker.Sdk` ≥ 2.0.5. If restore or the build reports incompatibilities (e.g. the OpenTelemetry worker preview), raise only the offending packages to the lowest stable version that builds, and note each one in the PR. Fix any new .NET 10 analyzer warnings rather than suppressing them, because the build must stay warning-free (`AGENTS.md`). Check: `dotnet build function-app/function-app.csproj` and `dotnet publish function-app/function-app.csproj -c Release` both succeed with 0 errors and 0 warnings.
2. **Deploy runtime.** In `infra/main.bicep`, change the Flex Consumption `runtime.version` from `'8.0'` to `'10.0'`. Check: the Bicep diff is exactly that one value. A Bicep compile is optional where the CLI is available.
3. **Docs.** Replace the .NET 8 references with .NET 10 in `README.md` (prerequisites, architecture diagram, feature text, the deployment section), `AGENTS.md` and `CODE_REVIEW.md`. Check: `git grep -nE "NET 8|net8|'8\.0'" -- README.md AGENTS.md CODE_REVIEW.md function-app infra` returns nothing (tracked files only, so local `bin/` and `obj/` output is ignored).
4. **Full gate.** Run every `validation.commands` entry. The PR body records the manual Azure check (`azd up`, generate events, confirm the function processes batches and telemetry appears in Application Insights).
