# DecisionCell target-host and future-window evidence runbook

This runbook is the execution boundary for the final DecisionCell split gate.
It describes the evidence packet that a deployment owner must produce on a
real target host. It does not manufacture a production receipt from a local
test, a virtual clock, a source-simulation report, or a digest-only manifest.

The repository currently supplies the typed ingestion and replay APIs. It does
not supply a generic command that can discover a target host, perform a CNS
route cutover, inject a power loss, obtain hardware attestation, or collect
future-calendar outcomes. Those operations remain the responsibility of the
deployment owner and an independently controlled observer.

## Explicit evaluator and persistence profiles

The standalone-resource producer sequence below uses
`evaluate_cell_split_long_horizon_with_standalone_resource_v1`. The original
`evaluate_cell_split_long_horizon_v1` remains the joint observed-bundle entry.
It requires a separate observer attestation after the exact product bundle is
available; it does not accept the standalone signature as that attestation.

The resource observer signs the exact bytes from
`cell_split_resource_observation_signing_payload_v2`. That V2 domain binds the
resource receipt, sealed temporal execution, complete evaluation metrics and
roles, and observed timing. `observed_window_digest` must equal the digest of
`future_window_signing_payload_v1` for that exact evaluation and duration.
The older standalone resource signature does not satisfy this joint binding;
metric support digests retain their estimator-specific domains.

TaskFlow reads remain bounded by the registered workflow and owner. Full role
replay bytes belong to the witnessed CellSplit learning-ledger owner, while
TaskFlow carries a bounded reference. The stores do not form one atomic
transaction. Recovery reconciles their retained evidence; missing, pending or
indeterminate completion is not success. A confirmed retirement after
`Retained` requires its own completion evidence. Replay does not dispatch or
prove an external effect.

`CellSplitTaskFlowJournalOwnerV1` names that original witnessed-reference
profile. `CellSplitTaskFlowEvidenceJournalOwnerV1` separately names the existing
WaitWithEvidence carrier. Hosts must retain the chosen storage profile and its
actual owner; these APIs do not silently convert one history into the other.
`run_cell_split_automation_v1` consumes retained completions only.
`run_cell_split_dispatch_automation_v1` preserves the explicit execution path
and its unknown-ACK/no-repeat reconciliation.

## Fail-closed preflight

Stop before running the lifecycle when any of the following is unavailable:

- a named deployment host and its attestation evidence;
- the parent artifact, committed registry generation, CAS namespace and
  predecessor rollback reference;
- a host signing key and at least one independently controlled observer key;
- a live CNS/router owner that can return dispatch and old-route-rejection
  receipts;
- a fault-injection mechanism that produces a power-loss witness;
- real CPU/GPU/NPU counters for the selected host class;
- an immutable no-change baseline and a frozen evaluation plan;
- an independent observer that can collect at least two future windows after
  the plan is frozen; or
- a durable learning-ledger namespace and independently retained witness.

If any item is missing, the run may produce a diagnostic report with
`productionEvidence=false`, but it must not call the production evidence gate
or write a `CellSplitTargetHostProductionReceiptV1`.

The current source-simulation harness intentionally remains in that state. For
the ledger-only host measurement fixture:

```sh
HEPTA_TARGET_HOST_ID=<actual-host-id> \
  cargo run --locked --manifest-path codex-rs/Cargo.toml \
  -p codex-hepta-learning-ledger \
  --example target_host_qualification > ledger-measurement.json
```

This command records source/tree/binary identity, append and reopen costs, and
RSS on the machine where it runs. Its output keeps power-loss,
longitudinal-efficacy and production activation false. A supplied host ID does
not turn the fixture into target-host evidence.

## Immutable inputs

The deployment owner freezes and retains the following before the first child
is activated:

| Input                       | Owner/API                                                          | Required binding                                                                                                             |
| --------------------------- | ------------------------------------------------------------------ | ---------------------------------------------------------------------------------------------------------------------------- |
| Parent and child split plan | `CellSplitV1`, `CellSplitGovernedPlannerV1`                        | Parent identity, generation, scope, lineage, route ABI, child bundle and rollback predecessor                                |
| Proposal source             | `CellSplitProposalSignalV1`                                        | Telemetry observation, policy digest, parent generation and observation sequence                                             |
| Artifact/CAS manifest       | learning.artifacts / artifact owner                                | Parent predecessor, child bundle, CAS receipts, writer lease and registry commit                                             |
| TaskFlow run                | `CellSplitTaskFlowJournalOwnerV1`                                  | Run ID, owner generation, lifecycle definition and verified event-chain head                                                 |
| Baseline/evaluation plan    | `ProductFrozenEvaluationPlanV1`                                    | No-change baseline, objective, dataset, metric roles, temporal plans and final holdout digest                                |
| Trust distribution          | learning-ledger trust owner                                        | Host, generator, evaluator, timing observer, resource observer and selector roles; key lifetime, scope, epoch and revocation |
| Ledger namespace            | `CellSplitLearningLedgerV1` plus the regular causal `LedgerWriter` | Nonzero binding, authorized files, directory handles, independent witness and retained anchor                                |

`CellSplitLearningLedgerV1` is the durable owner for lifecycle facts. It is
not a substitute for the regular causal learning ledger: decisions, outcomes,
baseline rows, retention, negative transfer and unlearning facts still belong
to the authenticated `LedgerWriter` path. The final packet must bind both
owners to the same split/evaluation identity.

## Target-host lifecycle

The host records an append-only
`CellSplitTargetHostEvidenceV1` payload using
`CellSplitTargetHostEvidenceRecorderV1`. The payload is signed only after the
host has completed the operations below:

1. **Artifact load.** Load the committed child artifact and verify the parent
   predecessor, child generation and target-host attestation.
2. **Route cutover.** Activate the child input/output/termination ports through
   the live CNS/router. Retain a dispatch receipt, route ABI and old-route
   rejection receipt.
3. **Restart recovery.** Restart the serving process and reconstruct registry,
   CAS, TaskFlow, route and cell state from durable storage. Retain the exact
   recovered generation and state digest.
4. **Power-loss recovery.** Use the approved fault-injection mechanism. A
   process exit, `SIGKILL`, VM pause or test panic is not a power-loss witness.
   Retain the fault-injection receipt and post-recovery replay receipt.
5. **Rollback.** Restore the predecessor through the governed rollback owner,
   advancing the runtime generation. Retain the rollback receipt and verify
   that the old child route is fenced.
6. **Tombstone.** Commit the parent/child retirement tombstone through the
   registry owner and retain the tombstone receipt.
7. **No resurrection.** Start a clean process, reload the namespace, and prove
   that the retired route, artifact and generation cannot be selected again.

Resource samples may be interleaved with this lifecycle. Every sample must
identify CPU, GPU or NPU hardware, model, measurement source, attestation
digest, sample count, latency, memory, communication, training and migration
counters. Sources containing `simulation` or `fixture` are rejected.

The verifier is deliberately narrow:

```rust
let receipt = verify_cell_split_target_host_evidence_json(
    &signed_envelope_bytes,
    &externally_pinned_trust_policy,
)?;
assert!(receipt.production_gate_passed);
```

`CellSplitTargetHostEvidenceAdapterV1::ingest_json` is equivalent. The trust
policy is supplied out of band; public keys embedded in the JSON are not
trusted merely because they appear in the envelope. The envelope must contain
host and independent observer signatures over the same canonical payload and
all required lifecycle events in replayable order.

## Future-window collection

Future-window collection starts only after the frozen plan has been registered
and the generator has signed its exact plan digest. The independent timing
observer creates `LongitudinalTimeEvidenceV1` with:

- the frozen Unix-microsecond timestamp;
- two to thirty-two distinct window IDs;
- snapshot IDs already present in the frozen bundle;
- non-overlapping start/end times after the freeze;
- a preregistered minimum duration for every window;
- nonzero observation counts;
- distinct observed source-cut digests; and
- the observer's `SignedLearningEvidenceV1` signature over the canonical window
  payload, available before consumption through
  `cell_split_product_window_signing_payload_v1`.

The observer must be independent from the generator, evaluator and resource
observer by principal, credential chain, signing key and controller. The
window end must be before both the observer's signed issuance time and the
trusted `now_unix_micros` supplied to the verifier. IDs with future-looking
names or synthetic timestamps do not satisfy this gate.

Resource observations enter through
`ProductEvaluationRunnerV1::evaluate_cell_split_temporal_comparison` before its
temporal receipt is sealed. Register the six resource metric sources alongside
the four original OPE metric sources in the frozen ten-metric plan.
`CellSplitResourceMetricMeasurementsV1` contains candidate and baseline arms,
each with raw resource measurements, observation count, failures and rollbacks.
Both observation counts must equal the checked total across the signed windows;
failures and rollbacks cannot exceed that total. Candidate resources must equal
the resource receipt and fit the split's registered budget.

Before holdout consumption, the timing observer signs
`cell_split_product_window_signing_payload_v1(&product_plan, &longitudinal_time,
minimum_future_window_micros)`. Store the digest of those exact bytes in
`CellSplitResourceReceiptV1::observed_window_digest`, populate
`metric_measurements: Some(...)`, and obtain the independent resource observer's
signature over the complete resource receipt. The pre-consumption window helper
uses the same canonical encoding as `future_window_signing_payload_v1` after
production. The producer checks both signatures and observer separation before
consuming the holdout; the final CellSplit evaluator checks the same window
binding again.

The production evaluation sequence is:

1. Freeze the product plan and obtain the generator's signed plan digest.
2. Collect the independently signed future windows and resource observations.
3. Call the resource-aware producer, which consumes the original fenced holdout,
   releases its sealed observations once, and evaluates candidate and baseline.
4. Qualify and persist the signed decision through the existing product owner.
5. Call `evaluate_cell_split_long_horizon_with_standalone_resource_v1` with the same resource and timing
   evidence, then append lifecycle evidence to TaskFlow and the learning ledger.

```rust
let product_temporal_receipt = runner.evaluate_cell_split_temporal_comparison(
    CellSplitProductEvaluationRequestV1 {
        product_plan: &product_plan,
        candidate_plan: &candidate_temporal_plan,
        baseline_plan: &baseline_temporal_plan,
        split: &split,
        profile: &profile,
        resources: &target_host_resource_receipt,
        timing: &longitudinal_time,
        resource_evidence: &signed_resource_observer_evidence,
        verifier: &learning_trust_verifier,
        now_unix_micros: trusted_now_unix_micros,
    },
    &mut final_holdout_provider,
)?;
```

The six resource intervals represent observed finite-window quantities: seconds,
resident MiB, communication MiB, training steps, failure rate and rollback rate.
Checked integer arithmetic rounds their Q32 endpoints outwards. The original
OPE metrics keep their existing estimator and confidence procedure.

This resource-aware receipt supports the live `qualification_bundle` and
`qualify_and_persist` path. The existing `HPEXR001`/`HPEXRP01` execution formats do
not encode the raw resource binding and reject these receipts. A workflow that
requires a durable execution-record round trip must supply a versioned resource
execution codec before using that path; ordinary legacy receipts retain their
original encoding.

The typed evaluation entrypoint is:

```rust
let evaluation = evaluate_cell_split_long_horizon_with_standalone_resource_v1(
    CellSplitEvaluationRequestV1 {
        split: &split,
        profile: &profile,
        temporal: &product_temporal_receipt,
        qualification: &product_qualification_receipt,
        bundle: independent_bundle,
        roles: metric_roles,
        evidence: &signed_evaluation_evidence,
        timing: &longitudinal_time,
        resources: &target_host_resource_receipt,
        resource_evidence: &signed_resource_observer_evidence,
    },
    &learning_trust_verifier,
    trusted_now_unix_micros,
)?;
```

The call rejects local resource origins, missing retention or negative-transfer
support, mismatched no-change baselines, unsealed temporal receipts, role
collisions, missing future windows and resource observations that are not
bound to the target-host sample. It returns an evaluation receipt; it does not
select, activate or retire a child.

## Learning-ledger witness and replay

For each lifecycle transition, append a typed
`CellSplitLifecycleRecordV1` to `CellSplitLearningLedgerV1` with:

- the split and record identity;
- monotonic lifecycle sequence and state transition;
- evaluation/target-host evidence digest;
- current state digest;
- TaskFlow event digest; and
- causal support digest from the regular learning ledger.

The append must use the exact current chain predecessor. The owner fsyncs the
event and advances its independent witness before returning an append receipt.
After the host process is restarted, call `CellSplitLearningLedgerV1::recover`
with the same binding and independently retained witness; a ledger-ahead or
witness-behind state must fail closed as an unwitnessed tail.

The replay packet must contain, at minimum:

```text
proposal signal
governed CellSplitV1 plan
TaskFlow definition/run/event chain
artifact manifest and CAS receipts
target-host signed evidence envelope
target-host production receipt
ProductTemporalEvaluationReceiptV1
ProductQualificationReceiptV1
CellSplitLongHorizonEvaluationReceiptV1
regular learning-ledger snapshot/anchor
CellSplitLearningLedgerV1 anchor and witness frontier
independent future-window observer evidence
```

The clean-room verifier then performs, in order:

```text
verify target-host envelope
  -> recover TaskFlow journal
  -> recover CellSplitLearningLedgerV1 and witness
  -> verify regular learning-ledger snapshot and causal support
  -> verify product qualification and future-window timing
  -> verify CellSplitLongHorizonEvaluationReceiptV1
  -> replay proposal -> evaluate -> canary -> retain/quarantine -> retire/rollback
  -> verify registry generation, route fence, tombstone and no-resurrection
```

There is currently no repository-wide `cell-split-replay` executable. Until a
deployment owner supplies one that reads the retained packet, the available
commands are source/negative-path checks only:

```sh
just test --locked -p codex-hepta-learning-ledger --lib
just test --locked -p codex-hepta-intelligence-eval --lib
just test --locked -p codex-hepta-operator-acceptance --lib
```

These commands must pass for source qualification, but they do not read a
target-host envelope, exercise a live route, wait for future calendar windows,
or create a production receipt. A production replay command must be supplied
by the deployment owner and must fail closed unless it can independently read
and verify every artifact listed above. Its successful output must include the
verified target-host receipt, both ledger witness frontiers, the TaskFlow
replay head, the future-window observer digest and the terminal lifecycle
state. A command that reports only content digests is not sufficient.

No single digest is sufficient. A missing owner, missing independent witness,
unknown write result, or missing future window leaves the run unqualified and
must leave the durable lifecycle in `EvaluationPending`, `Quarantined` or
`RolledBack` according to the recorded evidence.

## Acceptance output

The deployment owner may submit an acceptance packet only when all of these
artifacts are externally retained and reproducible:

1. host/observer-signed target-host envelope and
   `CellSplitTargetHostProductionReceiptV1`;
2. artifact, CAS, registry and live dispatch receipts;
3. restart, power-loss, rollback, tombstone and no-resurrection witnesses;
4. CPU/GPU/NPU resource samples with real hardware attestation;
5. independently signed future-window timing and metric evidence;
6. no-change baseline, retention, task coverage, negative transfer and failure
   metrics;
7. regular learning-ledger decision/outcome snapshot and anchor;
8. `CellSplitLearningLedgerV1` lifecycle journal and witness frontier;
9. TaskFlow replay journal; and
10. a clean-process replay report with all bindings checked.

Full production acceptance requires that externally retained packet. Repository
tests and the source-simulation harness qualify their source boundaries and
regression paths; they do not supply the deployment-owned observations.
Until that packet exists, the strict external evidence result remains **0/8**.
Historical command examples describe scope, not a record of execution. Restoring
these source boundaries does not run the suites or inherit their results.
