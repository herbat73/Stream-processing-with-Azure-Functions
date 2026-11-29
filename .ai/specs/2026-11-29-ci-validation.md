# CI workflow that runs the validation gate

Refs: #6

## 📝 TLDR
The repo has no CI: there's no `.github/workflows/` and no branch protection. The validation gate (build, compile, .NET tests, generator tests) only runs when a person or agent runs it locally. The proposal adds one GitHub Actions workflow that runs exactly the commands in `.ai/agentic.config.json`, plus a non-deploying Bicep compile, on every PR and every push to `main`. A broken build or failing test then shows as a red check on the PR before merge.

## 📝 Problem Statement
- `gh pr checks` reports "no checks" on every PR so far (#1, #4, #9). The agent pipeline's reviews fall back to local runs as their only evidence (see the review bodies on #4 and #9).
- `validation.commands` now has four entries, including `dotnet test function-app.Tests -nologo` and `sh .ai/scripts/test-generator.sh` (added by #9). Nothing enforces them on GitHub.
- `infra/main.bicep` is never compiled before `azd up`, so a Bicep syntax error only shows up at deploy time.

## 📝 Proposed Solution
Add `.github/workflows/validate.yml`:

- **Triggers:** `pull_request` and `push` to `main`. A `concurrency` group per ref cancels superseded runs **on PRs only** (`cancel-in-progress: ${{ github.event_name == 'pull_request' }}`). Every push to `main` keeps its own result, so a red `main` always points at the commit that broke it.
- **Permissions:** `contents: read` only.
- **Job `validate`** on `ubuntu-latest`:
  1. `actions/checkout@v7`. All three major tags were verified to exist (`v7`, `v6`, `v7`) on 2026-11-29.
  2. `actions/setup-dotnet@v6` with `dotnet-version: 10.0.x`.
  3. `actions/setup-python@v7` with `python-version: "3.10"`, the `requires-python` floor, so CI proves the minimum version. Developers may run newer versions locally.
  4. **Gate step:** read `validation.commands` from `.ai/agentic.config.json` and run each in order, each in a `::group::`, stopping at the first non-zero exit. The config stays the single source for the gate, so CI and the local gate can't drift. The Bicep compile below is a deliberate CI-only extra (A4). The loop must **fail closed**:
     - `jq -er` with an explicit check turns a missing, non-array or empty list into an error, so a broken config can never pass with zero commands.
     - The list is written to a temp file, and the loop reads it with `done < file` rather than through a pipe, so a failing command's exit code isn't lost in a pipeline subshell.
     - The step runs under `set -euo pipefail`, which stops at the first failing command.
     - Each command runs as `sh -c "$cmd" </dev/null`. Without the redirect it inherits the loop's stdin, which is the list file, so a command that reads stdin silently consumes the remaining commands. The prototype reproduced this: a `cat` command swallowed the next command, and the step still reported success.
     - The step counts the commands actually executed and fails unless that equals the number listed.

     Prototype results against six configs: all-pass → exit 0; a failing command → exit 1 with the next command not run; empty list, missing key and malformed JSON → exit 5; a stdin-reading command → every later command still runs.
  5. **Bicep compile:** `az bicep build --file infra/main.bicep --stdout > /dev/null`. The Azure CLI is preinstalled on `ubuntu-latest`, and it compiles and restores the public AVM modules without logging in to Azure or deploying anything.
- **Docs:** update the CI row in the `AGENTS.md` routing table (currently "TODO: no CI workflows exist"), and note in `SDLC.md`'s validation-gate section that CI runs the same list plus a CI-only Bicep compile.

**Alternatives considered**
- *Hard-code the four commands as separate workflow steps.* Rejected: the commands would then live in two places and drift, which #6 explicitly warns about ("Mirror `validation.commands` exactly").
- *Matrix over Python versions / OSes.* Deferred: one runner proves the gate, and a matrix multiplies minutes with no failing case to justify it yet.
- *Pin actions to commit SHAs.* Rejected for now. Major-version tags (`@v7`) follow GitHub's documented convention, get security patches automatically, and are what #6 asks for ("Pin action versions to a tag"). SHA pinning can come with Dependabot later (A3).

## 📝 Architecture
- New: `.github/workflows/validate.yml`.
- Changed: `AGENTS.md` (CI row), `SDLC.md` (one sentence in the Validation gate section).
- The workflow reads `.ai/agentic.config.json` but never writes it. Changing the gate is still one edit to the config, as `SDLC.md` already requires.
- The agent pipeline benefits directly: `om-auto-review-pr` and `om-merge-buddy` read **get-pr-checks**, and they will now see a real check instead of "no checks".

## 📝 Edge Cases & Failure Scenarios
- **A gate command fails:** the step fails, the run is red, and the group for the failing command is expanded in the log.
- **First run of `test-generator.sh` in CI:** it creates `event-generator/.venv` and needs network access for `pip install`, which GitHub runners have. There's no cache, so every run pays the install (about 30 s); caching is deferred (A2).
- **`jq` missing or the config broken:** `jq` is preinstalled on `ubuntu-latest`. A missing binary, malformed JSON, or a missing or empty `validation.commands` all exit non-zero (prototype-verified), never a green run with zero commands.
- **Commands with quotes or spaces:** each line runs through `sh -c`, the same way the local gate runs. The current commands have no quoting that would differ.
- **Fork PRs:** `pull_request` from forks runs with a read-only token and no secrets. The workflow needs neither.

## 📝 Risks & Impact Review
- No runtime code, contract or deployment changes. A bad workflow only produces a failing check; it doesn't block merges until a maintainer makes it required.
- CI minutes: one job of a few minutes per PR update and per push to `main`.
- Rollback: delete the workflow file.

## Resolved assumptions (autonomous defaults)

| # | Question | Default chosen | Rationale |
|---|---|---|---|
| A1 | Make the check required in branch protection on `main`? | No: leave it to the maintainer once the workflow is proven | Changing repository settings is outside a code PR, and #6 lists it as a maintainer decision |
| A2 | Cache NuGet / pip? | No | Smallest working workflow first; add caching when run time matters |
| A3 | Pin actions to SHAs or major tags? | Major tags (`@v7`, `@v6`, `@v7`) | GitHub's convention, auto-patched, and what #6 asks for |
| A4 | Run the Bicep compile as part of `validation.commands`? | No: CI-only step | It needs the Azure CLI, which local contributors and agent sandboxes may lack; adding it to the config would break their local gate |

## 📋 Phasing
- **Phase 1:** Add the workflow and update the docs.

## 📋 Implementation Plan

**Phase 1: CI workflow**

1. **Add `.github/workflows/validate.yml`** as described above. Check: the YAML parses, and the workflow's gate script, run locally against the real config, passes all four commands. Against a config with a failing command it exits non-zero.
2. **Update the docs** (the CI row names the Bicep step as CI-only): the `AGENTS.md` CI row and one sentence in `SDLC.md`. Check: `git grep -n "no CI workflows exist" AGENTS.md` returns nothing.
3. **Prove it on the PR itself:** the implementation PR's own `validate` run must finish green, and the PR body links the run. This is the only end-to-end check of a workflow, and the only check of the Bicep step: the Azure CLI isn't available locally. The PR body says the Bicep failure path (bad Bicep → red run) wasn't exercised; `az bicep build` exits non-zero on compile errors by design.
