# Execution plan: move the Functions Worker OpenTelemetry package to stable

Source doc: .ai/specs/2026-11-29-otel-stable.md (spec PR #12)
Issue: #7

## Goal
Replace `Microsoft.Azure.Functions.Worker.OpenTelemetry` `1.1.0-preview6` with stable `1.2.0`, keeping the build warning-free and the telemetry wiring unchanged.

## Scope
- `function-app/function-app.csproj`, one version

## Non-goals
- Other package upgrades
- Telemetry tests (A3)
- Proactive README query edits (A2)

## Risks
- Telemetry attribute names may change under semconv v1.37. A human runs a pre-merge deploy check, and the PR carries `needs-qa`.

## Implementation Plan

### Phase 1: Stable OpenTelemetry worker package
1. Bump to 1.2.0 and verify the build.
2. Run the full gate and CI.
3. Set up the pre-merge deploy check (`needs-qa`, steps in the PR body).

## Progress

PR: #13

> Convention: `- [ ]` pending, `- [x]` done. Append ` — <commit sha>` when a step lands. Do not rename step titles.

### Phase 1: Stable OpenTelemetry worker package

- [x] 1.1 Bump and verify the build — 3b140fe
- [x] 1.2 Full gate and CI — 3b140fe (CI run 46277835623: success)
- [x] 1.3 Pre-merge deploy check set up — needs-qa + PR body checklist (check itself pending, human)
