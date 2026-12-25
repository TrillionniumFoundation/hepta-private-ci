# learning.plasticity production operating profile

This is the concrete host profile for the authenticated plasticity proposal adapter.
The numbers below are operational stop/alert thresholds, not measured performance
claims. A deployment may be stricter but must not silently relax them.

## Authority and ownership

The product-workspace adapter entrypoint is
`codex-rs/hepta-intelligence::propose_authenticated_parameter_plasticity_v1`.
It can construct and persist a proposal only. It has no selection, training,
installation, runtime-topology, promotion or release authority. `codex-rs/hepta-agentd::propose_agentd_plasticity_v1` is now called by the long-lived
`PlasticityRuntimeOwnerV1` supervised from the real Agentd `runtime.rs` task set. The state-held `AgentdLearningPlasticityProducerV1` is the named non-test producer for both parameter and topology submissions; it owns only the bounded handle. The owner recomputes the current artifact and durable learning-ledger frontiers
and requires context-bound owner evidence for dataset, update-rule, modulator,
modulator-broadcast, eligibility, mutation-policy and per-parameter signals before
invoking the adapter. Every owner query binds the live artifact/ledger heads; parameter signals additionally bind the exact eligibility, modulator, learning-rate and bound values used by deterministic generation. `DatasetSnapshotReceiptV3` and immutable Policy artifacts have concrete owner adapters; NDU projection state supplies the current modulator, the immutable broadcast-policy artifact binds projection weights, neuron.runtime supplies the anchored eligibility checkpoint, and exact ParameterSignal receipts recompute the consumed numeric values. All of these paths fail closed on stale, rolled-back, unavailable, wrong-owner or value-substituted state. A complete evidence-kind→owner allowlist is enforced
separately from resolver authentication, so a valid receipt from the wrong owner
cannot satisfy admission. The owner is attached explicitly through `AgentdConfig`, uses a bounded in-process
queue and is fenced by the current Running/ready Agentd generation. No public plasticity
wire method or fallback writer is created. `AgentdState::submit_parameter_plasticity_v1`
and `submit_topology_plasticity_v1` call the state-held producer, whose
`submit_parameter` and `submit_topology` methods forward to the bounded runtime handle.
The lifetime E2E enters through the State methods and covers first write, daemon
restart, anchored reopen and idempotent replay
for both proposal registries. This source composition is not evidence that a deployed
target host executed or accepted it, so product execution remains unproved.

The selected host owns four independent facts: current learning-evidence trust state,
current artifact/evidence frontier witness, authoritative owner-evidence resolution,
and the proposal-registry anchor/fence.
Agentd now provides parameter and topology anchor/fence stores over one shared
append-only checksum-framed journal. Deployment must place each journal in a rollback
domain independent from its registry file. A complete invalid journal frame is
corruption and is never silently discarded; only an incomplete final crash tail may
be truncated after all complete predecessors validate. The proposal registry file
MUST NOT be the only copy of its acknowledged anchor. Writer-fence issuance, registry
generation rollover and anchor persistence are serialized by the journal.

An adapter append is acknowledged only after `PlasticityAnchorCommitterV1` durably
persists the resulting current registry anchor in that independent rollback domain.
The repository fault fixture also holds the external acknowledgement while presenting a rolled-back header-only registry and requires reopen to fail with `AcknowledgedHistoryMissing`; this proves the reconciliation rule, not physical storage-domain independence.
If the anchor commit fails after the registry append, the adapter writer is poisoned,
returns `AnchorPersistenceFailed`, and MUST NOT perform another operation until an
anchored reopen reconciles the durable file with previously acknowledged history.

## Topology proposal operations

Topology proposal construction is also source-composed through
`AgentdState::submit_topology_plasticity_v1`, followed by
`AgentdLearningPlasticityProducerV1::submit_topology` and
`PlasticityRuntimeHandleV1::propose_topology`. The long-lived owner then calls
`propose_agentd_topology_plasticity_v1`, which invokes
`propose_authenticated_topology_plasticity_v1`. Every update binds a typed
`WriterHandoffPlanV1` with distinct owners, an advancing writer fence, source-store,
migration, rollback and acknowledgement-contract digests. The complete governed
proposal is persisted in `DurableTopologyProposalRegistryV1`, with the same
lock-before-bootstrap and external-anchor posture as parameter proposals.

`StructuralCanaryControllerV1` remains an observation-only bounded state machine and cannot apply topology. The external `codex-hepta-runtime` owner now provides separate execution boundaries. Healthy replacement revalidates the governed proposal and exact writer handoff, requires every predecessor organ Ready, claims a single-use FinalUse grant immediately before live CNS replacement, and returns a deny-all execution receipt. Fault recovery accepts only a Stopped/Quarantined predecessor, requires the exact next generation, and claims a second grant bound to the distinct `runtime.hepta-live-shell.topology-recovery` destination. `build_structural_canary_plan_v1` accepts the durable topology
registry plus proposal/candidate IDs and reads the stored governed proposal and original
append receipt internally; `StructuralCanaryPlanV1` fields are not externally
constructible. It rejects proposal/admission/frame/candidate/handoff/rollback drift.
The plan binds that durable sequence/frame and candidate identity in addition to the
rollback, writer-handoff set, baseline health and thresholds. Safety violation,
lineage mismatch, excess regression or an unverified rollback causes terminal abort.
The receipt binds the complete plan and a rolling chain over every observation;
reaching the minimum successful-step threshold remains `Running` until an explicit
`finish()` transition.
`observe_authenticated_structural_canary_v1` is the product-facing observation boundary. A current trusted `Observer` must sign the plan digest and every observation field (health/evidence, regression count, safety violation, lineage mismatch and rollback verification) before the state machine is called. Direct caller assertions are therefore not accepted by the composed canary path. An Accepted source receipt is still not activation authority and is not evidence of a
real host canary run.

## Required events

A selected host MUST emit one bounded event for: `proposal_attempt`,
`generator_rejected`, `evidence_rejected`, `evaluation_rejected`, `registry_conflict`,
`owner_evidence_missing`, `owner_evidence_unauthorized`, `owner_evidence_stale`,
`owner_evidence_context_mismatch`, `registry_busy`, `registry_indeterminate`,
`registry_poisoned`, `anchor_commit_failed`, `anchor_mismatch`,
`acknowledged_history_missing`, `proposal_appended`,
`topology_proposal_attempt`, `topology_handoff_rejected`, `topology_proposal_appended`,
`topology_anchor_commit_failed`, `structural_canary_started`,
`structural_canary_aborted`, and `structural_canary_observation`.

Events contain digests/IDs and numeric counts only. Raw model parameters, signatures,
credentials, dataset records and payload bytes are prohibited from logs.

## SLO and stop thresholds

- **Integrity:** any `anchor_mismatch`, `acknowledged_history_missing`, corrupt frame,
  authority-granted condition, signature/trust-context mismatch, or failed external
  anchor commit is an immediate stop and page. No automatic fallback to unanchored
  open is permitted.
- **Indeterminate durability:** any write/sync `Indeterminate` or poisoned writer is an
  immediate stop for that handle. Reopen only after reconciling an independently
  retained anchor. Blind retry is prohibited.
- **Capacity:** warn at `>=80%` configured proposal-record capacity; stop admission at
  `>=95%` until retention/rollover is explicitly authorized. Capacity exhaustion is
  never handled by deleting history in place.
- **Conflict:** alert when semantic conflicts exceed 1% of proposal attempts in a
  rolling 15-minute window or any single proposal ID/slot produces repeated drift.
- **Authentication:** page on any accepted request whose authenticated Generator,
  Observer and Evaluator do not satisfy pairwise signed-role separation, or whose
  owner-evidence receipt, including the mutation-policy receipt, cannot be resolved
  against its exact live artifact/ledger frontier, artifact/window/dataset context,
  per-signal values and evidence-kind owner allowlist;
  the implementation is expected to make these states unreachable.
- **Mutation grammar provenance:** reject a parameter mutation policy whose canonical
  `MutationGrammarManifestV1` semantic digest is zero, missing or differs from the
  manifest admitted by the selected host/control-engineering boundary.
- **Latency target:** host p99 for authenticated generation + evidence/evaluation
  admission + durable append + external anchor commit should remain below 2 seconds
  for the bounded profile. Exceeding this for 15 minutes disables new plasticity
  attempts but does not affect the currently selected runtime artifact.

These thresholds are the required operating profile for a deployed target host. The
Agentd source callsites now exist, but the thresholds are not measured SLO evidence
until a target-host telemetry stream and exact execution receipts exist.

## Recovery runbook

1. Freeze new plasticity attempts; do not modify the selected runtime artifact.
2. Retain the suspect registry bytes, last externally acknowledged anchor, writer
   fence, trust snapshot and artifact/evidence frontier receipts.
3. On `Indeterminate`, `Poisoned` or `AnchorPersistenceFailed`, discard the in-process
   writer handle. Do not convert a failed anchor commit into success based only on the
   registry file.
4. Reopen parameter state only with `AnchoredPlasticityWriterV1::reopen_anchored`
   and the independently retained last acknowledged anchor. The Agentd anchor journal
   must also replay cleanly. It may trim only an incomplete last journal frame; a
   complete checksum/sequence/fence violation is an incident and must remain intact
   for recovery. A valid proposal file may contain later unacknowledged frames;
   reconciliation may inspect them because `open_anchored` proves the trusted prefix
   before any proposal-file repair. Anchor mismatch or missing acknowledged history
   requires operator recovery; never truncate a complete invalid frame first.
5. Reverify current trust/revocation, artifact/evidence frontiers and every typed
   owner-evidence receipt before retrying proposal construction. Do not replace an
   unavailable owner resolver with opaque-digest acceptance.
6. An identical proposal retry may return the original record. Semantic drift in an
   occupied artifact/window slot remains a conflict.
7. Registry rollover uses the explicit Agentd rollover entrypoint with the exact
   previously acknowledged anchor. If a crash occurs after a new fence is journaled,
   resume that pending fence through the restricted unacknowledged-bootstrap API.
   Empty files, exact header-only state and an incomplete first-frame crash tail are
   recoverable. Any complete unacknowledged proposal frame is preserved and rejected
   as `UnacknowledgedHistoryPresent`; reconcile it explicitly before proceeding.
   Never issue another fence to skip the interrupted generation.
8. Topology proposal recovery follows the same rule through
   `DurableTopologyProposalRegistryV1::reopen_anchored` and the Agentd topology anchor
   journal. Never convert a missing topology anchor into a fresh bootstrap.
9. Resume only after the new current anchor is durably retained outside the registry
   rollback domain. A same-domain copy does not satisfy the external commit.

## Final-admission and retained-owner operating rules

Bootstrap must bind the exact registry identity, independently retained anchor,
live generation and owner-authorized policy before accepting a producer.
Keep the Current route from AgentdState to its state-held producer and lifetime
runtime owner. A caller must not instantiate a second owner or bypass typed
admission by calling an older Source16d entrypoint. Current seconds and explicit
Source16d milliseconds are separate evidence profiles.

Before admission, verify current stop/drain state, the next generation,
monotonic owner time, signed-evidence expiry and final coverage. Preparation,
history reads, insertion preflight and serialization are not admission. The
once-only final check runs after these operations and while the final guard can
remain held through append and anchor durability. Apply the same checks to a
retry: an idempotent existing proposal is not permission to ignore a new
cancellation, expired signature, stale generation or regressing clock.

Treat a confirmed rejection before the final boundary as no durable proposal.
Treat a successful append with an uncertain acknowledgement as an observation
and reconciliation problem, never permission to append a different proposal.
Do not convert uncertainty into success or retry by reopening a fresh registry.
A drain request cannot be reversed on the same lifetime owner.

Retained-descriptor integrity is checked on every positive observation and
retry, before mutation and after writing. Unexpected header, frame, digest,
length or end-of-file changes poison the owner. Preserve the descriptor and
diagnostic evidence, stop that producer and use the original recovery path.
A separate readable copy or matching path spelling does not clear poison.

An interrupted empty-file bootstrap may resume only the exact authorized
header prefix. A full header, complete unacknowledged history, unknown partial
frame, changed retained minimum or competing writer requires explicit
reconciliation; no operational script may truncate, rewrite or silently
re-enrol it. Retain the independent anchor in a different rollback domain.
The original bounded streaming checks and capacity limits apply during recovery
as well as the steady-state path.

## V1 rollover and consumption boundary

A registry rollover is a new owner/generation transition with an independently
retained minimum; it is not a reset of consumed work. Registry V1 has no global
cross-generation consumption index. A host that cannot prove the intended
consumption lineage must stop and obtain the missing owner evidence rather
than infer safety from an empty new file. Parameter and topology proposals
remain proposal-only outputs, and external acceptance, activation, promotion
and release are separate owner decisions.

## Canary and qualification

A production activation claim requires target-host execution evidence in addition to
the implemented Agentd source callsites, plus an exact-head and synthetic-merge run
covering: V3 deterministic generation, trust-region
rejection, signature expiry/revocation, generator/evaluator and observer/evaluator
controller collisions, missing evaluation, independently-attested durable no-update
terminal behavior, owner-evidence missing/stale/context or signal-value substitution,
concrete dataset/policy live-frontier rollback rejection, stale/frontier witness,
anchored reopen, failed external-anchor
commit and poisoned-writer behavior, old-prefix rollback, incomplete-tail recovery,
writer-fence mismatch, append-only anchor-journal crash-tail recovery and complete-frame
corruption rejection, zero-complete-frame bootstrap recovery plus complete-unacknowledged
history rejection, monotonic generation rollover, canonical mutation-grammar digest
binding, evidence-kind wrong-owner denial, typed parameter-mutation-policy
protected-surface denial, topology writer-handoff validation, topology anchored reopen and append/ack registry-only rollback rejection,
topology self-activation denial, authenticated structural-canary observation binding,
and structural-canary abort semantics. Repository qualification additionally performs an actual live CNS cutover, forces the serving host into a stopped/faulted state, executes a separately FinalUse-authorized stopped-generation recovery as the next generation, verifies serving recovery, and only then signs the canary observation through the independent Observer boundary. This proves repository source composition, not deployment. The selected target host must repeat the path with production telemetry, physically independent rollback domains and operator evidence. Until those receipts exist, product execution, independent acceptance, activation and release remain false even when source compilation/tests pass.
