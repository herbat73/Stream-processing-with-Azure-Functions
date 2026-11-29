# Backward compatibility

The surfaces below are contracts: something outside the changed file depends on them, such as a running generator, a deployed Function, an azd environment or a user's `.env`. A PR that breaks one must follow the required path. Review skills check changes against this file, and implementation skills warn when a change doesn't comply.

## 1. Vehicle event wire format (generator → Event Hub → Function)

**Surface:** the JSON body of each Event Hub message. The generator produces it in **two** places: `VehiclePosition.to_dict()` (`event-generator/vehicle_generator/models.py`) and the inline dict in `VehicleEventGenerator._create_event_data_optimized` (`generator.py`, the high-throughput path). It is parsed by `EventHubsTrigger.ParseVehicleEvent` (`function-app/EventHubsTrigger.cs`). Fields: `agency`, `routeTag`, `vehicleId`, `lat`, `lon`, `heading`, `speedKmHr`, `timestamp` (ISO 8601), `predictable` (optional, default `true`). The `ce-*` CloudEvent attributes the generator sets as Event Hub message properties are part of it too.

**Breaking:** renaming or removing a field, changing a type or unit (e.g. km/h → m/s), changing the timestamp format, or making an optional field required.

**Required path:** the consumer side goes first. Make the Function tolerant of both the old and new shape, deploy it, then change the generator. Old events may still be in the hub (retention). Additive optional fields are non-breaking. Update all three places in the same PR, together with `contracts/vehicle-event.sample.json`. That fixture is the contract's executable form: the Function's tests parse it, and the generator's tests require both producers to emit exactly its fields.

## 2. Event Hub and binding names

**Surface:** hub name `vehicle-events` (Bicep `eventHubName`, trigger attribute, `.env.template`), the connection prefix `EventHubConnection` and its app settings `EventHubConnection__fullyQualifiedNamespace`, `__clientId` and `__credential`, plus `EventHubName` and `AzureWebJobsStorage__accountName`.

**Breaking:** renaming any of them on one side only.

**Required path:** change the Bicep, the Function code and the docs/`.env.template` together in one PR, and note in the PR body that `azd provision` and `azd deploy` are both required.

## 3. Bicep parameters and outputs (`infra/main.bicep`)

**Surface:** parameters `environmentName`, `location` and `userPrincipalId` (fed by `main.parameters.json` from `AZURE_ENV_NAME`, `AZURE_LOCATION` and `AZURE_PRINCIPAL_ID`). Outputs: `resourceGroupResourceId`, `resourceGroupName`, `functionAppResourceId`, `functionAppName`, `eventHubNamespaceResourceId`, `eventHubName` and `eventHubNamespaceFqdn`, which azd stores in the environment and the postprovision scripts read.

**Breaking:** removing or renaming a parameter or output, adding a required parameter with no default or azd mapping, or changing the resource naming (`resourceToken` / abbreviations), which makes existing environments deploy duplicate resources.

**Required path:** keep the old output alongside the new one for at least one release, update both postprovision scripts, and document the migration (re-provision steps) in the PR body.

## 4. azd project definition (`azure.yaml`)

**Surface:** service name `function-app`, `project: ./function-app`, `host: function`, and the postprovision hooks.

**Breaking:** renaming the service (changes `azd deploy <service>` and tagging) or removing the hooks.

**Required path:** call it out in the PR body and README.

## 5. Generator CLI and configuration

**Surface:** `vehicle-generator` entry point, commands `feed`, `agencies` and `routes`, options `--agency`, `--route`, `--vehicles`, `--poll-interval`, `--event-hub-namespace`, `--event-hub-name`, `--high-performance`, `--verbose/-v`, and env vars `EVENT_HUB_NAMESPACE` and `EVENT_HUB_NAME` (read from the environment or `.env`). `POLL_INTERVAL` in `.env.template` is not read by the code and is not a contract; the poll interval comes from `--poll-interval`.

**Breaking:** removing or renaming a command, option or env var, or changing a default in a way that changes behavior a lot (e.g. vehicle count or poll interval affecting throughput and cost).

**Required path:** keep the old name as a deprecated alias for one release, and update `event-generator/README.md` and `.env.template`.

## 6. Authentication model

**Surface:** managed identity / `DefaultAzureCredential` everywhere, with RBAC roles granted in Bicep.

**Breaking:** introducing a key or connection-string requirement, or removing a role assignment a component relies on.

**Required path:** treat as `risk-high`. It needs a second reviewer and a note in the PR body on the identity and role changes.

## Not a contract

The internal analytics logic in `VehicleAnalyticsService` (thresholds, geofence zones, log wording) and simulation internals (routes and waypoints) may change freely. Describe behavior changes in the PR.
