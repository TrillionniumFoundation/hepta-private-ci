# neuron.runtime technical development guide

**Plan:** `HEPTA-GLOBAL-MODULAR-DEVELOPMENT-PLAN` v8.0.0

**Module:** `neuron.runtime`

**Owner:** `learning-platform`

**Deputy:** `inference-platform`

**Lifecycle:** `target`

**Source status:** `existing_bound`

**Bootstrap work package:** `BIO-0-NEURON-INTUITION-CONTRACTS`

This stable document is the implementation guide for `neuron.runtime`. Normative identity, ownership, contract, data-authority and delivery facts remain in the canonical JSON registries. This guide explains how those facts are implemented and operated. Documentation readiness is not source implementation, activation, operator acceptance, promotion or release.

## 1. Identity, mission and ownership

Provide the bounded temporal substrate for trainable DecisionCells: adaptive signals, eligibility traces and checkpoints, with backend-neutral model/parameter identity and no fact or effect authority. The Laya-backed integration is a target; current native behavior is identified separately below.

The primary owner `learning-platform` controls changes inside the declared target roots and is accountable for correctness, backward compatibility, test evidence and rollback. The deputy `inference-platform` independently reviews public contracts, authority checks, persistence, migrations, concurrency, resource limits and activation behavior. A work package may narrow this scope but may not widen it. Cross-owner changes require an explicit co-owner or a separate integration package.

Plane `domain`, kind `adaptive_signal_runtime`, state model `stateful_projection` and architecture role `functional_substrate` define placement. The module may optimize locally, but cannot claim global optimality or absorb another module's durable facts.

## 2. Source binding and implementation status

Declared exclusive target roots:

- `codex-rs/hepta-neuron`

Existing declared roots at this exact source snapshot:

- `codex-rs/hepta-neuron`

Non-authoritative implementation evidence roots:

None.

Declared roots not yet present:

None.

`existing_bound` is a source-location fact. The declared roots above are materialized in the bounded V8 source candidate and are covered by the dedicated closed-world inventory, focused tests, all-target compilation, strict lint and exact-head qualification. This status does not activate `neuron.runtime`, create a production caller, grant runtime or effect authority, issue independent acceptance, select or promote a candidate, or authorize release. Any later source move updates `MODULES.json`, `SOURCE_BINDINGS.json` and this guide in one candidate.

## 3. Boundary, responsibilities and non-goals

Direct dependencies:

- `platform.types`
- `cognitive.read`
- `inference.control`
- `learning.artifacts`

Authoritative write domains:

- `neuron_state_checkpoint`
- `eligibility_trace_checkpoint`

Explicitly denied capabilities:

- `fact_authority`
- `physical_effect`
- `runtime_model_install`

The module accepts only registered, bounded, versioned inputs. It rejects unknown critical fields and treats missing authority, stale revisions, scope mismatch and digest mismatch as hard failures. It never directly writes another owner's store. Cross-owner mutation follows local transaction, durable intent, outbox, destination deduplication, acknowledgement and fenced reconciliation.

Non-goals include becoming a general state store, bypassing the Codex execution spine, interpreting model prose as authority, minting an authority consumed by the same component, or converting qualification evidence into deployment authority. A façade may sequence modules but may not own their facts.

## 4. Internal architecture and component decomposition

The bounded components are:

- `frozen encoder adapter`
- `bounded recurrent state`
- `eligibility trace`
- `calibration and checkpoint layer`

Ingress validates identity, version, size, scope and revision before domain logic. The deterministic core receives typed values and is testable without network, filesystem or process-global state unless the module owns that boundary. State-bearing components use one transaction boundary per logical mutation. Publication occurs only after invariants and lineage checks pass.

Adapters translate one registered contract, verify final payload and grant immediately before the boundary, invoke one downstream capability, and map the observed terminal outcome. Queue acceptance or handler completion is never inferred as external success. Component interfaces support deterministic fixtures and fault injection.

Configuration is immutable for one process generation. Changes affecting authority, schema, compatibility, model identity, objective semantics or resource policy create a new revision or generation. Hidden mutable singletons, unbounded queues and implicit store fallback are prohibited.

### Multiscale DecisionCell integration target

Host scoped DecisionCell state, effective parameter identity and typed prediction signals using existing checkpoint CAS. Keep cells as organ-local instances, not new subjects or processes; delegate real model execution to inference.control. Support base/organ/cell bundle compatibility, state transformation and no-data/no-update.

Circuit calls bind activation/round and causal input identity. Preserve cell-owned checkpoint CAS and return exact receipts for run-owner handoff; restoring a committed route must not re-infer its historical choice. See the
[Neural Circuit execution contract](../automation.taskflow/TECHNICAL.md#41-neural-circuit-target-and-legacy-boundary).

Required targeted tests: zero-delta equivalence, wrong-base rejection, isolated cell state, expired work and restart/CAS.

The shared contract and record design are in
[DecisionCell mechanics](../../learning/NEURAL_BIOMIMICRY_SPEC.md);
[organ composition](../../cns/TECHNICAL.md) defines the stable outer boundary.
This target does not change the current native implementation, source status or
product/activation evidence recorded below. No existing wire version is redefined.

### Capacity, depth and learning evidence target

Declare backend/domain/encoding, local parameter freedom and representation/action separation. Measure real Cell depth independently of internal tensor depth. Fixed tokenizer, rank and precision do not certify universal approximation; enforce explicit state/message budgets and compatibility.

Detailed conditions are in [Cell expressivity](../../learning/NEURAL_BIOMIMICRY_SPEC.md)
and [learning experiments](../../learning/CAUSAL_LONGITUDINAL_SPEC.md). This is a
planned integration requirement, not a change to source or product status.

## 5. Contracts, ports and compatibility

Produced contracts:

- `DomainRead::eligibility_trace_checkpointV1`
- `DomainRead::neuron_state_checkpointV1`
- `LocalModelRuntimeReceiptV1`
- `ModulePort::neuron.runtime::intelligence.control`
- `ModulePort::neuron.runtime::intuition.policy`
- `NeuronSignalReceiptV1`

Consumed contracts:

- `DomainRead::inference_receiptV1`
- `DomainRead::inference_requestV1`
- `DomainRead::inference_reservationV1`
- `DomainRead::learning_artifact_registryV1`
- `DomainRead::operator_sensor_core_registryV1`
- `ModulePort::cognitive.read::neuron.runtime`
- `ModulePort::inference.control::neuron.runtime`
- `ModulePort::learning.artifacts::neuron.runtime`
- `ModulePort::platform.types::neuron.runtime`
- `RunStartSnapshotV1`

Critical protocol schemas:

- `LocalModelRuntimeReceiptV1`
- `NeuronSignalReceiptV1`
- `RunStartSnapshotV1`

Every producer validates output before publication and binds semantic fields into the declared digest scope. Every consumer validates version, bounds, producer identity, scope and digest before use. Compatibility is additive only where registered; unknown critical fields are rejected. Contract identifiers, meaning and authority interpretation cannot change in place.

Rust types and canonical JSON represent identical semantics. Tests cover round trips, maximum bounds, missing fields, unknown fields, invalid enums, canonical ordering and digest stability. Error mapping preserves rejected, unavailable, timed out, indeterminate, quarantined and terminally failed outcomes.

## 6. Data authority, persistence and migrations

Owned authoritative or rebuildable domains:

- `eligibility_trace_checkpoint`
- `neuron_state_checkpoint`

Read-only data dependencies:

- `inference_receipt`
- `inference_request`
- `inference_reservation`
- `learning_artifact_registry`
- `operator_sensor_core_registry`

For every owned domain, this module is the only authoritative writer. Mutations are revision- or generation-bound, idempotent for identical semantics and conflicting for a reused identity with different content. Records bind source identity, schema revision, logical sequence and lineage sufficient for correction, deletion and revocation.

Migrations are deterministic and checksum-bound. Store open verifies required schema objects and integrity constraints before reads or writes. Migration failure leaves a recoverable predecessor. Rollback across a schema boundary restores compatible state with the binary.

Projection domains rebuild from declared sources and publish complete generations atomically. Projections never become sources of truth. Retention and deletion preserve lineage and prevent resurrection through indexes, caches, artifacts or backup restore.

## 7. Runtime, concurrency and transaction model

The current owner source is `NeuronRuntime` in [codex-rs/hepta-neuron/src/runtime.rs](../../../codex-rs/hepta-neuron/src/runtime.rs). One tick verifies the canonical owner input, obtains an exact inference-control feature receipt through `InferenceControlModelPort`, computes the deterministic sparse successor, commits the journal before publication, evaluates calibrated/OOD/resource disposition, and advances an independently retained `AnchorWitnessStore`. Journal and witness uncertainty are fail-closed and poison the affected handle instead of fabricating acknowledgement. [codex-rs/hepta-agentd/src/neuron_runtime.rs](../../../codex-rs/hepta-agentd/src/neuron_runtime.rs) now provides the compiled Agentd-owned long-lived source boundary and [codex-rs/hepta-intelligence/src/neuron_runtime.rs](../../../codex-rs/hepta-intelligence/src/neuron_runtime.rs) remains a typed caller. The Agentd daemon startup/run-lifecycle owner is still composed on the separate `runtime.agentd` convergence line; source presence here is not daemon activation or product-execution evidence.

[Shared concurrency and transaction requirements](../README.md#shared-concurrency-and-transactions) apply at the corresponding owner boundary.

## 8. Failure semantics, recovery and rollback

Use the error/recovery path linked by the [current native implementation](../../../qualification/module-execution-dossiers/detail/neuron.runtime.md#8-current-native-implementation) and the module-specific fault cases in the [module-specific implementation design](../../../qualification/module-execution-dossiers/detail/neuron.runtime.md). A source library or fixture cannot stand in for an unimplemented durable recovery or external reconciler.

[Shared failure, recovery and rollback requirements](../README.md#shared-failure-and-recovery) remain mandatory.

## 9. Security, privacy and threat controls

Owned threat entries:

- `local_model_identity_drift`
- `model_tokenizer_mismatch`
- `neuron_state_collapse`
- `neuron_state_explosion`

The posture is least authority, bounded input, typed contracts, digest binding and independent evidence. Sensitive values are redacted or represented by digests at evidence boundaries. Credentials never enter general logs, learning datasets, prompt factors or cross-module receipts. Authority is operation-bound, final-payload-bound, short-lived and revocation-aware.

Negative tests cover denied capabilities, cross-owner writes, stale or revoked grants, replay with payload drift, unknown fields, oversize input, scope escape, untrusted instruction escalation and secret/provider leakage. Security review is mandatory for new effect boundaries, persistence, network, model invocation or authority semantics.

## 10. Performance, capacity and hot-path policy

The [module-specific implementation design](../../../qualification/module-execution-dossiers/detail/neuron.runtime.md) specifies this module's algorithm, pilot ceilings and capacity fixtures. Those target ceilings are not measurements and must not be reported as enforcement of an unimplemented API. Current native limits belong to [codex-rs/hepta-neuron/src/lib.rs](../../../codex-rs/hepta-neuron/src/lib.rs) and the linked implementation components.

[Shared performance and capacity requirements](../README.md#shared-performance-and-capacity) define the measurement/overload obligations for a selected host.

## 11. Observability and operations

The native sparse tick remains a pure mechanism, while `NeuronRuntime` is the V1 durable owner composition boundary. The selected model tuple is accepted only through the registered inference-control feature receipt and binds model manifest, weights, tokenizer, preprocessor, quantization, runtime and device identity. `SparseJournal` and `FileAnchorWitnessStore` are separate synced stores; journal commit precedes witness publication and reopen reconciles committed-but-unacknowledged suffixes. A digest-only encoder claim is still not evidence of model execution. Strict canonical JSON adapters now cover the registered runtime-config, tick-input, tick-receipt, signal-receipt and checkpoint surfaces; canonical checkpoints are derived only from committed owner state. The durable V1 Q24 profile remains single-population/same-width for replay compatibility. [codex-rs/hepta-neuron/src/population_v2.rs](../../../codex-rs/hepta-neuron/src/population_v2.rs) implements the separately versioned pure V2 mechanism with distinct temporal/activation dimensions, explicit temporal-to-activation projection and population-first then global competition. V2 durable journal/owner activation remains a separate compatibility migration.

Current operating and state-format references:

- [codex-rs/hepta-neuron/EXECUTION.md](../../../codex-rs/hepta-neuron/EXECUTION.md).
- [codex-rs/hepta-neuron/JOURNAL.md](../../../codex-rs/hepta-neuron/JOURNAL.md).
- [codex-rs/hepta-neuron/RECOVERY_ANCHOR.md](../../../codex-rs/hepta-neuron/RECOVERY_ANCHOR.md).

[Shared observability and operations requirements](../README.md#shared-observability-and-operations) specify safe events and alert classes; concrete deployment thresholds require the selected host profile.

## 12. Verification and qualification

Current focused test sources (source references, not pass receipts):

- [codex-rs/hepta-neuron/src/runtime_tests.rs](../../../codex-rs/hepta-neuron/src/runtime_tests.rs) — canonical owner composition, calibration/OOD/resource fail-closed behavior and acknowledgement reconciliation.
- [codex-rs/hepta-neuron/src/protocol_tests.rs](../../../codex-rs/hepta-neuron/src/protocol_tests.rs) — registered canonical JSON runtime/tick/signal/checkpoint projections, owner-derived checkpoint publication and unknown-critical-field rejection.
- [codex-rs/hepta-neuron/src/population_v2_tests.rs](../../../codex-rs/hepta-neuron/src/population_v2_tests.rs) — distinct `d_h`/`d_z`, complete population partition, per-population-first/global competition and deterministic successor semantics.
- [codex-rs/hepta-neuron/src/inference_control_tests.rs](../../../codex-rs/hepta-neuron/src/inference_control_tests.rs) — exact inference-control feature-receipt binding and model tuple drift rejection.
- [codex-rs/hepta-neuron/src/journal_anchor_tests.rs](../../../codex-rs/hepta-neuron/src/journal_anchor_tests.rs) and [journal_segment_tests.rs](../../../codex-rs/hepta-neuron/src/journal_segment_tests.rs) — anchored reopen, rollback detection and bounded segment continuation.
- [codex-rs/hepta-neuron/src/witness_tests.rs](../../../codex-rs/hepta-neuron/src/witness_tests.rs) — independent durable acknowledgement witness.
- [codex-rs/hepta-neuron/src/plasticity_tests.rs](../../../codex-rs/hepta-neuron/src/plasticity_tests.rs) — committed eligibility history, independent modulator, explicit parameter-group mapping and bounded next-snapshot sufficient statistics.
- [codex-rs/hepta-neuron/src/deletion_tests.rs](../../../codex-rs/hepta-neuron/src/deletion_tests.rs) — fail-closed successor-generation deletion rebuild without state reuse.
- [codex-rs/hepta-neuron/src/qualification_tests.rs](../../../codex-rs/hepta-neuron/src/qualification_tests.rs) — resource aggregation and deterministic ablation transforms; these tests do not manufacture future-window evidence.

In `codex-rs`, run `just test -p codex-hepta-neuron`. The command is a test invocation, not a stored result. Inspect the exact-candidate output for passes, failures and skips. The [module-specific implementation design](../../../qualification/module-execution-dossiers/detail/neuron.runtime.md) separately labels target acceptance designs.

[Shared verification and qualification requirements](../README.md#shared-verification-and-qualification) retain the source/merge, failure, compilation and independent-evidence obligations.

## 13. Implementation sequence and work packages

Applicable work packages:

- `BIO-0-NEURON-INTUITION-CONTRACTS`
- `NEU-1-LOCAL-MODEL-BAKEOFF`
- `NEU-2-TEMPORAL-SIGNAL-RUNTIME`
- `BIO-1-ELIGIBILITY-HOMEOSTASIS`

The bootstrap package is `BIO-0-NEURON-INTUITION-CONTRACTS`. Development, activation and evidence predecessor graphs are distinct and all are enforced. Contract-first work may run in parallel only with non-overlapping write paths and frozen semantics. Each PR records its bounded contracts, domains, denied authorities, resources, rollback and stop conditions. A coordinator-issued envelope is required only at the coordination boundary that consumes it; it is not additional permission for ordinary authorized repository work.

Source implementation completes only when the declared target root exists, public surfaces match registries, tests pass and exact-head plus merge-candidate evidence is current. Later planned packages may remain without invalidating documentation closure.

## 14. Activation, compatibility and retirement

Activation composes a named product caller through registered ports and verifies authority, configuration, resource and failure behavior. Shadow and qualification callers are not production callers. Source-complete modules remain inactive until activation predecessors and evidence gates pass.

Compatibility adapters are temporary. Retirement requires all named callers migrated, no old-path use, oracle parity where required, rehearsed rollback and independent acceptance. Retirement preserves historical evidence and durable-record interpretability.

## 15. Definition of module completion

Documentation completion requires this guide, exact registry references and closed-world validation. Source completion requires code in the declared root and candidate tests. Composition requires a named caller. Qualification requires current exact-candidate evidence. Acceptance, selection, promotion and release are separate externally governed states.

For `neuron.runtime`, this document grants no runtime, production, model, provider, tool, network, filesystem, secret, Matrix, fleet, acceptance, promotion or release authority.

### Work-package execution envelopes

#### `BIO-0-NEURON-INTUITION-CONTRACTS`

- State: `planned`; priority: `2`; parallel class: `contract_first_parallel`.
- Owner/deputy: `learning-platform` / `inference-platform`.
- Allowed write paths:
- `codex-rs/hepta-neuron/**`
- `codex-rs/hepta-intuition/**`
- `codex-rs/hepta-types/**`
- Development predecessors:
- `NDU-0-PREFERENCE-UTILITY-CONTRACTS`
- `OBJ-0-OBJECTIVE-CONTRACTS`
- `LRN-0-CAUSAL-LEARNING-CONTRACTS`
- `PIM-0-PROMPT-INTERVENTION-CONTRACTS`
- `HBO-0-BELLMAN-OPERATOR-CONTRACTS`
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

#### `NEU-1-LOCAL-MODEL-BAKEOFF`

- State: `planned`; priority: `2`; parallel class: `external_evidence_coordinated`.
- Owner/deputy: `learning-platform` / `inference-platform`.
- Allowed write paths:
- `codex-rs/hepta-neuron/**`
- `codex-rs/hepta-infer-worker-host/**`
- Development predecessors:
- `BIO-0-NEURON-INTUITION-CONTRACTS`
- `INFER-V4-T5`
- `ART-1-LEARNING-ARTIFACT-REGISTRY`
- `INFER-V4-T4`
- Activation predecessors:
- `INFER-V4-T5`
- `ART-1-LEARNING-ARTIFACT-REGISTRY`
- `BIO-0-NEURON-INTUITION-CONTRACTS`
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

#### `NEU-2-TEMPORAL-SIGNAL-RUNTIME`

- State: `planned`; priority: `2`; parallel class: `contract_coordinated`.
- Owner/deputy: `learning-platform` / `inference-platform`.
- Allowed write paths:
- `codex-rs/hepta-neuron/**`
- Development predecessors:
- `NEU-1-LOCAL-MODEL-BAKEOFF`
- `LRN-1-DURABLE-EPISODE-LEDGER`
- `BIO-0-NEURON-INTUITION-CONTRACTS`
- Activation predecessors:
- `NEU-1-LOCAL-MODEL-BAKEOFF`
- `LRN-1-DURABLE-EPISODE-LEDGER`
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

#### `BIO-1-ELIGIBILITY-HOMEOSTASIS`

- State: `planned`; priority: `3`; parallel class: `contract_coordinated`.
- Owner/deputy: `learning-platform` / `inference-platform`.
- Allowed write paths:
- `codex-rs/hepta-neuron/**`
- `qa/learning/biomimicry/**`
- Development predecessors:
- `NEU-2-TEMPORAL-SIGNAL-RUNTIME`
- `C1-PROMPTED-MEMORY-RETRIEVAL-RANK`
- `BIO-0-NEURON-INTUITION-CONTRACTS`
- `NEU-1-LOCAL-MODEL-BAKEOFF`
- Activation predecessors:
- `ART-2-NEXT-SNAPSHOT-RELOAD-ROLLBACK`
- `NEU-2-TEMPORAL-SIGNAL-RUNTIME`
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
- `bounded_eligibility_trace`
- `lateral_inhibition`
- `homeostatic_target`
- `adaptive_threshold`
- `stability_under_replay`
- Stop conditions:
- `authority_violation`
- `base_drift`
- `claim_evidence_mismatch`
- `cross_owner_write`
- `unbounded_resource_or_retry`

<!-- BEGIN GENERATED EXACT REGISTRY PROJECTION -->
### Exact closed-world registry projection

This generated projection binds `neuron.runtime` to the current canonical contract, protocol, data, delivery and threat registries. The registries remain authoritative; this block is a digest-checked documentation projection.

**Produced contracts:**
- `DomainRead::eligibility_trace_checkpointV1`
- `DomainRead::neuron_state_checkpointV1`
- `LocalModelRuntimeReceiptV1`
- `ModulePort::neuron.runtime::intelligence.control`
- `ModulePort::neuron.runtime::intuition.policy`
- `NeuronCheckpointV1`
- `NeuronSignalReceiptV1`

**Consumed contracts:**
- `DomainRead::inference_receiptV1`
- `DomainRead::inference_requestV1`
- `DomainRead::inference_reservationV1`
- `DomainRead::learning_artifact_registryV1`
- `DomainRead::operator_sensor_core_registryV1`
- `GoldenFixtureManifestV1`
- `ModulePort::cognitive.read::neuron.runtime`
- `ModulePort::inference.control::neuron.runtime`
- `ModulePort::learning.artifacts::neuron.runtime`
- `ModulePort::platform.types::neuron.runtime`
- `RandomStreamManifestV1`
- `RunStartSnapshotV1`

**Typed protocols:**
- `GoldenFixtureManifestV1`
- `LocalModelRuntimeReceiptV1`
- `NeuronCheckpointV1`
- `NeuronSignalReceiptV1`
- `RandomStreamManifestV1`
- `RunStartSnapshotV1`

**Owned data domains:**
- `eligibility_trace_checkpoint`
- `neuron_checkpoint_v1`
- `neuron_state_checkpoint`

**Read data domains:**
- `golden_fixture_manifest_v1`
- `inference_receipt`
- `inference_request`
- `inference_reservation`
- `learning_artifact_registry`
- `operator_sensor_core_registry`
- `random_stream_manifest_v1`

**Work packages:**
- `BIO-0-NEURON-INTUITION-CONTRACTS`
- `BIO-1-ELIGIBILITY-HOMEOSTASIS`
- `NEU-1-LOCAL-MODEL-BAKEOFF`
- `NEU-2-TEMPORAL-SIGNAL-RUNTIME`

**Owned threats:**
- `local_model_identity_drift`
- `model_tokenizer_mismatch`
- `neuron_state_collapse`
- `neuron_state_explosion`

<!-- END GENERATED EXACT REGISTRY PROJECTION -->

## 16. V8.2 pre-coding implementation-readiness overlay

The canonical readiness overlay binds `neuron.runtime` to primary lane `LANE-F-ADAPTIVE-POLICY`. The following implementation-level specifications are mandatory alongside Sections 1–15:

- [`RDY-SRC`](../../readiness/SOURCE_BASELINE_AND_BRANCH_POLICY.md)
- [`RDY-PAR`](../../readiness/PARALLEL_DEVELOPMENT.md)
- [`RDY-NEU`](../../readiness/NEURON_RUNTIME_EXECUTION.md)

Owned readiness protocols:

- `NeuronRuntimeConfigV1`
- `NeuronTickInputV1`
- `NeuronTickReceiptV1`

Consumed readiness protocols:

- `ParallelLaneEnvelopeV1`

Ordinary authorized coding identifies the Git baseline, relevant contracts, owned paths, mandatory fixtures, deterministic fallback and rollback. A runtime coordinator admitting an envelope still verifies its current `CanonicalSourceReceiptV1`, frozen contract/readiness digest, expiry and zero authority delta; manually issuing an envelope is not a separate permission gate for ordinary repository work. This overlay does not change activation, acceptance, selection, promotion or release.

## 17. Source implementation receipt

The bootstrap source-location obligation for `neuron.runtime` is implemented by work package `BIO-0-NEURON-INTUITION-CONTRACTS` in:

- `codex-rs/hepta-neuron`

The source candidate is checked by `.github/workflows/hepta-consolidated-source.yml`, including closed-world inventory, package tests, all-target compilation, strict Clippy and clean tracked state. This receipt is source implementation evidence only. It grants no runtime, production-writer, model-provider, external-effect, independent-acceptance, selection, promotion, merge or release authority.

## 18. Cell kernels and HIA integration

本节将细胞研究的实施细节纳入既有模块工作包。全局开发依据仍为本指南顶部所链接的规范文档和注册表；跨模块端口及执行权限沿用已有所有者。下文引用的审计和实验记录是证据来源。

日期：2026-12-30。本文是依据当前源码和本轮真实执行制定的下一阶段方案；已完成的工作以 [本轮研究审查](../../../research/cell_system_review_20261230/REVIEW_ZH.md) 和对应执行结果为准。

### 18.1. 两个明确区分的接线对象

最新 main `6d341283` 新增的 **leased_stem** 已有2层×64宽的完整动态消费者、15模式单位增益theta记忆、显式事实槽、HIA binary64仿射状态算术和SQLite研究owner。生产接线优先复用这套较完整的状态/版本路径，把核和状态迁入既有Rust owner；不新增另一套生产权限系统。它的最终回执任务由精确事实槽决定，神经动力学的因果收益仍待实证。

本轮 **IntegratedHX → opposed renewal → raw-theta memory → probability readout** 是另一条明确数值语义的候选路径，已执行streaming、原生memory consumer和完整整数状态。它采用raw gain和111模式；leased stem采用单位DC增益、15模式和binary64状态。二者的renewal方向、时间定义、参数、状态和checkpoint不能混用。本轮Q48实现不能直接替换leased stem的低通记忆。

这两个工程对象共同进入生命周期接口及同预算任务比较，不预先决定最终最佳foundation model。先在当前可真实执行的小规模参数上获得任务收益，再扩大宽度、模式数和实例数。100M/500M/1B参数工件、实际知识、可塑性和完整原生性能分别验收。最新源见 [leased_stem说明](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6d341283fb8c4eda5b147f77b4c8fb09c7e305ef/tools/hcsn/leased_stem_20261230/README_ZH.md)。

profile 至少包含以下不可变字段：

|对象|须固定的内容|当前落点|
|---|---|---|
|结构|输入 schema、width、mode 数及顺序、各profile的renewal/memory/readout方程|研究模型与新的 profile；不能仅用 family/role 名称代替。|
|参数|完整 encoder、renewal、normalization、head 参数身份和共享范围|现有 model state_dict 是实验参数；生产需接现有 artifact/parameter owner。|
|状态|leased stem的b/ready/低通q/事实槽，或IntegratedHX的z/ready/raw q words；版本与形状|两套状态分别定义；新exact Q48 codec只解决后者memory的整数状态。|
|时间|事件顺序、clock domain、内部renewal时间和外部elapsed、reset/timeout语义|leased stem的elapsed=0仍推进renewal；固定实验dt不能代替生产时钟合同。|
|执行|HIA source/Core/image、compiler、平台、合法数值域|本轮native覆盖Q48 scalar memory；最新main另有binary64 affine，两者分别验收。|
|学习|可编辑字段、eligibility 状态、教学输入、预算和候选谱系|复用泛型更新提案；增加实际 learner 和后继消费者。|

重新加载 memory checkpoint 只检查该数值 profile，并不能证明整套模型参数、外部时间或 owner lineage 相同。生产 checkpoint 必须绑定这些完整对象，再进入既有 durable journal。

### 18.2. 保留共同干细胞接口，允许不同内核

共同接口是 `CellDefinitionV1<K>`、typed checkpoint、状态 owner、角色/谱系和更新生命周期。先保留两类可学习模板：

1. **表征/读出模板**：共享编码器加任务或角色读出，可有稳定底层与快速上下文通路。
2. **事件状态模板**：显式时间状态、输入条件化动力学、eligibility 和受限更新位置；HCSN、Temporal V2 与成熟小型序列核分别实例化。

精确事实、操作身份和原始证据另用 MEM 原语保存。它们可以有 HOLD 方向，不应为追求所有状态收缩而衰减或丢失。共同接口不要求参数量、时间尺度、更新算法或每个 cell 的方程相同。

七族、十一个角色、十七种允许绑定先保持。实例数量由任务净收益和全成本决定；先比较共享、独立读出和少量专门化实例，再按可测负迁移拆分。不得把增加 role 标签、复制 checkpoint 或增加 parameter count 直接计作能力提升。

### 18.3. 每族的研究问题与具体开发对象

|族|下一项可证伪研究问题|最小实现与HIA依赖|独立关闭条件|
|---|---|---|---|
|PERC|稳定底层加快速上下文，能否在新来源适应同时保留旧来源？|版本化输入编码、矩阵/RMS/gate/readout；显式区分 forward 与可塑性开关；绑定实际权重。|未见来源/模态/噪声下，同输入同总预算胜过固定 encoder 和成熟小型模型；学习冻结与执行冻结分别消融。|
|MEM|精确事件存储、theta 动态记忆和可学习检索分别提供什么收益？|HOLD/WRITE/RESET、可寻址证据、完整整数 q checkpoint、版本化检索读出；再迁移bank循环与readout。|延迟消费、纠错、撤回、模式重排拒绝、冷恢复和低位状态连续；事实保真与任务收益分别测量。|
|PRED|显式 Δt 与 renewal 是否改善未见时长和部分观测预测？|固定事件方程、系数生成、状态更新、概率读出；只用实际发生的后续 outcome 配对标签。|时间外推、校准、重置/first-passage 和下游决策收益；与 GRU/SSM/MLP 或简单过程强对照，保留未胜出的结果。|
|CTRL|Value/Decision/Planner/Router 的分工能否减少干扰并提高全成本净效用？|合法动作 mask、价值及成本读出、有界展开、候选路由、预算；NDU 研究必须保持其实际数学范围。|真实任务中的价值排序、规划长度、固定/打乱路由对照、拥塞及尾延迟；小状态误差须传播到动作 margin。|
|VERIFY|独立 evaluator 能否可靠区分有效改进与选择噪声？|原始结果读取、固定评分、失败/成本归并、版本身份；复用既有 ledger，采用依据可外部复算。|未参与候选选择的未来结果、完整失败记录及预定统计门；自报预测或自身journal摘要不充当独立 outcome。|
|ACT|新策略在执行、丢ACK和重启后是否保留正确效果？|有类型动作提案、现有最终执行 owner、操作身份、deadline、实际执行回读；HIA先覆盖参数编码与前置检查。|真实执行与冷恢复；已提交操作先按identity观察，禁止在FinalUse已消费后盲目重复效果。|
|LEARN|定向教学/局部编辑是否比同预算固定更新器产生更好后代？|eligibility、教学端口、参数差量、完整next-snapshot；实际调用 `propose_cell_update<K>`，随后独立评价、采用和消费。|冻结/打乱教学、同预算BP/直接解/搜索对照、旧能力保持；改进器本身再进入三代交叉验收。|

通信是各族具体端口，不新增“万能通信细胞”。抑制、竞争和资源调节先落在 CTRL/Router、LEARN 和 VERIFY 的现有责任中；有独立功能与收益证据后再决定是否需要新亚型。

### 18.4. 生产接线的依赖顺序

#### A. 输入、参数和 typed kernel

`codex-rs/hepta-neuron/src/cell_kernel.rs` 的 `CellKernelTickV1` 仍别名到 `SparseTick`，其既有 wire 含义没有修改。具体 HCSN 内核已通过关联 checkpoint 接入泛型 Cell owner；不能再把这部分状态迁移和数值输入全部记为尚未实现。

- **状态内核与恢复**：`hcsn_leased.rs` 已绑定完整 leased 动力学参数、状态和双时间语义；真实 journal/witness owner、一个实际子进程的继续执行以及泛型 `cell_journal_readback.rs` 已有执行证据。W64 固定 Python 全状态参考比较和小型 owner 生命周期测试分别限定其覆盖范围，见 [leased Rust 资格清单](../../../research/cell_system_review_20261230/validation/leased_rust_cont2/MANIFEST.json)。
- **有类型数值输入**：`hcsn_numeric_ingress.rs` 将已注册 numeric32 封套接入原 Cell 的 opaque preparation；未配置匹配 provider 时在 pending 写入和派发前拒绝。6 项新增回归已通过，见 [ingress 资格清单](../../../research/cell_system_review_20261230/validation/numeric_ingress_cont3/MANIFEST.json)。
- **实际 provider 与双模型绑定**：`hcsn_numeric_projected.rs` 和 worker-host 的 `hcsn_numeric_cell_v1.rs` 已接通有界 32×32 Q24 affine、原 Assigned/Unix FinalUse、sole worker claim、双 WAL 与本地 leased HCSN decide/commit。4 项数值测试和5项 bridge 测试首次执行通过，随后 scoped fix/fmt 完成；磁盘不足的首次规范化失败与恢复日志保留在 [provider 资格清单](../../../research/cell_system_review_20261230/validation/numeric_provider_cont3/MANIFEST.json)。

这些是明确范围的库级资格：bridge 使用 W=4、1层的实际模型和测试 issuer/校准；cold reopen 指真实文件关闭后重开，不是该 bridge 已另行完成跨进程部署。恢复已完成 worker 结果时不重复 provider，但 Cell 的本地 HCSN decide/commit 仍可能计算。当前固定读出、单次 provider latency/RSS 与向量 payload 均不证明已学得任务能力、全请求成本或生产服务性能；本轮另行通过的 HIA 三个 signed-Q24 MAC/bias/ties-even 原语尚未装入该 Rust provider。

后续按实际消费者需求补教学端口、跨 kernel 调度和完整学习/采用路径，保留 Sparse/Temporal 的既有语义与格式。checkpoint 继续绑定完整动力学状态、参数、时钟和原始数值格式；后继变换和更宽模型须分别验证，不能借既有资格免除新的兼容性、状态连续性及失败恢复检查。下文 Agentd 普通请求消费者、live split/readiness/route CAS 与完整 HIA 前向仍是独立关闭条件。

#### B. Agentd 实际消费者

将当前只有定义/导出的 `AgentdNeuronOwner` 接入 canonical startup 的持久 population，让普通请求产生真实 tick、读取实际输出并产生独立结果。具体对象仍由现有 runtime/agentd 所有，不新增第二个旁路执行器。

先打通一个完整作用路径：观察 → PERC/MEM/PRED → CTRL → ACT提案 → 既有执行owner → 实际结果 → VERIFY/LEARN → 候选 → 采用 → 后继普通请求。调用身份、参数版本和失败必须可追踪。多族标签的宽度1演示不能代替这条路径。

#### C. 动态分化和迁移

给 `CellSplitExecutionPortsV1` 增加真实 owner adapter；当前只有 MockOwners。复用已实现的 Temporal V2 exact child genesis 和 durable parent fence，补全：

- process generation 与2–64个逻辑 child 的完整manifest绑定。
- 目标恢复成功后的真实readiness，关联kernel、checkpoint、clock与独立witness。
- 真实 ingress route 的持久CAS、观察和重启再入；一个本地路由锁不能代替跨进程提交状态。
- source parent fence、target readiness、route观察的顺序与失败处理；不能把HandoffJournal记录当成实际效果本身。

父代分裂成功和新拓扑稳定性分别验收。精确复制latent到两个子代可能改变下游总输出；需要函数保持变换或明确计入迁移误差。

#### D. HIA完整前向

按实际profile逐项完成系数/矩阵、HX/renewal、bank循环/readout、state codec与完整head。每一步都保存reference、源/Core/image身份和真实调用证据。当前借用buffer路径的required native-refinement不支持时，先补编译器对应能力，或选择已经受支持且保持语义的接口；不得关闭required claim后将emit成功记作执行通过。

先比较端到端质量与完整成本，再决定是否扩宽或扩族。Python系数、ctypes逐标量调用、host循环、F64读出和进程启动均计入当前实现成本；不能仅用机器码核心耗时声称全模型提速。

#### E. 连续学习与递归改进

先完成单代真实 learner→独立评价→采用→后继消费，再执行 [RSI 交叉验收](../../../research/cell_system_review_20261230/RSI_ACCEPTANCE_ZH.md) 的连续三代、两个父代×两个改进器交叉。跨代收益必须来自实际继承的改进器；新增数据、更多搜索预算和人工修补分别控制。功能接通、学习有效和改进器有效依次验收。

### 18.5. 计算资源与停止无效扩展的条件

优先使用 HeptaRuntime 的 Colab/Kaggle 执行适合其资源合同的训练和跨来源任务。早期 desktop 的 job-start index 故障是已保留的历史阻塞；本轮随后已通过真实 HeptaRuntime ROG 完成 Rust/HIA 资格，并有实际 Colab 因果实验执行与回收，不能继续把早期故障写成当前所有计算入口均不可用。工程资格与任务收益分开记录；V3 的完整负结果和后续实验按原始输出保留，不以作业成功或前向次数替代研究验收。

按[已安装 profile 的源码与 help 证据](../../../research/cell_system_review_20261230/validation/compute_readiness_cont3/COLAB_PRIVATE_PROFILE_LIMITS.json)，当前 Colab 私有 CPU600 profile 的 science 上限为 CPU soft/hard 550/560秒、wall 600秒。名称含1560秒的 owned-encoder profile 还包含准备和清理阶段，其 science 仍为600秒，并绑定特定源码及输入，不是任意长时私有科学任务的入口。最新 Kaggle CPU1800 只读 evaluate 对 qiqian、sunfo、tomas 均返回 `HTTP_ERROR`、refresh `401 UNAUTHENTICATED`、`ready=false`；该次探测未 plan、allocate、bind 或 execute 任务。原始记录为 HeptaRuntime job `1a2caba404a-13a23-1f7a` 的[完整只读探测 JSON](../../../research/cell_system_review_20261230/validation/compute_readiness_cont3/KAGGLE_CPU1800.json)；探测完成不表示云资源已分配。

超过当前云 science 预算的协议应使用已授权、明确 CPU/内存/时间上限的 ROG 作业，或在执行前冻结保留全部副本和留出集的分段方案。当前每个入口都重新读取 readiness 和占用，保留鉴权、容量或合同拒绝证据；不更改 owner、权限或 profile 来绕过拒绝。本轮另有170482次 HIA native 调用及134个完整矩阵结果的[整数一致资格](../../../tools/hcsn/numeric_affine_hia_20261230/README_ZH.md)，范围仅是三个数值原语，不是整模型 HIA 或 provider 已加载原生工件。研究进展按方法、实际结果与剩余缺口更新，不用任意40小时计算时长代替验收。

当前主要阻塞是具体 owner/consumer、完整数值链与独立任务收益，增加更多命名细胞不会关闭这些缺口。每次扩展均先说明它改变哪个可测失败模式；若没有额外收益，保留较简单的共享或固定方案及完整负结果。
