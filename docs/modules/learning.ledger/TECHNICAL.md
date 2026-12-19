# learning.ledger technical development guide

**Plan:** `HEPTA-GLOBAL-MODULAR-DEVELOPMENT-PLAN` v8.0.0

**Module:** `learning.ledger`

**Owner:** `learning-platform`

**Deputy:** `cognitive-platform`

**Lifecycle:** `target`

**Source status:** `existing_bound`

**Bootstrap work package:** `LRN-0-CAUSAL-LEARNING-CONTRACTS`

This stable document is the implementation guide for `learning.ledger`. Normative identity, ownership, contract, data-authority and delivery facts remain in the canonical JSON registries. This guide explains how those facts are implemented and operated. Documentation readiness is not source implementation, activation, operator acceptance, promotion or release.

## 1. Identity, mission and ownership

Own causal episode, credit and unlearning lineage facts while preventing self-labelled success.

The primary owner `learning-platform` controls changes inside the declared target roots and is accountable for correctness, backward compatibility, test evidence and rollback. The deputy `cognitive-platform` independently reviews public contracts, authority checks, persistence, migrations, concurrency, resource limits and activation behavior. A work package may narrow this scope but may not widen it. Cross-owner changes require an explicit co-owner or a separate integration package.

Plane `domain`, kind `store`, state model `stateful_append_only` and architecture role `authoritative_store` define placement. The module may optimize locally, but cannot claim global optimality or absorb another module's durable facts.

## 2. Source binding and implementation status

Declared exclusive target roots:

- `codex-rs/hepta-learning-ledger`

Existing declared roots at this exact source snapshot:

- `codex-rs/hepta-learning-ledger`

Non-authoritative implementation evidence roots:

None.

Declared roots not yet present:

None.

`existing_bound` is a source-location fact. The declared roots above are materialized in the bounded V8 source candidate and are covered by the dedicated closed-world inventory, focused tests, all-target compilation, strict lint and exact-head qualification. This status does not activate `learning.ledger`, create a production caller, grant runtime or effect authority, issue independent acceptance, select or promote a candidate, or authorize release. Any later source move updates `MODULES.json`, `SOURCE_BINDINGS.json` and this guide in one candidate.

## 3. Boundary, responsibilities and non-goals

Direct dependencies:

- `platform.types`
- `cognitive.types`
- `kernel.operations`

Authoritative write domains:

- `learning_episode_ledger`
- `learning_credit_ledger`
- `learning_unlearning_lineage`

Explicitly denied capabilities:

- `memory_ledger_mutation`
- `prompt_registry_mutation`
- `self_labeled_success`

The module accepts only registered, bounded, versioned inputs. It rejects unknown critical fields and treats missing authority, stale revisions, scope mismatch and digest mismatch as hard failures. It never directly writes another owner's store. Cross-owner mutation follows local transaction, durable intent, outbox, destination deduplication, acknowledgement and fenced reconciliation.

Non-goals include becoming a general state store, bypassing the Codex execution spine, interpreting model prose as authority, minting an authority consumed by the same component, or converting qualification evidence into deployment authority. A façade may sequence modules but may not own their facts.

## 4. Internal architecture and component decomposition

The bounded components are:

- `schema and migration owner`
- `transactional writer`
- `snapshot read port`
- `integrity and lineage verifier`

Ingress validates identity, version, size, scope and revision before domain logic. The deterministic core receives typed values and is testable without network, filesystem or process-global state unless the module owns that boundary. State-bearing components use one transaction boundary per logical mutation. Publication occurs only after invariants and lineage checks pass.

Adapters translate one registered contract, verify final payload and grant immediately before the boundary, invoke one downstream capability, and map the observed terminal outcome. Queue acceptance or handler completion is never inferred as external success. Component interfaces support deterministic fixtures and fault injection.

Configuration is immutable for one process generation. Changes affecting authority, schema, compatibility, model identity, objective semantics or resource policy create a new revision or generation. Hidden mutable singletons, unbounded queues and implicit store fallback are prohibited.

### Multiscale DecisionCell integration target

Retain cell/organ graph and policy versions, delivered inputs, actual actions, conditional/joint behavior law, source scope, independent outcomes and delayed-outcome watermarks. Keep critic-derived credit distinguishable from observed results; correlated cell calls are not independent training or evaluation units.

Accept circuit operational-choice records by the existing idempotent cross-owner path. Preserve definition, activation, route, conditional policy and child duration; replay does not create a new exposure. See the
[Neural Circuit execution contract](../automation.taskflow/TECHNICAL.md#41-neural-circuit-target-and-legacy-boundary).

Required targeted tests: acknowledgement loss, delayed/censored outcomes, cross-scope replay, policy drift and deletion lineage.

The shared contract and record design are in
[DecisionCell mechanics](../../learning/NEURAL_BIOMIMICRY_SPEC.md);
[organ composition](../../cns/TECHNICAL.md) defines the stable outer boundary.
This target does not change the current native implementation, source status or
product/activation evidence recorded below. No existing wire version is redefined.

### Capacity, depth and learning evidence target

Bind causal activation/representation/policy versions, actual chosen routes and independent outcomes. Preserve task-family/episode/source grouping, depth censoring, estimator cut points and declared ESS meaning; derived gradients or field coordinates are not observed success.

Detailed conditions are in [Cell expressivity](../../learning/NEURAL_BIOMIMICRY_SPEC.md)
and [learning experiments](../../learning/CAUSAL_LONGITUDINAL_SPEC.md). This is a
planned integration requirement, not a change to source or product status.

### Shared-experience and isolated-Agent integration target

Join exact actor/source/Circuit/behavior/delivered-context/outcome references into a training view without claiming ownership of Memory or effect truth. Preserve root-source clusters, policy staleness, missing outcomes, sampling and held-out-task identity. Replay/import is not new exposure.

The target [HNMF contract](../../hnmf/TECHNICAL.md) and
[migration sequence](../../hnmf/MIGRATION.md#7a-shared-experience-delivery-through-existing-owners)
retain current source, wire and capability states.

### Current retrieval relation and complete V3 lineage

`LedgerWriter::current_retrieval_outcome_relation`, in
`retrieval_outcome_relation.rs`, borrows the configured retrieval and learning
owners. It checks the original active assignment, Decision and Outcome, both
owner bindings and witnessed prefixes, and the original Observer's Outcome and
relation signatures under current trust. Its returned view cannot be
constructed or deserialized by a caller. The read adds no Outcome, repairs no
witness and gives no training permission. Pending and Censored Outcomes retain
their original states and are never relabelled as reward.

`freeze_retrieval_dataset_lineage_v1` and
`revalidate_retrieval_dataset_lineage_v1`, in `retrieval_dataset_lineage.rs`,
wrap the original V3 freeze/derive and Evaluator signing preimage. Every included
Outcome needs exactly one original signed relation, and every included Decision
must be covered. An included Decision without an Outcome fails this stricter
wrapper instead of being silently filtered. RetrievalAssignment records stay in
their separate Ledger, outside the learning Decision index. Every later use
rechecks all original sources, signatures, current owners and witness prefixes;
unrelated tail advancement alone does not replace a source.

`HistoricalRetrievalDatasetLineageV1` stores the original receipt, Evaluator
material and complete original signed relations in a bounded historical codec.
Its decoder checks framing, version, checked lengths, canonical fields, digest
and internal source identity; a decoded value is untrusted historical input.
`admit_retrieval_dataset_lineage_history_v1` requires both original current
owners, current signatures and active records, plus exact original witness
frontiers actually recovered and synced or acknowledged after successful sync.
The original bounded V3 prefix is reconstructed with the unchanged membership
verifier. A correctly signed subset or an invented sealed/open witness frontier
does not become admissible merely because its bytes decode.

The historical codec permits retained dataset inputs to be admitted again. It
does not serialize a candidate or loaded model, prove their process restart
recovery, create an Evaluator/CreditAllocator, or confer FinalUse. The crate
depends on the existing Contracts selector DTO and CognitiveTypes byte helpers;
Ledger does not acquire an AgentProtocol dependency. ACK and current RPC
handling stay in AgentProtocol. History admission adds no writer, replayed
Outcome, witness repair or authority grant.

`retrieval_outcome_relation_tests.rs` and
`retrieval_dataset_lineage_tests.rs`, `retrieval_dataset_history_tests.rs` and
`witness_history_tests.rs` are the source obligations for complete
membership, current trust, corrections/revocations, witness failures and original
V3 compatibility. Their listing does not assert that this integrated candidate
has passed its execution gates.

### Partial HIA validation source boundary

The `hia-native` feature delegates three bounded predicates through `validation_native.rs`, the typed `ledger_validation` bridge and `hia/ledger_validation.hepta`: retrieval candidate/selection and exposure validation, authenticated outcome state and full-width time ordering, and exact signed credit conservation. The default feature keeps the original Rust predicates. Optional values retain explicit presence flags, and credit accumulation keeps the original `i128` result semantics.

`LedgerWriter::append_retrieval_assignment` and `LedgerWriter::append_retrieval_assignment_current` are existing public owner entrypoints. The latter resolves the historical predecessor for an existing record identity or the current tail under the writer lock before using the former. Both retain the same Rust normalization, identity checks, predecessor CAS, durable append and witness advancement. These owner facts do not acquire an external-signature requirement. The HIA kernel neither owns a writer nor grants execution authority.

## 5. Contracts, ports and compatibility

Produced contracts:

- `CreditAssignmentReceiptV1`
- `DatasetSnapshotV1`
- `DomainRead::learning_credit_ledgerV1`
- `DomainRead::learning_episode_ledgerV1`
- `DomainRead::learning_unlearning_lineageV1`
- `LearningDecisionV1`
- `LearningEpisodeV1`
- `ModulePort::learning.ledger::learning.eval`
- `ModulePort::learning.ledger::learning.operator`
- `ModulePort::learning.ledger::utility.ndu`
- `OutcomeReceiptV1`

Consumed contracts:

- `ContextCompilationReceiptV1`
- `DomainRead::cross_owner_outboxV1`
- `DomainRead::operation_ledgerV1`
- `IntuitionDecisionReceiptV1`
- `LegalActionCandidateSetV1`
- `ModulePort::cognitive.types::learning.ledger`
- `ModulePort::kernel.operations::learning.ledger`
- `ModulePort::platform.types::learning.ledger`
- `NduPreferenceStateV1`
- `NduSummaryReceiptV1`
- `NeuronSignalReceiptV1`
- `ObjectiveFunctionV1`
- `PromptCandidateSetReceiptV1`
- `PromptDeliveryObservationV1`
- `PromptExerciseDecisionV1`
- `PromptPortfolioReceiptV1`
- `PromptPricingReceiptV1`
- `RunStartSnapshotV1`

Critical protocol schemas:

- `ContextCompilationReceiptV1`
- `CreditAssignmentReceiptV1`
- `DatasetSnapshotV1`
- `IntuitionDecisionReceiptV1`
- `LearningDecisionV1`
- `LearningEpisodeV1`
- `LegalActionCandidateSetV1`
- `NduPreferenceStateV1`
- `NduSummaryReceiptV1`
- `NeuronSignalReceiptV1`
- `ObjectiveFunctionV1`
- `OutcomeReceiptV1`
- `PromptCandidateSetReceiptV1`
- `PromptDeliveryObservationV1`
- `PromptExerciseDecisionV1`
- `PromptPortfolioReceiptV1`
- `PromptPricingReceiptV1`
- `RunStartSnapshotV1`

Every producer validates output before publication and binds semantic fields into the declared digest scope. Every consumer validates version, bounds, producer identity, scope and digest before use. Compatibility is additive only where registered; unknown critical fields are rejected. Contract identifiers, meaning and authority interpretation cannot change in place.

Rust types and canonical JSON represent identical semantics. Tests cover round trips, maximum bounds, missing fields, unknown fields, invalid enums, canonical ordering and digest stability. Error mapping preserves rejected, unavailable, timed out, indeterminate, quarantined and terminally failed outcomes.

## 6. Data authority, persistence and migrations

Owned authoritative or rebuildable domains:

- `learning_credit_ledger`
- `learning_episode_ledger`
- `learning_unlearning_lineage`

Read-only data dependencies:

- `cross_owner_outbox`
- `operation_ledger`

For every owned domain, this module is the only authoritative writer. Mutations are revision- or generation-bound, idempotent for identical semantics and conflicting for a reused identity with different content. Records bind source identity, schema revision, logical sequence and lineage sufficient for correction, deletion and revocation.

Migrations are deterministic and checksum-bound. Store open verifies required schema objects and integrity constraints before reads or writes. Migration failure leaves a recoverable predecessor. Rollback across a schema boundary restores compatible state with the binary.

Projection domains rebuild from declared sources and publish complete generations atomically. Projections never become sources of truth. Retention and deletion preserve lineage and prevent resurrection through indexes, caches, artifacts or backup restore.

## 7. Runtime, concurrency and transaction model

The [current native implementation](../../../qualification/module-execution-dossiers/detail/learning.ledger.md#10-current-native-implementation) identifies the actual state owner, persistent surfaces and lock/transaction boundary. Product composition uses `LedgerWriter`; it consumes either `DurableLedger` or `SegmentedLedger`, one `ActivatedLearningTrustV1`, a separately durable `LedgerWitnessStore`, and host-authorized handles for the actual containing directories. Construction synchronizes the ledger/witness directory entries before the writer can acknowledge facts. The writer owns the backend handle while composed, so the same caller cannot bypass authenticated V2 admission through a raw append surface.

One append transaction prepares and validates the full semantic event, compares the exact predecessor, writes one canonical frame, syncs the ledger, publishes the in-memory state, then advances and syncs the independent witness before returning success. Atomic conserved credit is one `CreditBatchV2` event. Outcome correction accepts only the current same-episode predecessor head, so a fork, stale branch or cycle cannot commit. Segment rotation runs through `LedgerWriter::rotate_segment`, synchronizes the host-supplied successor directory handle, and only then witnesses the new topology before reporting success.

Legacy `LearningLedger`, `DurableLedger`, `SegmentedLedger` and `DurableLearningJournal` APIs remain readable compatibility/testing surfaces. New composed callers use `LedgerWriter`; compatibility availability is not permission to create a second production writer.

[Shared concurrency and transaction requirements](../README.md#shared-concurrency-and-transactions) apply at the corresponding owner boundary.

## 8. Failure semantics, recovery and rollback

Use the error/recovery path linked by the [current native implementation](../../../qualification/module-execution-dossiers/detail/learning.ledger.md#10-current-native-implementation) and the module-specific fault cases in the [module-specific implementation design](../../../qualification/module-execution-dossiers/detail/learning.ledger.md).

Semantic rejection writes no bytes. Ledger I/O uncertainty poisons the backend. If the ledger frame is durable but independent witness persistence is uncertain, `LedgerWriter` returns `IndeterminateAfterLedgerCommit`; reconciliation reuses the original identity, predecessor and digest. A failed anchored recovery never falls back to an unanchored open. A verified rebuildable index may accelerate lookup, but mismatch discards the index and falls back to canonical replay.

Logical revocation and `UnlearningLineageEventV1` preserve audit bytes while excluding the source and causal descendants from the active projection. Production unlearning verifies that the exact historical `DatasetSnapshotReceiptV3` contains the canonical source event and persists both source-event and dataset digests so replay detects substitution. The event's `artifact_id` is a cross-owner handoff identity, not proof of artifact-registry membership: `learning.artifacts` owns dataset→artifact fanout and descendant revocation. They do not prove physical erasure, backup deletion or parameter unlearning. A source library or fixture cannot stand in for host-owned physical durability, backup erasure or external reconciliation.

[Shared failure, recovery and rollback requirements](../README.md#shared-failure-and-recovery) remain mandatory.

### Native validation failure during append and recovery

An unavailable native boundary, an invalid reply, or a status from another validation domain returns `LedgerError::NativeBoundary` (`LRN-E013`). The native configuration does not execute a Rust fallback. The durable and segmented replay paths preserve this semantic failure instead of treating it as a corrupt tail: a native failure must not truncate, repair, append or publish a witness. Existing corruption, incomplete-tail and indeterminate-write rules remain unchanged.

## 9. Security, privacy and threat controls

Owned threat entries:

- `candidate_set_omission`
- `credit_double_count`
- `delayed_reward_misattribution`
- `policy_self_labels_outcome`
- `prompt_delivery_misattribution`
- `propensity_falsification`

The posture is least authority, bounded input, typed contracts, digest binding and independent evidence. Sensitive values are redacted or represented by digests at evidence boundaries. Credentials never enter general logs, learning datasets, prompt factors or cross-module receipts. Authority is operation-bound, final-payload-bound, short-lived and revocation-aware.

Negative tests cover denied capabilities, cross-owner writes, stale or revoked grants, replay with payload drift, unknown fields, oversize input, scope escape, untrusted instruction escalation and secret/provider leakage. Security review is mandatory for new effect boundaries, persistence, network, model invocation or authority semantics.

## 10. Performance, capacity and hot-path policy

The [module-specific implementation design](../../../qualification/module-execution-dossiers/detail/learning.ledger.md) specifies this module's algorithm, pilot ceilings and capacity fixtures. Those target ceilings are not measurements and must not be reported as enforcement of an unimplemented API. Current native limits belong to [codex-rs/hepta-learning-ledger/src/lib.rs](../../../codex-rs/hepta-learning-ledger/src/lib.rs) and the linked implementation components.

[Shared performance and capacity requirements](../README.md#shared-performance-and-capacity) define the measurement/overload obligations for a selected host. The executable [target-host harness](../../../codex-rs/hepta-learning-ledger/examples/target_host_qualification.rs) records exact source/tree/binary identity, append and rotation p50/p95/p99, sustained append throughput, reopen time, storage growth and RSS on the machine where it is run. Its receipt deliberately keeps power-loss, longitudinal-efficacy and production-activation claims false.

## 11. Observability and operations

Use `LedgerWriter` for composed writes. The writer combines the native durable backend, pinned-root-authenticated signer distribution and independently retained `LedgerWitnessStore`. Inspect and reopen existing state before admitting new records; failure of anchored recovery is not permission to fall back to unanchored opening. Segment rotation, retention and backup must preserve both record and topology frontiers. The host remains responsible for selecting and authorizing the correct directory handles, witness placement/isolation, encryption and physical-storage qualification; `LedgerWriter` performs the required directory `sync_all` before acknowledging creation/topology that depends on those entries.

`LedgerIndexCheckpointV1` is rebuildable acceleration state. It binds the exact ledger anchor, record index, active projection, correction heads and revocation/unlearning frontier and is verified by full deterministic regeneration before use.

Current operating and state-format references:

- [codex-rs/hepta-learning-ledger/DURABLE.md](../../../codex-rs/hepta-learning-ledger/DURABLE.md).
- [codex-rs/hepta-learning-ledger/LOCK_OWNERSHIP.md](../../../codex-rs/hepta-learning-ledger/LOCK_OWNERSHIP.md).
- [codex-rs/hepta-learning-ledger/INSPECTION.md](../../../codex-rs/hepta-learning-ledger/INSPECTION.md).
- [codex-rs/hepta-learning-ledger/NATIVE_MAPPING.md](../../../codex-rs/hepta-learning-ledger/NATIVE_MAPPING.md).

[Shared observability and operations requirements](../README.md#shared-observability-and-operations) specify safe events and alert classes; concrete deployment thresholds require the selected host profile.

## 12. Verification and qualification

Current focused test sources (source references, not pass receipts):

- [codex-rs/hepta-learning-ledger/src/durable_tests.rs](../../../codex-rs/hepta-learning-ledger/src/durable_tests.rs); durable commit/recovery and legacy compatibility.
- [codex-rs/hepta-learning-ledger/src/ledger_tests.rs](../../../codex-rs/hepta-learning-ledger/src/ledger_tests.rs); correction-head, atomic-credit and unlearning non-resurrection invariants.
- [codex-rs/hepta-learning-ledger/src/production_tests.rs](../../../codex-rs/hepta-learning-ledger/src/production_tests.rs); signed production writer, independent witness, lost-ack/process-death reconciliation, directory durability, ledger-derived dataset freeze and final-use revalidation.
- [codex-rs/hepta-intelligence/src/outcome_credit_v2.rs](../../../codex-rs/hepta-intelligence/src/outcome_credit_v2.rs); source-composed authenticated terminal Outcome/correction/CreditBatch closure and partial-commit reconciliation.
- [codex-rs/hepta-learning-ledger/src/witness_tests.rs](../../../codex-rs/hepta-learning-ledger/src/witness_tests.rs); independent witness recovery and monotonic frontier checks.
- [codex-rs/hepta-learning-ledger/src/trust_distribution_tests.rs](../../../codex-rs/hepta-learning-ledger/src/trust_distribution_tests.rs); monotonic signer-distribution rotation.
- [codex-rs/hepta-learning-ledger/src/protocol_tests.rs](../../../codex-rs/hepta-learning-ledger/src/protocol_tests.rs); registered protocol round trips and deny-unknown decoding.
- [codex-rs/hepta-learning-ledger/src/checkpoint_tests.rs](../../../codex-rs/hepta-learning-ledger/src/checkpoint_tests.rs); content-addressed index verification and bounded lookup.
- [codex-rs/hepta-learning-ledger/src/causal_v2_tests.rs](../../../codex-rs/hepta-learning-ledger/src/causal_v2_tests.rs); pure V2 validation compatibility.

In `codex-rs`, run `just test -p codex-hepta-learning-ledger`. The command is a test invocation, not a stored result. Inspect the exact-candidate output for passes, failures and skips. The [module-specific implementation design](../../../qualification/module-execution-dossiers/detail/learning.ledger.md) separately labels target acceptance designs.

[Shared verification and qualification requirements](../README.md#shared-verification-and-qualification) retain the source/merge, failure, compilation and independent-evidence obligations.

### Partial HIA qualification obligations

`validation_native_tests.rs` checks typed field packing, optional presence, full-width time ordering, signed conservation and invalid replies. `validation_native_recovery_tests.rs` exercises the real writer, historical retry and durable/segmented reopen paths, including unchanged file bytes on native failure. `hia/tests/test_ledger_validation_abi.py` binds the current native bundle and compares every reference case with freshly compiled original Rust predicates at O0 and O3.

Qualification requires the complete Ledger package in default and native configurations, plus both configurations with `qualification-ack-only-recovery`; compiled test identities must match executed JUnit identities with zero retries. Source navigation and a partial native predicate implementation do not establish current product execution, independent acceptance, activation or release. Those claims require the existing exact-source qualification gates.

## 13. Implementation sequence and work packages

Applicable work packages:

- `LRN-0-CAUSAL-LEARNING-CONTRACTS`
- `LRN-1-DURABLE-EPISODE-LEDGER`

The bootstrap package is `LRN-0-CAUSAL-LEARNING-CONTRACTS`. Development, activation and evidence predecessor graphs are distinct and all are enforced. Contract-first work may run in parallel only with non-overlapping write paths and frozen semantics. Each PR records its bounded contracts, domains, denied authorities, resources, rollback and stop conditions. A coordinator-issued envelope is required only at the coordination boundary that consumes it; it is not additional permission for ordinary authorized repository work.

Source implementation completes only when the declared target root exists, public surfaces match registries, tests pass and exact-head plus merge-candidate evidence is current. Later planned packages may remain without invalidating documentation closure.

## 14. Activation, compatibility and retirement

Activation composes a named product caller through registered ports and verifies authority, configuration, resource and failure behavior. Shadow and qualification callers are not production callers. Source-complete modules remain inactive until activation predecessors and evidence gates pass.

Compatibility adapters are temporary. Retirement requires all named callers migrated, no old-path use, oracle parity where required, rehearsed rollback and independent acceptance. Retirement preserves historical evidence and durable-record interpretability.

## 15. Definition of module completion

Documentation completion requires this guide, exact registry references and closed-world validation. Source completion requires code in the declared root and candidate tests. Composition, qualification, host establishment and release are separate dimensions and must not be collapsed into one status.

At the source level, the module now contains the production-facing writer, authenticated durable decision/outcome/correction/credit/unlearning facts, exact source→dataset unlearning membership proof, ledger-derived dataset freeze plus current-state final-use revalidation and missing-outcome accounting, versioned trust activation, independent witness, directory durability boundary, canonical protocol adapters and verifiable index checkpoint. The evaluated-shadow Decision caller and the authenticated terminal Outcome/correction/CreditBatch closure are source-composed through `LedgerWriter`.

This does **not** establish a live product caller or production writer deployment. The selected host must still provide current pinned-root provisioning/rotation ceremony and trust-distribution transport/key custody, exclusive physical file/directory ownership, independent witness placement, live outcome observers and target-host measurements. Exact-candidate CI is qualification evidence only when the corresponding run passes; independent acceptance, activation, canary, selection, promotion and release remain externally governed.

For `learning.ledger`, this document grants no runtime, production, model, provider, tool, network, filesystem, secret, Matrix, fleet, acceptance, promotion or release authority.

### Work-package execution envelopes

#### `LRN-0-CAUSAL-LEARNING-CONTRACTS`

- State: `planned`; priority: `1`; parallel class: `contract_first_parallel`.
- Owner/deputy: `learning-platform` / `cognitive-platform`.
- Allowed write paths:
- `codex-rs/hepta-learning-ledger/**`
- `codex-rs/hepta-types/**`
- Development predecessors:
- `DOC-1-V8-SEMANTIC-UPGRADE`
- `OBJ-0-OBJECTIVE-CONTRACTS`
- Activation predecessors:
- `DOC-2-DEFAULT-BRANCH-SELECTION`
- Required deliverables:
- `exact_source_identity`
- `source_inventory`
- `static_verification`
- `focused_tests`
- `package_tests`
- `all_target_check`
- `strict_lint`
- `clean_worktree`
- `exact_head_execution`
- `merge_candidate_execution`
- Stop conditions:
- `authority_violation`
- `base_drift`
- `claim_evidence_mismatch`
- `cross_owner_write`
- `unbounded_resource_or_retry`

#### `LRN-1-DURABLE-EPISODE-LEDGER`

- State: `source_implemented`; priority: `1`; parallel class: `contract_coordinated`.
- Owner/deputy: `learning-platform` / `cognitive-platform`.
- Allowed write paths:
- `codex-rs/hepta-learning-ledger/**`
- Development predecessors:
- `LRN-0-CAUSAL-LEARNING-CONTRACTS`
- `MEM-1-STORE`
- Activation predecessors:
- `MEM-1-STORE`
- `LRN-0-CAUSAL-LEARNING-CONTRACTS`
- Required deliverables:
- `exact_source_identity`
- `source_inventory`
- `static_verification`
- `focused_tests`
- `package_tests`
- `all_target_check`
- `strict_lint`
- `clean_worktree`
- `exact_head_execution`
- `merge_candidate_execution`
- Stop conditions:
- `authority_violation`
- `base_drift`
- `claim_evidence_mismatch`
- `cross_owner_write`
- `unbounded_resource_or_retry`

<!-- BEGIN GENERATED EXACT REGISTRY PROJECTION -->
### Exact closed-world registry projection

This generated projection binds `learning.ledger` to the current canonical contract, protocol, data, delivery and threat registries. The registries remain authoritative; this block is a digest-checked documentation projection.

**Produced contracts:**
- `CandidateSetCompletenessReceiptV1`
- `CreditAssignmentReceiptV1`
- `DatasetSnapshotV1`
- `DomainRead::learning_credit_ledgerV1`
- `DomainRead::learning_episode_ledgerV1`
- `DomainRead::learning_unlearning_lineageV1`
- `LearningDecisionV1`
- `LearningEpisodeV1`
- `ModulePort::learning.ledger::learning.eval`
- `ModulePort::learning.ledger::learning.operator`
- `ModulePort::learning.ledger::utility.ndu`
- `OutcomeReceiptV1`
- `OutcomeWatermarkV1`

**Consumed contracts:**
- `ContextCompilationReceiptV1`
- `DomainRead::cross_owner_outboxV1`
- `DomainRead::operation_ledgerV1`
- `IntuitionDecisionReceiptV1`
- `LegalActionCandidateSetV1`
- `ModulePort::cognitive.types::learning.ledger`
- `ModulePort::kernel.operations::learning.ledger`
- `ModulePort::platform.types::learning.ledger`
- `NduPreferenceStateV1`
- `NduSummaryReceiptV1`
- `NduUpdateReceiptV1`
- `NeuronSignalReceiptV1`
- `ObjectiveFunctionV1`
- `PromptCandidateSetReceiptV1`
- `PromptDeliveryObservationV1`
- `PromptExerciseDecisionV1`
- `PromptPortfolioReceiptV1`
- `PromptPricingReceiptV1`
- `RunStartSnapshotV1`

**Typed protocols:**
- `CandidateSetCompletenessReceiptV1`
- `ContextCompilationReceiptV1`
- `CreditAssignmentReceiptV1`
- `DatasetSnapshotV1`
- `IntuitionDecisionReceiptV1`
- `LearningDecisionV1`
- `LearningEpisodeV1`
- `LegalActionCandidateSetV1`
- `NduPreferenceStateV1`
- `NduSummaryReceiptV1`
- `NduUpdateReceiptV1`
- `NeuronSignalReceiptV1`
- `ObjectiveFunctionV1`
- `OutcomeReceiptV1`
- `OutcomeWatermarkV1`
- `PromptCandidateSetReceiptV1`
- `PromptDeliveryObservationV1`
- `PromptExerciseDecisionV1`
- `PromptPortfolioReceiptV1`
- `PromptPricingReceiptV1`
- `RunStartSnapshotV1`

**Owned data domains:**
- `candidate_set_completeness_receipt_v1`
- `learning_credit_ledger`
- `learning_episode_ledger`
- `learning_unlearning_lineage`
- `outcome_watermark_v1`

**Read data domains:**
- `cross_owner_outbox`
- `ndu_update_receipt_v1`
- `operation_ledger`

**Work packages:**
- `LRN-0-CAUSAL-LEARNING-CONTRACTS`
- `LRN-1-DURABLE-EPISODE-LEDGER`

**Owned threats:**
- `candidate_set_omission`
- `credit_double_count`
- `delayed_reward_misattribution`
- `policy_self_labels_outcome`
- `prompt_delivery_misattribution`
- `propensity_falsification`

<!-- END GENERATED EXACT REGISTRY PROJECTION -->

## 16. V8.2 pre-coding implementation-readiness overlay

The canonical readiness overlay binds `learning.ledger` to primary lane `LANE-E-LEARNING`. The following implementation-level specifications are mandatory alongside Sections 1–15:

- [`RDY-SRC`](../../readiness/SOURCE_BASELINE_AND_BRANCH_POLICY.md)
- [`RDY-PAR`](../../readiness/PARALLEL_DEVELOPMENT.md)
- [`RDY-OBJ`](../../readiness/OBJECTIVE_COMPILER_EXECUTION.md)
- [`RDY-NDU`](../../readiness/NDU_SYSTEM_EXECUTION.md)
- [`RDY-NEU`](../../readiness/NEURON_RUNTIME_EXECUTION.md)
- [`RDY-LRN`](../../readiness/LEARNING_EVALUATION_EXECUTION.md)

Owned readiness protocols:

- None.

Consumed readiness protocols:

- `EvaluationPlanV1`
- `NduIterationReceiptV1`
- `NeuronTickReceiptV1`
- `ObjectiveCompileReceiptV1`
- `ObjectiveConflictReceiptV1`
- `ParallelLaneEnvelopeV1`
- `UtilityContributionV1`

Ordinary authorized coding identifies the Git baseline, relevant contracts, owned paths, mandatory fixtures, deterministic fallback and rollback. A runtime coordinator admitting an envelope still verifies its current `CanonicalSourceReceiptV1`, frozen contract/readiness digest, expiry and zero authority delta; manually issuing an envelope is not a separate permission gate for ordinary repository work. This overlay does not change activation, acceptance, selection, promotion or release.

### Incremental product append and exact reads

`LedgerWriter` reuses the backend-validated ledger projection and constant-size frontier instead of constructing a full history snapshot for every ordinary append. Exact record/episode indexes resolve historical retries and authenticated decision references, with active-record checks preserving correction and revocation semantics. Recovery still replays and validates persisted history, and explicit dataset freeze/audit snapshots may traverse history. This is not a claim of constant-time recovery or unbounded retention. The signed product history measurement exercises append, indexed lookup, exact retry, recovery, file growth and process memory without replacing fsync, signatures or the independent witness.

## 17. Source implementation receipt

The bootstrap source-location obligation for `learning.ledger` is implemented by work package `LRN-0-CAUSAL-LEARNING-CONTRACTS` in:

- `codex-rs/hepta-learning-ledger`

The source candidate is checked by `.github/workflows/hepta-consolidated-source.yml`, including closed-world inventory, package tests, all-target compilation, strict Clippy and clean tracked state. This receipt is source implementation evidence only. It grants no runtime, production-writer, model-provider, external-effect, independent-acceptance, selection, promotion, merge or release authority.
