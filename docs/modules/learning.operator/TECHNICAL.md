# learning.operator technical development guide

**Plan:** `HEPTA-GLOBAL-MODULAR-DEVELOPMENT-PLAN` v8.0.0

**Module:** `learning.operator`

**Owner:** `learning-platform`

**Deputy:** `qualification-plane`

**Lifecycle:** `target`

**Source status:** `existing_bound`

**Bootstrap work package:** `HBO-0-BELLMAN-OPERATOR-CONTRACTS`

This stable document is the implementation guide for `learning.operator`. Normative identity, ownership, contract, data-authority and delivery facts remain in the canonical JSON registries. This guide explains how those facts are implemented and operated. Documentation readiness is not source implementation, activation, operator acceptance, promotion or release.

## 1. Identity, mission and ownership

Train bounded Bellman/operator candidates in qualification space without online production mutation.

The primary owner `learning-platform` controls changes inside the declared target roots and is accountable for correctness, backward compatibility, test evidence and rollback. The deputy `qualification-plane` independently reviews public contracts, authority checks, persistence, migrations, concurrency, resource limits and activation behavior. A work package may narrow this scope but may not widen it. Cross-owner changes require an explicit co-owner or a separate integration package.

Plane `qualification`, kind `trainer`, state model `stateful_shadow` and architecture role `slow_learner` define placement. The module may optimize locally, but cannot claim global optimality or absorb another module's durable facts.

## 2. Source binding and implementation status

Declared exclusive target roots:

- `codex-rs/hepta-bellman-operator`

Existing declared roots at this exact source snapshot:

- `codex-rs/hepta-bellman-operator`

Non-authoritative implementation evidence roots:

None.

Declared roots not yet present:

None.

`existing_bound` is a source-location fact. The declared roots above are materialized in the bounded V8 source candidate and are covered by the dedicated closed-world inventory, focused tests, all-target compilation, strict lint and exact-head qualification. This status does not activate `learning.operator`, create a production caller, grant runtime or effect authority, issue independent acceptance, select or promote a candidate, or authorize release. Any later source move updates `MODULES.json`, `SOURCE_BINDINGS.json` and this guide in one candidate.

## 3. Boundary, responsibilities and non-goals

Direct dependencies:

- `platform.types`
- `learning.ledger`
- `learning.artifacts`
- `kernel.evidence`

Authoritative write domains:

None.

Explicitly denied capabilities:

- `online_current_artifact_mutation`
- `production_write`

The module accepts only registered, bounded, versioned inputs. It rejects unknown critical fields and treats missing authority, stale revisions, scope mismatch and digest mismatch as hard failures. It never directly writes another owner's store. Cross-owner mutation follows local transaction, durable intent, outbox, destination deduplication, acknowledgement and fenced reconciliation.

Non-goals include becoming a general state store, bypassing the Codex execution spine, interpreting model prose as authority, minting an authority consumed by the same component, or converting qualification evidence into deployment authority. A façade may sequence modules but may not own their facts.

## 4. Internal architecture and component decomposition

The bounded components are:

- `dataset snapshot loader`
- `feature and target builder`
- `bounded trainer`
- `evaluation hook`
- `artifact emitter`

Ingress validates identity, version, size, scope and revision before domain logic. The deterministic core receives typed values and is testable without network, filesystem or process-global state unless the module owns that boundary. State-bearing components use one transaction boundary per logical mutation. Publication occurs only after invariants and lineage checks pass.

Adapters translate one registered contract, verify final payload and grant immediately before the boundary, invoke one downstream capability, and map the observed terminal outcome. Queue acceptance or handler completion is never inferred as external success. Component interfaces support deterministic fixtures and fault injection.

Configuration is immutable for one process generation. Changes affecting authority, schema, compatibility, model identity, objective semantics or resource policy create a new revision or generation. Hidden mutable singletons, unbounded queues and implicit store fallback are prohibited.

### Multiscale DecisionCell integration target

Execute bounded local tensor-training jobs for heads/adapters and justified NDU-sensitive policy updates through existing learning infrastructure. Freeze reference critics and peer bundles; proper prediction supervision does not disappear when utility is optimized. Do not interpret stochastic Z or a bounded eligibility summary as full Transformer gradients.

Train routing/activation/termination policies separately from cell heads against fixed NDU-consistent targets. Shared trainers do not mutate the selected live circuit or become its executor. See the
[Neural Circuit execution contract](../automation.taskflow/TECHNICAL.md#41-neural-circuit-target-and-legacy-boundary).

Required targeted tests: frozen-target replay, actual trainable-tensor masks, bounded optimizer memory, deterministic seeds and unsupported estimator rejection.

The shared contract and record design are in
[DecisionCell mechanics](../../learning/NEURAL_BIOMIMICRY_SPEC.md);
[organ composition](../../cns/TECHNICAL.md) defines the stable outer boundary.
This target does not change the current native implementation, source status or
product/activation evidence recorded below. No existing wire version is redefined.

### Capacity, depth and learning evidence target

Declare pathwise versus score/critic/distillation estimators, gradient stops and unroll length. Test local sensitivities against tractable oracles; match nonlinear NDU objectives explicitly. Treat meta-adaptation rules and optimizer state as versioned candidates, not automatic capability from local fine-tuning.

Detailed conditions are in [Cell expressivity](../../learning/NEURAL_BIOMIMICRY_SPEC.md)
and [learning experiments](../../learning/CAUSAL_LONGITUDINAL_SPEC.md). This is a
planned integration requirement, not a change to source or product status.

### Shared-experience and isolated-Agent integration target

Consume admitted frozen multi-shard replay views, not live concatenated agent logs. Enforce training purpose, estimator support, independent target outcomes and private/common parameter masks. An uncertain or unsupported RL sample can enter only a separately justified training class.

The target [HNMF contract](../../hnmf/TECHNICAL.md) and
[migration sequence](../../hnmf/MIGRATION.md#7a-shared-experience-delivery-through-existing-owners)
retain current source, wire and capability states.

### Owner-derived terminal Cell baseline

[owner_terminal.rs](../../../codex-rs/hepta-bellman-operator/src/owner_terminal.rs)
freezes and fits one constant-state terminal-value table from authenticated
LedgerWriter decisions and terminal outcomes. It resolves the bounded frozen
source set through the replay-built digest index, preserves source sequence, and
revalidates correction/revocation before fitting. Mixed state/objective/action
sets, units, incomplete results and insufficient per-action support reject.

The payload uses the existing artifact registry and pinned loader.
[terminal_cell_owner.rs](../../../codex-rs/hepta-agentd/tests/terminal_cell_owner.rs)
exercises evidence, freeze, fit, persistence, reload, a later generation and
withdrawal. This is a deterministic table baseline, not a Laya backend, general
Bellman solver, causal policy-improvement proof or deployment selection.

### Opt-in HIA tabular statistics

The existing tabular fit owner in `codex-rs/hepta-bellman-operator/src/learned.rs`
keeps grid and sample admission, duplicate evidence rejection, work-control
checkpoints, evidence ordering and artifact digest construction. With `hia-native`,
its private `CellAccumulator` delegates the count, signed `i128` sum, minimum,
maximum and final ties-to-even `FixedQ32` mean through
`learned_statistics_native.rs` and the borrowed utility wrapper to
`hia/tabular_statistics.hepta`. The default Rust arithmetic remains available
through the original compile-time branch; native errors do not fall back to it.

The compatibility fit keeps its 100,000-sample limit. The existing
`fit_tabular_operator_controlled_v3` keeps the 1,000,000-sample limit and live
`WorkControlV1` cancellation, deadline and operation-budget checks. The fixed
frames use 72 input bytes, 64 output bytes and 64 workspace bytes on the stack.
The input contract checks `count * minimum <= sum <= count * maximum` before
rounding, including negative fractions and signed extrema. Rejected frames and
insufficient buffers write neither output nor workspace. The typed decoder
validates a complete reply before changing accumulator fields; mean calculation
preserves the admitted count, sum and extrema. Native boundary failures map to
the existing `LearnedOperatorError::Arithmetic` result.

`hepta-agentd/hia-native` forwards to `hepta-bellman-operator/hia-native`, which
selects the optional native utility and its `tabular-statistics` feature. The
existing default feature lists do not change. Final Cargo lock, Bazel, toolchain,
module-role and native link-receipt bindings must be regenerated and checked on
the actual integrated source. This source description does not change ownership,
writer authority, deployment state or the claim boundaries in the implementation
map. A pure numeric leaf result does not establish the complete Bellman crate or
a product learning loop.

### Opt-in HIA cell statistic admissibility

Direct prediction, payload encoding and pinned payload loading share the existing
`validate_tabular_artifact` owner. Under `hia-native`, its numerical predicate calls
`learned_cell_bounds_native.rs`, the safe borrowed utility and
`hia/tabular_cell_bounds.hepta`. For count `n`, minimum `a`, maximum `b` and mean
`m`, the leaf checks `a <= m <= b` and the original attainable interval:

```text
round_ties_even(((n - 1) * a + b) / n) <= m
m <= round_ties_even((a + (n - 1) * b) / n)
```

The calculation retains exact signed 128-bit intermediates across the full
`FixedQ32` range. A singleton requires identical minimum, maximum and mean.
Counts outside `1..=1_000_000` produce a false result, matching the validator's
existing `Grid` result. Each call uses 48 input bytes and 16 output/workspace
bytes. The decoder accepts only a complete version-1 reply with Boolean 0 or 1;
native refusal returns the existing `Grid` error.

The validator retains authority and digest checks, ordered cells, unique evidence,
sensor/action cardinality and the aggregate sample budget. The default feature
keeps the original Rust arithmetic, which also remains available to the existing
native-feature test references. The utility's `tabular-cell-bounds` feature can
compile independently and links through the shared native build helper.

The original full Rust validator, extracted verbatim with its cell/artifact types
and rounding function, supplies the numerical differential oracle. The raw ABI
gate covers signed extrema, ties-to-even neighbors, count limits, rejected frames,
buffer boundaries and concurrent arithmetic. Complete Bellman default/native
tests, current aggregate native/link admission and product consumers remain the
integration gates for the final source.

## 5. Contracts, ports and compatibility

Produced contracts:

- `BellmanOperatorArtifactV1`
- `RegularityProfileV1`

Consumed contracts:

- `CreditAssignmentReceiptV1`
- `DatasetSnapshotV1`
- `DomainRead::learning_artifact_registryV1`
- `DomainRead::learning_credit_ledgerV1`
- `DomainRead::learning_episode_ledgerV1`
- `DomainRead::learning_unlearning_lineageV1`
- `DomainRead::operator_sensor_core_registryV1`
- `DomainRead::qualification_evidenceV1`
- `LearningDecisionV1`
- `LearningEpisodeV1`
- `ModulePort::kernel.evidence::learning.operator`
- `ModulePort::learning.artifacts::learning.operator`
- `ModulePort::learning.ledger::learning.operator`
- `ModulePort::platform.types::learning.operator`
- `OperatorSensorCoreManifestV1`
- `OutcomeReceiptV1`

Critical protocol schemas:

- `CreditAssignmentReceiptV1`
- `DatasetSnapshotV1`
- `LearningDecisionV1`
- `LearningEpisodeV1`
- `OperatorSensorCoreManifestV1`
- `OutcomeReceiptV1`
- `RegularityProfileV1`

Every producer validates output before publication and binds semantic fields into the declared digest scope. Every consumer validates version, bounds, producer identity, scope and digest before use. Compatibility is additive only where registered; unknown critical fields are rejected. Contract identifiers, meaning and authority interpretation cannot change in place.

Rust types and canonical JSON represent identical semantics. Tests cover round trips, maximum bounds, missing fields, unknown fields, invalid enums, canonical ordering and digest stability. Error mapping preserves rejected, unavailable, timed out, indeterminate, quarantined and terminally failed outcomes.

## 6. Data authority, persistence and migrations

Owned authoritative or rebuildable domains:

None.

Read-only data dependencies:

- `learning_artifact_registry`
- `learning_credit_ledger`
- `learning_episode_ledger`
- `learning_unlearning_lineage`
- `operator_sensor_core_registry`
- `qualification_evidence`

For every owned domain, this module is the only authoritative writer. Mutations are revision- or generation-bound, idempotent for identical semantics and conflicting for a reused identity with different content. Records bind source identity, schema revision, logical sequence and lineage sufficient for correction, deletion and revocation.

Migrations are deterministic and checksum-bound. Store open verifies required schema objects and integrity constraints before reads or writes. Migration failure leaves a recoverable predecessor. Rollback across a schema boundary restores compatible state with the binary.

Projection domains rebuild from declared sources and publish complete generations atomically. Projections never become sources of truth. Retention and deletion preserve lineage and prevent resurrection through indexes, caches, artifacts or backup restore.

## 7. Runtime, concurrency and transaction model

The [current native implementation](../../../qualification/module-execution-dossiers/detail/learning.operator.md#8-current-native-implementation) identifies the actual state owner, in-memory versus persistent surfaces, and lock/transaction boundary. Use that implementation scope when composing the module; target state-machine operations are identified in the [module-specific implementation design](../../../qualification/module-execution-dossiers/detail/learning.operator.md).

[Shared concurrency and transaction requirements](../README.md#shared-concurrency-and-transactions) apply at the corresponding owner boundary.

## 8. Failure semantics, recovery and rollback

Use the error/recovery path linked by the [current native implementation](../../../qualification/module-execution-dossiers/detail/learning.operator.md#8-current-native-implementation) and the module-specific fault cases in the [module-specific implementation design](../../../qualification/module-execution-dossiers/detail/learning.operator.md). A source library or fixture cannot stand in for an unimplemented durable recovery or external reconciler.

[Shared failure, recovery and rollback requirements](../README.md#shared-failure-and-recovery) remain mandatory.

## 9. Security, privacy and threat controls

Owned threat entries:

- `Bellman_error_amplification`
- `off_policy_residual_blowup`
- `replay_contamination`

The posture is least authority, bounded input, typed contracts, digest binding and independent evidence. Sensitive values are redacted or represented by digests at evidence boundaries. Credentials never enter general logs, learning datasets, prompt factors or cross-module receipts. Authority is operation-bound, final-payload-bound, short-lived and revocation-aware.

Negative tests cover denied capabilities, cross-owner writes, stale or revoked grants, replay with payload drift, unknown fields, oversize input, scope escape, untrusted instruction escalation and secret/provider leakage. Security review is mandatory for new effect boundaries, persistence, network, model invocation or authority semantics.

## 10. Performance, capacity and hot-path policy

The [module-specific implementation design](../../../qualification/module-execution-dossiers/detail/learning.operator.md) specifies this module's algorithm, pilot ceilings and capacity fixtures. Those target ceilings are not measurements and must not be reported as enforcement of an unimplemented API. Current native limits belong to [codex-rs/hepta-bellman-operator/src/lib.rs](../../../codex-rs/hepta-bellman-operator/src/lib.rs) and the linked implementation components.

[Shared performance and capacity requirements](../README.md#shared-performance-and-capacity) define the measurement/overload obligations for a selected host.

## 11. Observability and operations

Offline/reference learning library. Qualification training first verifies a self-describing `DatasetSnapshotReceiptV3` and exact source-record evidence set, then fits through opaque verified inputs. Applicability and regularity qualification reuse the ledger-owned signed-evidence verifier with generator/evaluator role separation. Bind immutable dataset/sensor profiles and emit candidates through the artifact owner. Distinguish the deterministic reference, simplest-sufficient learner and action-conditioned world model; synthetic trajectories cannot supply independent production outcome evidence. A real Agentd `PinnedCognitiveRanker` consumes an externally selected pinned tabular artifact at the cognitive read boundary, but the default training/evaluation/selection loop remains uncomposed.

Current operating and state-format references:

- [codex-rs/hepta-bellman-operator/NATIVE_MAPPING.md](../../../codex-rs/hepta-bellman-operator/NATIVE_MAPPING.md).

[Shared observability and operations requirements](../README.md#shared-observability-and-operations) specify safe events and alert classes; concrete deployment thresholds require the selected host profile.

## 12. Verification and qualification

Current focused test sources (source references, not pass receipts):

- `codex-rs/hepta-bellman-operator/src/learned_statistics_native_tests.rs` covers actual native statistics, original sample limits, exact unrounded bounds, atomic refusal and typed reply checks. The complete existing Bellman crate suite must also run in default and native modes.
- `hia/tests/test_tabular_statistics_abi.py` uses `hia/tests/tabular_statistics_original.py` and the frozen original `learned.rs` fixture for the full original Rust differential and bounded ABI contract. These are source obligations; the candidate requires fresh exact-source execution evidence.
- [codex-rs/hepta-bellman-operator/src/learned_tests.rs](../../../codex-rs/hepta-bellman-operator/src/learned_tests.rs); named cases include `op_05_tabular_operator_fits_complete_grid_deterministically` and `op_05_default_fit_rejects_relabelled_duplicate_evidence`.
- [codex-rs/hepta-bellman-operator/src/world_model_tests.rs](../../../codex-rs/hepta-bellman-operator/src/world_model_tests.rs); named case: `op_04_world_model_rejects_relabelled_duplicate_evidence`.
- [codex-rs/hepta-bellman-operator/src/authenticated_tests.rs](../../../codex-rs/hepta-bellman-operator/src/authenticated_tests.rs); signed evaluator and controller-separation cases.
- [codex-rs/hepta-bellman-operator/src/dataset_bound_tests.rs](../../../codex-rs/hepta-bellman-operator/src/dataset_bound_tests.rs); exact frozen-dataset binding cases.
- [codex-rs/hepta-bellman-operator/src/loaded_tests.rs](../../../codex-rs/hepta-bellman-operator/src/loaded_tests.rs); independent pin, corruption and separate-process reload/rollback cases.
- [codex-rs/hepta-bellman-operator/src/lib_tests.rs](../../../codex-rs/hepta-bellman-operator/src/lib_tests.rs); named case: `deterministic_and_canonical`.

In `codex-rs`, run `just test -p codex-hepta-bellman-operator`. The command is a test invocation, not a stored result. Inspect the exact-candidate output for passes, failures and skips. The [module-specific implementation design](../../../qualification/module-execution-dossiers/detail/learning.operator.md) separately labels target acceptance designs.

[Shared verification and qualification requirements](../README.md#shared-verification-and-qualification) retain the source/merge, failure, compilation and independent-evidence obligations.

## 13. Implementation sequence and work packages

Applicable work packages:

- `HBO-0-BELLMAN-OPERATOR-CONTRACTS`
- `HBO-1-OPERATOR-SENSOR-CORE`
- `HBO-2-BELLMAN-OPERATOR-SHADOW`
- `BIO-2-REPLAY-CONSOLIDATION`
- `BIO-3-WORLD-MODEL-PREDICTION-ERROR`

The bootstrap package is `HBO-0-BELLMAN-OPERATOR-CONTRACTS`. Development, activation and evidence predecessor graphs are distinct and all are enforced. Contract-first work may run in parallel only with non-overlapping write paths and frozen semantics. Each PR records its bounded contracts, domains, denied authorities, resources, rollback and stop conditions. A coordinator-issued envelope is required only at the coordination boundary that consumes it; it is not additional permission for ordinary authorized repository work.

Source implementation completes only when the declared target root exists, public surfaces match registries, tests pass and exact-head plus merge-candidate evidence is current. Later planned packages may remain without invalidating documentation closure.

## 14. Activation, compatibility and retirement

Activation composes a named product caller through registered ports and verifies authority, configuration, resource and failure behavior. Shadow and qualification callers are not production callers. Source-complete modules remain inactive until activation predecessors and evidence gates pass.

Compatibility adapters are temporary. Retirement requires all named callers migrated, no old-path use, oracle parity where required, rehearsed rollback and independent acceptance. Retirement preserves historical evidence and durable-record interpretability.

## 15. Definition of module completion

Documentation completion requires this guide, exact registry references and closed-world validation. Source completion requires code in the declared root and candidate tests. Composition requires a named caller. Qualification requires current exact-candidate evidence. Acceptance, selection, promotion and release are separate externally governed states.

For `learning.operator`, this document grants no runtime, production, model, provider, tool, network, filesystem, secret, Matrix, fleet, acceptance, promotion or release authority.

### Work-package execution envelopes

#### `HBO-0-BELLMAN-OPERATOR-CONTRACTS`

- State: `planned`; priority: `2`; parallel class: `contract_first_parallel`.
- Owner/deputy: `learning-platform` / `qualification-plane`.
- Allowed write paths:
- `codex-rs/hepta-bellman-operator/**`
- `codex-rs/hepta-types/**`
- Development predecessors:
- `NDU-0-PREFERENCE-UTILITY-CONTRACTS`
- `OBJ-0-OBJECTIVE-CONTRACTS`
- `LRN-0-CAUSAL-LEARNING-CONTRACTS`
- `PIM-0-PROMPT-INTERVENTION-CONTRACTS`
- Activation predecessors:
- `NDU-0-PREFERENCE-UTILITY-CONTRACTS`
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

#### `HBO-1-OPERATOR-SENSOR-CORE`

- State: `source_implemented`; priority: `2`; parallel class: `contract_coordinated`.
- Owner/deputy: `learning-platform` / `durability-kernel`.
- Allowed write paths:
- `codex-rs/hepta-learning-artifacts/**`
- `codex-rs/hepta-bellman-operator/**`
- Development predecessors:
- `HBO-0-BELLMAN-OPERATOR-CONTRACTS`
- `LRN-1-DURABLE-EPISODE-LEDGER`
- `ART-1-LEARNING-ARTIFACT-REGISTRY`
- Activation predecessors:
- `HBO-0-BELLMAN-OPERATOR-CONTRACTS`
- `ART-1-LEARNING-ARTIFACT-REGISTRY`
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

#### `HBO-2-BELLMAN-OPERATOR-SHADOW`

- State: `planned`; priority: `2`; parallel class: `contract_coordinated`.
- Owner/deputy: `learning-platform` / `qualification-plane`.
- Allowed write paths:
- `codex-rs/hepta-bellman-operator/**`
- Development predecessors:
- `HBO-1-OPERATOR-SENSOR-CORE`
- `NDU-1-DETERMINISTIC-UTILITY-BASELINE`
- `HBO-0-BELLMAN-OPERATOR-CONTRACTS`
- Activation predecessors:
- `HBO-1-OPERATOR-SENSOR-CORE`
- `NDU-1-DETERMINISTIC-UTILITY-BASELINE`
- `HBO-0-BELLMAN-OPERATOR-CONTRACTS`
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

#### `BIO-2-REPLAY-CONSOLIDATION`

- State: `planned`; priority: `3`; parallel class: `contract_coordinated`.
- Owner/deputy: `learning-platform` / `qualification-plane`.
- Allowed write paths:
- `codex-rs/hepta-bellman-operator/**`
- `qa/learning/replay/**`
- Development predecessors:
- `BIO-1-ELIGIBILITY-HOMEOSTASIS`
- `LONG-2-RETENTION-FORGETTING`
- `HBO-2-BELLMAN-OPERATOR-SHADOW`
- `HBO-0-BELLMAN-OPERATOR-CONTRACTS`
- `HBO-1-OPERATOR-SENSOR-CORE`
- Activation predecessors:
- `BIO-1-ELIGIBILITY-HOMEOSTASIS`
- `LONG-2-RETENTION-FORGETTING`
- `HBO-2-BELLMAN-OPERATOR-SHADOW`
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
- `verified_episode_replay`
- `fast_slow_memory_separation`
- `replay_ablation`
- `deletion_eligibility`
- Stop conditions:
- `authority_violation`
- `base_drift`
- `claim_evidence_mismatch`
- `cross_owner_write`
- `unbounded_resource_or_retry`

#### `BIO-3-WORLD-MODEL-PREDICTION-ERROR`

- State: `planned`; priority: `3`; parallel class: `contract_coordinated`.
- Owner/deputy: `learning-platform` / `qualification-plane`.
- Allowed write paths:
- `codex-rs/hepta-bellman-operator/**`
- `qa/learning/world-model/**`
- Development predecessors:
- `BIO-2-REPLAY-CONSOLIDATION`
- `HBO-2-BELLMAN-OPERATOR-SHADOW`
- `HBO-0-BELLMAN-OPERATOR-CONTRACTS`
- `HBO-1-OPERATOR-SENSOR-CORE`
- Activation predecessors:
- `BIO-2-REPLAY-CONSOLIDATION`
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
- `state_action_prediction`
- `reward_and_risk_prediction`
- `prediction_error_modulation`
- `dreamed_and_real_trajectory_separation`
- Stop conditions:
- `authority_violation`
- `base_drift`
- `claim_evidence_mismatch`
- `cross_owner_write`
- `unbounded_resource_or_retry`

<!-- BEGIN GENERATED EXACT REGISTRY PROJECTION -->
### Exact closed-world registry projection

This generated projection binds `learning.operator` to the current canonical contract, protocol, data, delivery and threat registries. The registries remain authoritative; this block is a digest-checked documentation projection.

**Produced contracts:**
- `BellmanOperatorArtifactV1`

**Consumed contracts:**
- `CandidateSetCompletenessReceiptV1`
- `CreditAssignmentReceiptV1`
- `DatasetSnapshotV1`
- `DomainRead::learning_artifact_registryV1`
- `DomainRead::learning_credit_ledgerV1`
- `DomainRead::learning_episode_ledgerV1`
- `DomainRead::learning_unlearning_lineageV1`
- `DomainRead::operator_sensor_core_registryV1`
- `DomainRead::qualification_evidenceV1`
- `GoldenFixtureManifestV1`
- `LearningDecisionV1`
- `LearningEpisodeV1`
- `ModulePort::kernel.evidence::learning.operator`
- `ModulePort::learning.artifacts::learning.operator`
- `ModulePort::learning.ledger::learning.operator`
- `ModulePort::platform.types::learning.operator`
- `OperatorApplicabilityCertificateV1`
- `OperatorSensorCoreManifestV1`
- `OutcomeReceiptV1`
- `OutcomeWatermarkV1`
- `RandomStreamManifestV1`
- `RegularityProfileV1`
- `SupportAuditReceiptV1`

**Typed protocols:**
- `CandidateSetCompletenessReceiptV1`
- `CreditAssignmentReceiptV1`
- `DatasetSnapshotV1`
- `GoldenFixtureManifestV1`
- `LearningDecisionV1`
- `LearningEpisodeV1`
- `OperatorApplicabilityCertificateV1`
- `OperatorSensorCoreManifestV1`
- `OutcomeReceiptV1`
- `OutcomeWatermarkV1`
- `RandomStreamManifestV1`
- `RegularityProfileV1`
- `SupportAuditReceiptV1`

**Owned data domains:**
- None.

**Read data domains:**
- `candidate_set_completeness_receipt_v1`
- `golden_fixture_manifest_v1`
- `learning_artifact_registry`
- `learning_credit_ledger`
- `learning_episode_ledger`
- `learning_unlearning_lineage`
- `operator_applicability_certificate_v1`
- `operator_sensor_core_manifest_v1`
- `operator_sensor_core_registry`
- `outcome_watermark_v1`
- `qualification_evidence`
- `random_stream_manifest_v1`
- `regularity_profile_v1`
- `support_audit_receipt_v1`

**Work packages:**
- `BIO-2-REPLAY-CONSOLIDATION`
- `BIO-3-WORLD-MODEL-PREDICTION-ERROR`
- `HBO-0-BELLMAN-OPERATOR-CONTRACTS`
- `HBO-1-OPERATOR-SENSOR-CORE`
- `HBO-2-BELLMAN-OPERATOR-SHADOW`

**Owned threats:**
- `Bellman_error_amplification`
- `off_policy_residual_blowup`
- `replay_contamination`

<!-- END GENERATED EXACT REGISTRY PROJECTION -->

## 16. V8.2 pre-coding implementation-readiness overlay

The canonical readiness overlay binds `learning.operator` to primary lane `LANE-E-LEARNING`. The following implementation-level specifications are mandatory alongside Sections 1–15:

- [`RDY-SRC`](../../readiness/SOURCE_BASELINE_AND_BRANCH_POLICY.md)
- [`RDY-PAR`](../../readiness/PARALLEL_DEVELOPMENT.md)
- [`RDY-LRN`](../../readiness/LEARNING_EVALUATION_EXECUTION.md)

Owned readiness protocols:

- None.

Consumed readiness protocols:

- None.

Ordinary authorized coding identifies the Git baseline, relevant contracts, owned paths, mandatory fixtures, deterministic fallback and rollback. A runtime coordinator admitting an envelope still verifies its current `CanonicalSourceReceiptV1`, frozen contract/readiness digest, expiry and zero authority delta; manually issuing an envelope is not a separate permission gate for ordinary repository work. This overlay does not change activation, acceptance, selection, promotion or release.

## 17. Source implementation receipt

The bootstrap source-location obligation for `learning.operator` is implemented by work package `HBO-0-BELLMAN-OPERATOR-CONTRACTS` in:

- `codex-rs/hepta-bellman-operator`

The source candidate is checked by `.github/workflows/hepta-consolidated-source.yml`, including closed-world inventory, package tests, all-target compilation, strict Clippy and clean tracked state. This receipt is source implementation evidence only. It grants no runtime, production-writer, model-provider, external-effect, independent-acceptance, selection, promotion, merge or release authority.

## 18. Opt-in loaded-grid lookup

The existing `LoadedTabularOperatorV1::from_pinned_payload` still verifies the
payload pin, generation, training identities and full original rectangular-grid
validator. Under `hia-native`, it then serializes only the admitted sensor row
heads and first action row into an immutable shared index. The original cells
remain the authority for values, evidence digests and prediction metadata.
The 64 MiB payload, 262,144 cells, 4,096 sensors, 128 actions and 128-byte
StableId limits remain unchanged.

`predict` and the bounded `predict_batch` lend that index to
`hia/tabular_grid_lookup.hepta`. HIA performs the complete sensor/action search
and row-major index calculation. The typed bridge in
`src/loaded_grid_lookup_native.rs` validates the reply extent, ordinals, outcome
fields and matching original cell identities. Missing keys remain
`UnsupportedCell`; malformed native results and transport errors remain
`NativeBoundary`. The native path does not invoke Rust search as a fallback.
The default feature retains the original Rust comparator and search.

A transport window contains at most 512 actions. The actual Agentd rank owner
retains its separate 1,024-candidate limit, CURRENT fencing, original error order
and stable signed-Q32 ordering. Later encoding or record errors cannot replace
an earlier unsupported cell. Successful predictions retain complete original
metadata and denied authority. No storage or single-writer boundary changes.

`hia/tests/test_tabular_grid_lookup_abi.py` is the public current-locked gate.
It validates the full current native build before and after use and executes
both original Rust reference optimizations with full buffer/error checks.
`loaded_grid_lookup_native_tests.rs` covers the typed malformed-result and
transport boundary. `cognitive_rank_grid_owner_tests.rs` exercises the actual
CURRENT-fenced owner, two transport windows, stable ties, unsupported-cell
abstention and over-budget rejection. The original complete Bellman and Agentd
default/native packages and physical Objective-to-learning consumers remain
required. Isolated arithmetic or projection receipts do not qualify this tree,
and the retained complete-owner slowdown remains an open performance issue.
