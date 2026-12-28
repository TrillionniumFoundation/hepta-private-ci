# Typed Cell owner and Temporal trace implementation

Base: `TrillionniumFoundation/hepta-private-ci` at `f3f73e2a24371ddea2d72e50733649bb4c50d298`.

## Implemented boundary

The existing prepare, inference admission, model receipt verification, decision,
owner commit, source reset, and journal replay now accept a sealed kernel type.
`SparseConfig` remains every public type's default. `CellDefinitionV1<K>::native`
and `CellOwnerSnapshotV1<K>::checkpoint` preserve the relationship between a
configuration and its actual checkpoint layout; no runtime cast or padded Sparse
state is used. A journal remains homogeneous in `K` while retaining its existing
multiple independently scoped partitions.

`TemporalTraceConfigV1` is the second built-in kernel. Its checkpoint contains
one trace vector, configuration/scope/objective/body/input/predecessor digests,
sequence, last monotonic time, and its own digest. Sparse retains five mechanism
vectors and its original implementation. The Temporal transition is implicit
Euler: `next = (tau * prior + dt * drive) / (tau + dt)`, with signed division toward
zero. A new lineage starts at the first drive. This is a bounded, clock-aware
state transition, not an exact continuous-time solver or a claim of biological
fidelity or task-level superiority.

The finite integer invariants are direct: positive `tau` and `dt` make each result
a convex combination before rounding. Rounding toward zero preserves the closed
integer interval between the two endpoints. Q24 inputs and state are in [-8, 8].
Products fit in i128 even for the entire u64 clock interval; the result therefore
fits in i64. Average prediction error fits in i64 for all admitted widths up to
256. Checkpoint capacity includes seven 32-byte digests (including its own),
three u64 values (sequence, clock, vector length), and eight bytes per component:
`7 * 32 + 3 * 8 + 8 * width`.

## Actual consumer and recovery evidence

The new behavioral caller uses the existing public prepare → admitted inference
→ decide → `CellOwnerJournalV1` commit path. Its encoder reads the typed checkpoint
and places its first trace component into the next model feature vector. A real
file journal and independent `FileAnchorWitnessStore` are dropped and reopened.
The model is explicitly a test control-port fixture; these tests do not claim a
real HIA execution, calibrated model quality, or external effect authorization.

The first input produces `[4Q, 0]`. Cold reopen recovers exactly that checkpoint.
Retrying the committed operation returns the complete original receipt, with
model calls/readbacks/encodings still `(1, 0, 1)`. The next zero observation is
encoded as `[0, 4Q]`, so the recovered state changes an actual subsequent model
request. After dt = tau = 10 the committed trace is `[2Q, 2Q]`; total counts are
`(2, 0, 2)`. Another reopen preserves that state and clock.

A separate simulated crash after model completion leaves a durable pending
admission. Cold recovery reads the original receipt once, never dispatches it
again, and late completion commits abstention while preserving actual model
latency. Counts are one model call and one readback. All receipts retain
`AuthorityPosture::DENY_ALL`.

Negative tests reject reopening a Temporal journal with Sparse configuration,
changed tau, changed width, or changed head binding. Journal and independent
witness bytes remain equal to their pre-attempt bytes. Backward clock and an
unbound model head fail before encoding or dispatch and preserve the snapshot.
Pure-kernel tests cover interval-dependent retention, extreme u64 times, signed
bounds, lineage/config changes, sequence errors, and corrupted checkpoint state.

## Sparse compatibility

A temporary probe executed the original f3f implementation before applying this
change. It captured all 1,329 bytes of a journal containing its admission header,
inference admission, and commit. The final tests compare newly encoded bytes
directly with those original bytes, then reopen the captured original bytes with
the fixture's frozen expected witness anchors. Those constants were extracted
from the original captured frames for this compatibility fixture; they are not
a production recovery trust source or a separately exported witness artifact.
The Temporal cold-recovery tests retain the actual separately persisted witness
file. Original Sparse definition and checkpoint
digests match exactly. The temporary probe is not part of the patch.

The first test run exposed a mistake in the recovery fixture: it supplied no
witness for an already committed sequence-2 journal. The owner correctly refused
that jump with `CommitUncertain`. The fixture was repaired by restoring its
frozen sequence-1 and sequence-2 anchors; no production witness rule was relaxed.
This failed run is retained in the evidence ledger.

## Verification ledger

All remote work used the exclusive Pocket4 checkout:
`/home/alex/hepta-cell-aaa23-20261222-owner-v1/source`, with Rust 1.96.0, just 1.58,
and nextest 0.9.103. No old checkout or unrelated process was modified.

| Job | Work | Observed result |
| --- | --- | --- |
| `1a2a05e5dbd-d253-ddd4` | Original f3f wire capture through `just test` | 1 passed; 303 intentionally filtered |
| `1a2a060a77e-d253-de22` | Initial typed-kernel library suite | 308 passed, 1 failed: incomplete witness fixture |
| `1a2a0638df8-d253-de91` | Full neuron crate after restoring fixture anchors | 328 passed, 0 skipped |
| `1a2a06634ff-d253-defc` | Full neuron crate including requested rejection tests | **330 passed, 0 skipped**, exit 0 |
| `1a2a06ac600-d253-df65` | `just fix -p codex-hepta-neuron` and `just fmt` | completed, exit 0; Clippy completed without new diagnostics |
| `1a2a06d4b6f-d253-df91` | Read-only export of the formatted files | 15 files read back and verified by SHA-256 |
| `1a2a070a8fa-d253-dff3` | Clarify fixture witness provenance, then `just fmt` | completed, exit 0; final file hash matched locally |

Tests were not rerun after fix/format, as required by this repository's AGENTS.md.
No dependencies, Cargo lockfiles, Bazel data, production startup wiring, or dynamic
library loader were added. `git diff --check` and sequential application of the
three patches to the fixed base were verified locally. The resulting files match
the formatted export byte for byte.

## Reviewable stages

Apply these patches in order. The complete combined implementation is what the
330-test suite covered; separate stage-specific test runs are not claimed.

1. `01_default_sparse_kernel_contract.patch`: 481 added / 162 deleted lines.
   Mostly typed generalization, sealed Sparse adapter, shared calibration fields,
   plus original-wire compatibility tests. Sparse is still the only admitted
   built-in type at this intermediate stage.
2. `02_temporal_trace_kernel.patch`: 355 added lines. The genuinely different
   checkpoint and bounded temporal mechanism, with numerical/lineage tests.
3. `03_temporal_owner_recovery_tests.patch`: 437 added lines. Actual encoded-state
   consumer, witnessed cold recovery, readback, and rejection preservation tests.

`stage_manifest.json` records patch hashes and affected paths;
`formatted_manifest.json` records all final file hashes;
`sparse_baseline_f3f73e2.json` retains the original complete wire capture.

## HIA integration seam and remaining work

Two different interfaces must remain distinct. A model implemented by HIA can
enter through the existing `NeuronInferenceControlPort` in
`codex-rs/hepta-neuron/src/inference_control.rs`. The existing
`InferenceControlModelPort` verifies the full `NeuronFeatureReceiptV1` against the
admitted request and maps its observed runtime tuple, drive/prediction, latency,
queue age, and memory into the Cell step. The typed kernel does not bypass this
path. The model control owner's read-only recovery must resolve the original
request identity; a HIA build or verification digest cannot replace that receipt.

For native state-kernel acceleration, `CellKernelV1::step` is the arithmetic seam.
Journal replay calls that same deterministic transition on the persisted tick.
It must remain local, pure, pinned, and reproducible: replay must not compile a
new program, launch a remote job, acquire a fresh model lease, or contact a new
backend. A verified HIA implementation needs a reviewed built-in adapter and
byte-exact parity with the Rust state/checkpoint calculation. No generic dynamic
loading should be placed in `hepta-neuron`, which forbids unsafe code.

There is a concrete numeric blocker to a naive signed-i64 HIA port: this temporal
profile deliberately uses i128 intermediates for `tau * state + dt * drive` and
allows a full u64 interval. Signed-i64 primitives alone cannot cover those
products. A HIA port must either provide verified wide arithmetic or introduce
an explicitly narrower, versioned configuration with independently checked time
bounds. Silently clipping dt or changing rounding would change state semantics
and journal reconstruction and cannot be called compatible.

The existing production-side sequence-reader consumer is visible in
`codex-rs/hepta-infer-worker-host/src/cell_sequence_reader_v1.rs`,
`sequence_reader_host_v2.rs`, and `cell_sequence_bridge_v1.rs`. It binds frozen
model/material/source identity, carries `CellPreparedDispatchV1`, and enters the
existing population dispatch path. These types and `CellPopulationRunV1` still
use the default Sparse specialization. This change does not install a Temporal
provider at Agentd startup or generalize heterogeneous population microbatches.
That next slice needs explicit per-kernel encoder/material binding and typed
admission through deferred dispatch, cost recording, and original-request
readback. The new trace-consuming encoder tests define the required state flow;
merely making an encoder generic while ignoring its state would not establish it.

The traits are deliberately sealed. Adding another kernel still requires a
built-in admitted implementation, state schema/lineage validation, actual state
consumer, and replay qualification. Neither this generic interface nor this
second kernel closes dynamic differentiation, mixed seven-role runtime routing,
split/migration, task-level calibration, RSI gains, or HIA execution qualification.
Existing Sparse-only historical export, population and split paths remain
separate follow-up integration boundaries.
