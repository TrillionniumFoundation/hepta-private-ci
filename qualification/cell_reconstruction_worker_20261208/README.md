# Frozen reconstruction at the existing authorized microbatch boundary

This change supplies one concrete CPU reconstruction path to the existing
`NeuronMicrobatchWorkerV1`. The existing `CellReadoutModelPortV1` executes the
frozen artifact: `drive[i] = x[i]`, `prediction[i] = round(x[i] * w[i] / 2^24)`,
with ties away from zero. This is not a general forecast/control model, a new
seven-role scheduler or an installed daemon backend. Test weights are fixed
numerical fixtures, not a learning experiment or evidence of model improvement.

## Concrete assembly

`CellReconstructionWorkerV1::from_bytes` checks exact canonical artifact bytes
and the complete Cell definition through the original numerical port. Exactly
one compatible head is accepted per plan. Snapshot generation, encoder,
tokenizer, normalizer, feature width and head identity must agree with the
frozen runtime. The snapshot source digest is used as the complete feature
request input identity; the producer must supply that identity honestly.

`execute_authorized` is the only public execution method. Its actual
`NeuronMicrobatchBackendV1` implementation is private. It passes the original
plan and signed grant to the existing `run_authorized` owner, which verifies and
claims FinalUse, holds the original synchronous revocation fence, persists the
dispatch intent, runs the real numerical port and syncs the terminal metric.

The same actual runtime tuple, numerical-forward latency, drive/prediction and
host observation fields are projected into `NeuronFeatureReceiptV1`. The pair
is returned only after the original worker acknowledges terminal persistence.
The unchanged metrics format binds its original plan and numerical execution
digest; this change does not claim that the entire result object is persisted
or recoverable by redispatching.

All output authority remains `DENY_ALL`. On observer, kernel or terminal-fsync
failure, the numerical receipt stays private to the failed invocation. The
original worker's poison, unresolved intent and cold replay state remain
authoritative. No parallel ledger or raw checkpoint writer is introduced.

## Fixed source and validation boundary

Base: PR #8215 head `3f3c9fa1280d7b4f85617678f495a3241a0a3ee1`.
Complete `codex-rs` tree: `7aab15309ddf104761699cb55a4b9ffda6b285b8`.
The local reconstructed commit is not used as publication ancestry.

The actual real-crate gate passed **15/15** (6 new + 9 existing; 124 outside
the selection). The command was:

```text
just test -p codex-hepta-infer-worker-host --lib -E 'test(neuron_microbatch::)' --test-threads 2 --success-output immediate
```

Six new tests cover actual signed numerical execution and the exact typed
receipt, incompatible model/snapshot rejection before dispatch, changed input
or principal grant rejection, current grant withdrawal, observer failure with
original pending intent plus cold reopen, and mismatched observed runtime
identity. Nine existing microbatch tests cover the underlying owner. This is
one scoped set of 15, not 15 training experiments.

The numerical kernel, FinalUse verifier and claim journal, revocation fence and
metrics file fsync/reopen are real code. Issuer keys, runtime identity,
calibration and resource observations are controlled fixtures. Cold reopen is
a new file/worker/model instance in the same test process. It does not prove
external issuer deployment, independently authenticated physical model
registration, measured RSS, calibrated task accuracy or production adoption.

The actual repository `just fix -p codex-hepta-infer-worker-host` and `just fmt`
then exited 0. Clippy changed no source; rustfmt only changed line wrapping.
No behavior tests were rerun after tooling. Command wall times were 46.619 s,
18.745 s and 0.159 s respectively; they are shared-host observations, not a
benchmark. `VALIDATION.json` records the exact scope and environment incidents.
The original 600-second cache-copy timeout and an absent `launch_unknown` job
were reconciled before one unchanged recovery gate; neither ran Rust tests.

## Remaining assembly prerequisites

- Fresh Artifact CURRENT, independent selection, exact payload and dataset
  withdrawal checks remain with the original artifact owner. Hash-correct bytes
  do not substitute for those checks.
- An independent issuer must support `neuron.microbatch.worker.v1`; the existing
  Unix `runtime.codex.turn_start` endpoint cannot silently serve this operation.
- Ordinary inference-control registration and complete Agentd host composition
  are still required. This patch does not implement `NeuronInferenceControlPort`,
  install defaults, grant authority, write a Neuron checkpoint or adopt a model.
- The host observer is trusted instrumentation, not a malicious-host sandbox.

The accompanying 49-crate audit distinguishes the actual ordinary timer
scheduler, durable Circuit V2, shared Cell queues, numerical backends and
existing state/authority owners. It does not infer missing implementation from
registry flags.

## Numerical interpretation and evidence

The original artifact allows up to 64 dimensions and the current sparse Cell
definition requires at least five, so this adapter's compatible domain is
**5..64 dimensions**. It does not truncate a 1024-dimensional observation.
When all reconstruction weights equal one, drive and prediction coincide for
every valid input. That residual alone cannot establish accurate task forecasts,
in-distribution status or independent verification; empirical calibration and
the task objective remain separate requirements.

`SOURCE_MANIFEST.json` binds all four final source files and the exact pre-format
test payload. `ORIGINALS_MANIFEST.json` hashes every member of
`evidence/originals.tar.gz`: original command records, full stdout/stderr,
JUnit, runtime receipts, all actual orchestration scripts, frozen plans,
pre-format source, final source and format diffs. The archive contains only
relative regular files. Inspect and hash-check members before extracting into
an independent directory; do not execute remote orchestration scripts blindly.

The same archive's `assembly/` directory contains `CRATE_INVENTORY.json`,
`LIB_SURFACE_INVENTORY.json`, `ASSEMBLY_SOURCE_MANIFEST.json` and
`BASE_ASSEMBLY_CALLERS.txt`. All 97 selected source identities were checked
against the frozen base. See [the 49-crate audit](ASSEMBLY_AUDIT.zh-CN.md) for
the actual positive implementations and remaining ordinary-host seams.

The review stages separate production assembly, protocol fixtures, behavioral
regressions and qualification evidence. Intermediate commits are review units,
not separately validated builds. No dependencies, ordinary defaults or prior
owner journal formats are changed.
