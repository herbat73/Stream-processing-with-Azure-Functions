# Code review rules

These rules apply to every PR, whether a human or `om-code-review` / `om-auto-review-pr` does the review. They add to the built-in review checklist and don't replace it.

## Priorities (in order)

1. **Correctness of the event pipeline.** Events produced by the generator must still parse in the Function, and nothing may silently drop a batch.
2. **Security / identity.** Managed identity and RBAC stay least-privilege, with no secrets in code, config or logs.
3. **Contracts.** Anything listed in `BACKWARD_COMPATIBILITY.md`.
4. **Throughput and cost.** This is a high-throughput sample (thousands of events/s, scale to 32 instances).
5. Readability and consistency.

## Repo-specific checks

### Function App (.NET 10 isolated, `function-app/`)

- The trigger keeps processing the rest of the batch when one message fails. A thrown exception from `Run` retries or skips the whole batch, so it's a **blocker** unless it's intended and explained.
- A change to the event-to-`VehiclePosition` mapping in `EventHubsTrigger.ParseVehicleEvent` must match both producers: `VehiclePosition.to_dict()` in `models.py` and the inline dict in `generator.py` `_create_event_data_optimized`. Check all sides in the same PR.
- No blocking calls (`.Result`, `.Wait()`) inside async paths. Don't add per-event allocations or I/O in hot loops without justification.
- In-memory state in `VehicleAnalyticsService` is per instance. Flag new logic that assumes cross-instance or durable state.
- Logging: prefer structured templates (`LogInformation("Processed {Count}", n)`) in new code. Existing interpolated strings may stay, but don't add more. Don't log full payloads per event at Information level (cost at volume).
- Keep OpenTelemetry wiring (`Program.cs`, `telemetryMode` in `host.json`) intact.
- Package bumps: the Functions Worker, Worker.Sdk and extension versions must stay compatible with each other. Flag preview packages being added.

### Event generator (Python, `event-generator/`)

- Async correctness: no sync I/O in the async send path, and clients and credentials are closed in `__aexit__` / `stop()`.
- `DefaultAzureCredential` only; reject connection-string or key auth.
- Event batches respect `create_batch` size limits (the `ValueError` path).
- New CLI options are documented in `event-generator/README.md`, and new env vars in `.env.template`.
- Type hints on new functions (mypy is strict in the dev config). Black line length is 100.

### Infrastructure (`infra/`, `azure.yaml`)

- AVM modules are pinned to explicit versions. A version bump calls out any parameter or output changes.
- RBAC role assignments grant the narrowest role (e.g. Event Hubs Data Receiver vs. Owner). Broadening a role is **major**.
- App settings names (`EventHubConnection__*`, `AzureWebJobsStorage__*`) match the binding `Connection` names in code.
- Changes to Bicep outputs are reflected in **both** `infra/scripts/postprovision.sh` and `.ps1`.
- No public network exposure or shared-key access added without explicit justification.

### General

- No secrets, `.env`, `local.settings.json` or `.azure/` content committed.
- The validation gate passes: `dotnet build function-app/function-app.csproj -nologo` and `python3 -m compileall -q event-generator/vehicle_generator`.
- There's no test suite yet. Behavior changes to parsing or analytics should add tests (pytest for the generator, xUnit for the Function) or state why not.

## Severity guidance

| Severity | Examples | Effect |
|---|---|---|
| **Blocker** | Generator/Function wire-format mismatch, whole-batch failure on one bad event, secret committed, identity replaced by keys, broken build | Request changes |
| **Major** | Broadened RBAC, unpinned AVM module, postprovision scripts out of sync, blocking call in async path, contract change without the `BACKWARD_COMPATIBILITY.md` path | Request changes |
| **Minor** | Unstructured log template in new code, missing README/`.env.template` update, missing type hints | Comment; can be fixed in a follow-up |
| **Nit** | Naming, formatting | Optional |
