# Durable signed feature execution: V2 source integration

This document records the adaptation of the retired Shared Stem prototype
`0b68c8f71bd2a3112f682ed61141673cdf3f1cc5` onto the current feature owner.
The source's merge base is
`f4cedf984a3e117982a072a1fd9f0d399a071498`.
The executable entry points are
`NeuronMicrobatchWorkerV1::run_authorized_feature_v2` and
`recover_neuron_feature_v2`.

## Historical source resolution

The source added `stem_durable_owner.rs`, exported it from `lib.rs`,
restricted the old signed Stem receipt method to crate visibility, and added
four tests using the old model-worker fixtures. Those production symbols are
absent from the current worker. They are not reintroduced by this integration.

Commit `941272a6f3a438cc1016a4acf3cbf28b74b1e9a0` explicitly retained
ordinary source histories without activating retired paths. Its
`model_worker.rs` is identical to its first parent's file and does not
contain the old signed Stem method or `BoundStemFeatureExecutionV1`;
its sixth parent retains both historical symbols. Commit
`f807738ac1e0bce60b63ec75e80629d27c676c9c` likewise preserves the current
default execution path while retaining standalone Stem contracts.

The current model-worker lifecycle, unknown-outcome fences, poisoned
generations, and resident-memory accounting remain in force. The source's
durability and replay properties are exercised through the existing V2 owner
and its test fixtures.

## Contracts that intentionally differ

| Boundary | Retired prototype | Current V2 contract retained here |
| --- | --- | --- |
| Ordinary owner admission | Requires `Reserved` and an exact revision; the bridge writes `Assigned`. | Requires an already assigned request whose owner, reservation, worker, generation, and full feature plan agree. |
| Persistent replay boundary | Every pre-existing `Assigned` record is reconciliation-only, including assignment before effect entry. | A first execution from `Assigned` is valid until durable dispatch intent. A retained worker intent or control feature intent prevents re-execution after reopen. |
| Semantic identity | Ordinary request digest hashes a serialized old `FinalUseBinding`. | Ordinary request digest is the complete V2 plan digest; payload and selected-runtime identities are independently checked. |
| Accounting and completion | Calls ordinary `settle` with zero token and usage counters, including an indeterminate ordinary outcome on worker errors. | Neither feature success nor failure settles the ordinary token reservation. Numerical facts and matching terminal worker metrics form a separate durable result. |

These are explicit source adaptations. An old ordinary WAL cannot be migrated
by relabelling its digest, treating assignment as a V2 feature intent, or
inventing a zero-cost settlement.

## Current execution and recovery order

1. `validate_owner_binding` checks the original durable request, reservation,
   assignment, and full `NeuronFeaturePlanV2`. An existing control feature
   record causes reconciliation-only admission.
2. The worker checks its current identity, deadline, capacity, and persistent
   replay state. Its construction-pinned authority claims the exact V2 grant
   and enters the existing synchronous revocation effect fence.
3. Inside that fence, the worker persists its dispatch intent and the control
   owner persists the feature intent. Expiry and deadline are checked again
   after intent durability, before the backend call.
4. The backend must report the exact selected runtime and a successful,
   validated numerical observation. The control owner persists that observation
   before the worker records its terminal execution metric.
5. Publication requires both durable records. A pending intent, a failed or
   uncertain append, or a mismatched runtime or numerical result does not become
   a successful receipt or a retry licence.
6. `recover_neuron_feature_v2` reads the existing control receipt and verifies
   the matching worker execution digest and dispatch-intent provenance. It
   does not claim a grant, call the backend, append a replacement result, or
   release the ordinary reservation.

The existing FinalUse owner rechecks live authority at effect entry and
orders revocation updates against active effects. This does not recreate the
prototype's separate ordinary `Indeterminate` transition after assignment.

## Replay regression coverage

This adaptation adds two regressions to
`neuron_feature_control_v2_tests.rs`:

- `fresh_valid_grant_cannot_replay_a_completed_feature_after_reopen`
  executes a numerical result once, reopens both owners, and rejects a newly
  signed grant for the same plan without another backend call.
- `persisted_feature_intent_rejects_a_fresh_valid_grant_after_reopen`
  reopens the original worker and control intents without a result, then
  rejects a newly signed grant without executing or manufacturing a receipt.

Both tests retain the original ordinary owner, compare both WAL files after
closing their owners, and successfully claim the fresh grant after the replay
refusal. This demonstrates that replay was stopped by the persistent owner
state rather than by an already-consumed nonce or an invalid grant.

Existing V2 tests retain coverage for source/owner mismatch, legacy grants and
current revocation, mismatched runtime or numerical results, missing terminal
worker metrics, and late result-journal failure. The existing microbatch
worker also retains its own durable-intent replay checks.

## Qualification scope

On 2026-12-28, the integrated Linux x86_64 owner suite passed all 196 tests,
including both fresh-grant regressions and four additional V2 boundary
regressions adapted from source `3fd3ed5c078d06d86b1e0317d0681c0d403c193b`.
The `codex` helper was built from the same checkout before the complete owner
suite; its executable identity remained unchanged during the tests. The owner
command was:

```sh
just test --locked -p codex-hepta-infer-worker-host --lib
```

Scoped `just fix --locked -p codex-hepta-infer-worker-host` and `just fmt`
both completed successfully. The resulting change was confined to whitespace
and one call layout in a test. Required hosted platform checks remain separate
observations.

The additional V2 regressions cover invalid and changed grants without burning
the valid claim, oversized numerical observations, failed or unknown backend
outcomes, and absent authority or an expired plan. They use the current
dual-journal owner and preserve its non-settlement contract. The historical
source workflow bound to one experimental branch and a fixed parent/tree is
replaced by the current owner qualification above and the required repository
CI; its worker-only execution entry point is represented by the current
`run_authorized_feature_v2` owner.

These fixtures use actual temporary files, writer locks, durability calls,
close/reopen recovery, and test-only issuer keys. They do not simulate abrupt
process death or power loss. They do not establish a pretrained Jina forward,
a Cell checkpoint CAS, physical resource billing, independently provisioned
artifact authority, or a 4096-cell deployment. Every returned feature receipt
retains its non-authorizing posture.
