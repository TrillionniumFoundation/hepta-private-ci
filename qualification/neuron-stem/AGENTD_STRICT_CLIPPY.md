# Agentd strict Clippy migration

This focused source gate carries the intent of
`experiment/neuron-stem-agentd-strict-clippy-v1` onto the current Rust 1.96.0
workspace. Its historical tip is
`1c519f399a6a52bfe8f1a15570dc0a19a1d497c5`. The source review used C45,
`e2ce3229fb7a5a9056b654368ed8f0c56399882a`, as the fixed current basis.

The workflow and this migration note are new source. Their presence does not
mean that CI, strict Clippy, native tests or product qualification have passed.
The existing general Rust lanes deny three specific Clippy categories; they
do not substitute for this workflow's two explicit `-D warnings` commands.

## Source migration

The historical branch has 17 commits and eleven Rust paths in its net delta.
All seventeen historical cases and forty-four assertion sites have explicit
current counterparts. Fifteen test bodies retain their literal-sensitive
tokens apart from comments, whitespace and individually identified optional
call trailing commas. Two adaptations are explicit:

- The two HNMF final-use calls use the current context-plan owner and flatten
  the historical argument structs. Every original value and both assertions
  remain. The current owner lease is checked before and after awaited work.
- The queue-bound case moves to the current runtime-limits validator. It still
  accepts capacities 1 and 64 and rejects 0 and 65. It also rejects an excessive
  in-flight byte budget.

The corresponding eleven current files contain twenty-three cases and
fifty-five assertion sites. These are static source counts, not execution
results.

### Public Plasticity name

The old public `AgentdPlasticityAdmissionStores` type grouped four borrowed
owners: the artifact registry, durable ledger, owner-evidence resolver and
owner-evidence policy. The current `AgentdPlasticityOwnersV1` has exactly those
four public fields. A public `use` alias restores the old exported name while
retaining both current names and the current ownership implementation:

```rust
pub use plasticity_host::AgentdPlasticityOwnersV1 as AgentdPlasticityAdmissionStores;
```

No function body, admission policy, writer, permission, receipt or assertion
changes through this alias. The current proposal still resolves the actual
owner frontier, verifies generator coverage, rejects admission drift and uses
the authenticated owner writer. This limited alias does not claim that every
historical downstream interface is unchanged.

### Current cognitive and learning owners

The cognitive core contains typed `RetrievalContextInputs` and
`RevalidationInput`. The outer wrapper retains explicit long argument lists
and its existing, scoped `allow`/`expect` attributes. The historical outer
structural rewrite is therefore only partially retained; this migration does
not describe the wrapper as suppression-free or copy the old implementation
over current owner checks.

Current dispatch passes the actual context-plan owner, generation, retrieval
context, ranker, learning sink, request ID, optional persistence owner and
caller-owned execution. Readiness and source checks bracket awaited work.
The current final-use lease, persistence and execution contracts remain.

Production retrieval learning still uses explicit
`append_with_delivery_policy`. The old partial-delivery convenience entry is
absent. The small historical append helper survives only under `cfg(test)`;
the five durable replay/identity tests retain their sixteen assertions and
use the real journal writer.

The changed historical intelligence-error arm was already boxed at the branch
base. Its branch delta was formatting around the same expression. Current
`AgentdIntelligenceLedgerError::Indeterminate` still boxes predecessor,
snapshot and event, with the snapshot field private. The newer
`intelligence_learning_io` type observes the original owner's eventual result;
it is not the old append implementation and does not authorize a second write.
No removed legacy learning-write API is restored here.

The final historical producer commit removed its intermediate `dead_code`
expectations. Current state ingress function bodies remain identical, while
their historical state-level expectations are absent. This migration does not
invent a current dead-code diagnosis or add a wider lint suppression. Current
compiler results determine whether further source work is needed.

The old note also described shorthand fields, Servo sequence storage and
other boxed variants from work preceding this branch's base. This migration
does not claim to have newly applied or independently qualified those earlier
changes. Current replay, signature, owner and generation checks are preserved.

## Exact source and current build inputs

All three jobs check out the pull request's exact head SHA, or the selected
dispatch SHA. Credentials are not persisted and workflow permissions are
`contents: read`. Before and after each gate, HEAD and the clean worktree must
still match that source. The existing execution-record API additionally checks
tracked bytes and Git identity for the recorded lint and test processes.

The jobs use the current pinned checkout, Rust toolchain, setup and upload
actions. The Rust version is 1.96.0. Compiling jobs use the current Linux build
dependencies and `setup-rusty-v8`, which resolves the checked-in V8 version and
verifies both the actual archive and generated binding against the release's
two-file checksum manifest. The test job uses the current pinned
nextest 0.9.111 installer. The repository's `just` recipe supplies its original
nextest profile and no-fail-fast behavior.

Pull-request paths cover the whole Rust workspace, the external UI Rust path,
third-party inputs, scripts, Cargo configuration and the local actions/scripts
used by setup. No dependency or helper change is hidden behind an
Agentd-only path filter.

## Focused commands and finite budgets

| Job | Required command scope | Historical job ceiling | Current job ceiling |
|---|---|---:|---:|
| Format | Whole workspace, current import grouping | 12 minutes | 12 minutes |
| Strict Clippy | Agentd library and InferCore/Worker all targets | 55 minutes | 120 minutes |
| Owner tests | Complete Agentd package, including its old library cases | 45 minutes | 150 minutes |

The format command retains `--all` and adds the current repository formatter
configuration:

```sh
cd codex-rs
cargo +1.96.0 fmt --all -- --config imports_granularity=Item --check
cargo +1.96.0 clippy --locked -p codex-hepta-agentd --lib -- -D warnings
cargo +1.96.0 clippy --locked -p codex-hepta-infer-core -p codex-hepta-infer-worker-host --all-targets -- -D warnings
```

Each strict command is independently bounded at 3,000 seconds through the
existing execution-record API. The larger job ceiling provides finite room
for the current native/V8 setup and both cold builds. The deny option and
target scopes remain unchanged.

For owner tests, the original runtime-helper API builds three normal-main
executables from the same checkout: `codex`, `hepta-joint-propose` and
`codex-hepta-agentd`. Cargo metadata, package/target identity, source path,
normal executable profile and full binary hashes are bound by that API.
Independent byte copies inside the actual Cargo target directory preserve the
compiled helpers while nextest builds its own test targets. The original
`test_environment` API validates and binds these copies, and their bytes are
checked again after the command.

The executed test command is unfiltered:

```sh
just test --locked -p codex-hepta-agentd --retries 0
```

It includes the historical library tests and current integration targets. It
does not select only the seventeen historical cases. The helper builds and
test command share a single 7,800-second recorded process bound, leaving
finite setup and evidence-upload time within the 150-minute job. This larger
ceiling accounts for three real helpers and whole-package compilation; it does
not alter individual test deadlines, assertions, features, filters or retries.

The existing `hepta_ci_exec.run` API requires at least one observed passing
test and rejects command failure, timeout, output overflow, an observed failed
test or source drift. A missing, running, rejected or failed record never
counts as PASS. Full logs, the generated driver and helper bindings/postflight
are retained in the runner's temporary records directory outside the checkout.
The original local nextest profile writes JUnit inside the workspace at
`codex-rs/target/nextest/local/junit.xml`, independently of `CARGO_TARGET_DIR`.
The workflow preserves any prior report, then archives the actual report bytes
into the records directory after the recorded child finishes. It checks the
fresh run UUID against the complete execution log's UUID, the log's recorded
hash and size, and a nonzero count of executed cases. It retains failure, error
and skipped counts without turning ignored cases into executions. Both the
execution record and the JUnit postflight must succeed; an absent, stale,
malformed or mismatched report cannot qualify an otherwise successful command.
An original command failure remains a failure regardless of report availability.
Artifact upload includes the workspace report path, the exact records archive
and the Cargo-target report path as a compatibility fallback.

## Qualification remains separate

Until these commands execute successfully on the exact candidate, their CI and
native status is OPEN. Local `just fmt` of the changed files establishes only
that local format invocation's result; it does not execute this workflow's
whole-workspace format, strict Clippy or test jobs.

Even a successful focused workflow does not establish complete Cargo-deny or
global CI, actual model-weight quality, 4096-cell target resources, hardware
crash/ACK-loss recovery, independent NDU qualification or product authority.
Historical job results are not relabeled as current runs, and no final-use
grant or production promotion follows from source formatting or lint success.
