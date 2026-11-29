# AGENTS.md

## Project overview

Sample of real-time stream processing on Azure: a Python **event generator** simulates vehicle GPS telemetry and sends it to an **Azure Event Hub** (`vehicle-events`). A **.NET 10 isolated Azure Function** (Flex Consumption plan) consumes the events in batches and runs in-memory analytics: vehicle state, geofencing, speed and congestion checks, ETA predictions and route metrics. Telemetry goes to Azure Monitor through OpenTelemetry. The infrastructure is Bicep built on Azure Verified Modules and deployed with the Azure Developer CLI (`azd up`). Authentication is managed identity / `DefaultAzureCredential` throughout, with no connection strings.

```
event-generator (Python) ──CloudEvent data JSON──▶ Event Hub "vehicle-events" ──batch──▶ function-app (.NET 10)
```

## Task routing

| When the task involves… | Read first | Key rules |
|---|---|---|
| Event processing / Function trigger | `function-app/EventHubsTrigger.cs`, `function-app/host.json` | Batch trigger (`EventData[]`) on hub `vehicle-events`, connection prefix `EventHubConnection`. One bad message must not fail the batch: parse errors are counted and logged, never rethrown. The JSON field names (`agency`, `routeTag`, `vehicleId`, `lat`, `lon`, `heading`, `speedKmHr`, `timestamp`, `predictable`) are a contract with the generator (see `BACKWARD_COMPATIBILITY.md`). |
| Analytics logic (geofences, speed, ETA, route metrics) | `function-app/VehicleAnalyticsService.cs` | State lives in memory per instance. It is not shared across the up-to-32 scaled-out instances and is lost on restart, so don't add logic that assumes global or durable state without introducing a store. Per-event failures are caught and logged. |
| Function host, DI, observability | `function-app/Program.cs`, `function-app/function-app.csproj`, `function-app/host.json` | OpenTelemetry with the Azure Monitor exporter, authenticated with `DefaultAzureCredential`. `telemetryMode: OpenTelemetry` in `host.json` must stay. `Nullable` is enabled; keep the build warning-free. |
| Event generator (simulation, sending) | `event-generator/vehicle_generator/generator.py`, `models.py` | Async (`azure-eventhub` aio + `asyncio`), `DefaultAzureCredential` only. The wire format is built in two places, `VehiclePosition.to_dict()` and the inline dict in `_create_event_data_optimized`: change both. Batches are sized with `create_batch` / `ValueError` handling. Don't add connection-string auth. |
| Generator CLI | `event-generator/vehicle_generator/cli.py`, `event-generator/README.md`, `event-generator/.env.template` | Click group with `feed`, `agencies` and `routes` commands. `EVENT_HUB_NAMESPACE` and `EVENT_HUB_NAME` come from env/`.env`. Keep the README and `.env.template` in sync with options. |
| Python packaging / deps | `event-generator/pyproject.toml` | Python ≥ 3.10, SPDX `license`, `cloudevents` pinned `<2`. Black line length is 100 and mypy is strict (dev extras). Tests live in `tests/` (see the Tests row). |
| Infrastructure (Bicep) | `infra/main.bicep`, `infra/main.parameters.json`, `infra/abbreviations.json` | Use Azure Verified Modules (`br/public:avm/...`) with pinned versions. RBAC uses role-definition IDs for managed identities (no keys). App settings such as `EventHubConnection__*` and `AzureWebJobsStorage__accountName` must match the Function's binding names. Outputs are consumed by the postprovision scripts. |
| Deployment / azd hooks | `azure.yaml`, `infra/scripts/postprovision.sh`, `infra/scripts/postprovision.ps1` | The `.sh` and `.ps1` hooks are twins: change both. They read `eventHubNamespaceFqdn` and `eventHubName` from `azd env get-values` and write `event-generator/.env`. |
| Docs | `README.md`, `event-generator/README.md` | The README front-matter block is Azure Samples metadata, so keep its keys. |
| Tests | `function-app.Tests/`, `event-generator/tests/`, `contracts/vehicle-event.sample.json` | xUnit (`net10.0`) for the Function, at the repo root and never inside `function-app/` (its compile glob would pull the tests in). The parser is `internal`, exposed via `InternalsVisibleTo`. pytest + pytest-asyncio for the generator, run through `.ai/scripts/test-generator.sh` (bootstraps `event-generator/.venv`). The wire format is checked by both suites against the one JSON fixture: change the fixture together with any field change. Analytics tests are deferred until `VehicleAnalyticsService` has observable effects. |
| CI | `.github/workflows/validate.yml`, `.ai/scripts/run-validation.sh` | The `validate` workflow runs on every PR and push to `main`. It reads the gate from `validation.commands` through `run-validation.sh` (fail-closed; run the same script locally), then a CI-only `az bicep build` of `infra/main.bicep` with no deployment. Change the gate in `.ai/agentic.config.json`, never in the workflow. Actions are pinned to major tags. |

## Validation commands

Run in this order from the repo root, as configured in `.ai/agentic.config.json`:

1. `dotnet build function-app/function-app.csproj -nologo`
2. `python3 -m compileall -q event-generator/vehicle_generator`
3. `dotnet test function-app.Tests -nologo`
4. `sh .ai/scripts/test-generator.sh` (first run creates `event-generator/.venv` and needs network access for `pip install`)

## Agent skills on Windows

`.claude/skills` is a symlink to `.agents/skills`. On Windows, clone with symlinks enabled (Developer Mode on, then `git config --global core.symlinks true` before cloning). Otherwise Git writes a plain text file and Claude Code finds no skills; as a fallback, copy `.agents/skills` to `.claude/skills` locally.

## Never

- Commit `local.settings.json`, `event-generator/.env`, `.azure/` or any key or connection string.
- Replace managed identity / `DefaultAzureCredential` with keys or SAS connection strings.

## Process docs

- `SDLC.md`: ticket flow, labels, claim protocol
- `CODE_REVIEW.md`: review rules for this repo
- `BACKWARD_COMPATIBILITY.md`: protected contract surfaces
- `.ai/agentic.config.json`: agent pipeline configuration
