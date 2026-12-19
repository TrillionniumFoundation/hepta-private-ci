# Research-relevant main delta

## Fixed cut and verification scope

Read-only GitHub API comparison: `7c2c37af4de526e2e8372eb06b54ccb6bb0fafb6` to
`03ee8cbce7ad673a81c8c8cb616d5b96b19f75fa`, 75 commits ahead, zero behind,
**42 changed files** and 6025 added/deleted line changes. The earlier progress
estimate of 41 files was off by one; this count comes from the returned array.
The research branch was not moved or merged. Source object identities and the
complete changed-file list are in `main_delta_inventory.json`. No Rust tests
were run for this incremental review. Test source inspection is not a test pass.

## Concrete additions

### Completed generation evidence

[`hepta-ndu/src/generation_rollout.rs`](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/03ee8cbce7ad673a81c8c8cb616d5b96b19f75fa/codex-rs/hepta-ndu/src/generation_rollout.rs)
adds a bounded ASCII TSV adapter for already-completed multimodal rollouts:
at most 1 MiB and 128 candidates, with objective/source-bundle/model-snapshot,
scope and metric-normalization pins. It requires at least two requested output
modalities, signed Q32 utility in [-1,1], risk in [0,1], modeled resource and
measured wall-time caps. Non-abstaining candidates require nonzero measured time
and distinct support digests; missing requested outputs are hard violations.
The required abstain row has zero costs, utility, risk and output mask.

This is a useful target for a later experimental-trace bridge. Each candidate
needs its own support hash, declared utility/risk meaning, and separated modeled
resource versus measured wall-time accounting. The adapter neither executes a
generator nor authenticates caller measurements nor solves recursive NDU. It
calls the existing candidate evaluator without execution authority.

### Full pinned encoder projection

[`hepta-infer-core/src/pinned_projection_v1.rs`](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/03ee8cbce7ad673a81c8c8cb616d5b96b19f75fa/codex-rs/hepta-infer-core/src/pinned_projection_v1.rs)
implements an immutable full dense Q24 projection from source widths 1..1024 to
cell widths 1..512. This covers the documented 768-dimensional encoder versus
512-dimensional CPU Cell Head limit. The complete weight and bias tensors enter
the projection digest; source encoder/tokenizer/preprocessor/normalizer/
quantization pins must match. The derived normalizer identity also binds the
projection.

Every source coordinate is consumed. Accumulation uses i128, rounding uses
ties-to-even for both signs, and invalid outputs are rejected before cache
publication. Admitted input and authority identity are retained. Test source
covers last-coordinate use, reuse, wrong pins, rounding and output rejection.
This does not load pretrained weights, train a projection, check a source grant
or authorize inference. Projection quality and multimodal alignment remain
empirical work.

### Learning lifecycle and update boundary

[`hepta-learning-artifacts/src/learning_iteration.rs`](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/03ee8cbce7ad673a81c8c8cb616d5b96b19f75fa/codex-rs/hepta-learning-artifacts/src/learning_iteration.rs)
and its types/digest modules coordinate experience, dataset, training,
evaluation, optional proposal, independent selection and actual next use from
authenticated owner receipts. Budgets and the evaluation profile are frozen.
Replay is idempotent; the coordinator does not deploy a bundle.

A NoUpdate result still needs selection and next-task retained-model evidence.
A valid historical prefix alone cannot prove it is the newest durable head;
the external owner must authenticate the current head and rollback boundary.

[`learning_iteration_scope.rs`](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/03ee8cbce7ad673a81c8c8cb616d5b96b19f75fa/codex-rs/hepta-learning-artifacts/src/learning_iteration_scope.rs)
freezes the original request, owners, update rule and component scope. Cell and
Organ scopes permit their respective adapter plus heads/calibration/composition;
BaseRelease is rejected from this medium-cadence interface. Scope digests do
not establish actual tensor or migration compatibility. The bundle owner still
checks those facts. These are lifecycle interfaces, not a new optimizer or
evidence of utility improvement.

### Bounded memory values and readback

The new `hepta-cognitive-types/src/memory_cell_values.rs` validates event,
semantic and procedure values and defines five fixed arithmetic opcode
semantics. The inventory modules add a bounded four-step interpreter with
explicit Stop, BudgetStop, MissingStop and overflow outcomes. Failed execution
does not expose a partial successful value. Host resolution of request text
does not accept a caller-provided gold operation; source-evidence and model
prediction labels remain distinct. These are typed interfaces, not new learned
multimodal representations.

[`hepta-neuron/src/cell_journal_readback.rs`](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/03ee8cbce7ad673a81c8c8cb616d5b96b19f75fa/codex-rs/hepta-neuron/src/cell_journal_readback.rs)
reads only a completely acknowledged journal under a shared lock, checking the
independent witness head on every read. It does not create, repair or advance
the journal. `hepta-automation/src/taskflow_history.rs` similarly adds bounded
read-only event pages with snapshot/tail continuity checks.

[`hepta-evidence/src/frontier_v2.rs`](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/03ee8cbce7ad673a81c8c8cb616d5b96b19f75fa/codex-rs/hepta-evidence/src/frontier_v2.rs)
binds recovery snapshot/ledger root, trust and signer registries, backend/build,
qualification/backup, source commit/tree and canonical signer records.
Structure/signing-byte helpers do not replace production signature checks.

## Interpretation for the portfolio research

The directly inspected small worker-host deltas in `model_worker_gated.rs`
and `model_worker_shared_v2.rs` add regression coverage for generation/authority
mismatches and physical sharing versus equal-valued duplicate allocations.
Those test additions should not be described as new encoder execution or new
training results. No HIA compiler path appears in this 42-file delta.

The useful integration steps are concrete: admit and pin a complete real-encoder
projection; export candidate-specific generation evidence into the typed NDU
boundary; bind training/gate outcomes into the owner-controlled iteration
lifecycle; and retain witness-checked readback. None of these main changes closes
the empirical scaling, recursive preference learning, budget-feasible deployed
planning or human utility calibration questions by itself.
