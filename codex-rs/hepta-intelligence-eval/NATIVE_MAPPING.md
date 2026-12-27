# `learning.eval` native implementation mapping

This file maps point, sequential, temporal and independent evaluation design to
concrete Rust symbols. Estimation, evidence eligibility and artifact selection
remain separate authorities.

## Existing estimator primitives

| Evaluation operation | Native symbol | Source | Bound |
|---|---|---|---:|
| point IPS/SNIPS/DR and Q32-weight ESS | `estimate_ope` | `src/ope.rs` | `1,000,000` rows |
| conservative cluster intervals | `estimate_cluster_intervals` | `src/ope_confidence.rs` | point-estimator bound |
| finite-horizon history-conditioned PDIS/DR | `estimate_sequential` | `src/sequential.rs` | `4,096` trajectories / `65,536` steps / horizon `128` |
| strict supplied-propensity point estimates | `estimate_ope_strict_support_v3` | `src/ope_strict_support.rs` | original point-estimator bounds |
| strict supplied-propensity cluster intervals | `estimate_cluster_intervals_strict_support_v3` | `src/ope_confidence_strict_support.rs` | original cluster/point bounds |
| strict sequential probability-product support | `estimate_sequential_strict_support_v2` | `src/sequential_strict_support.rs` | original sequential bounds |
| one label-isolated temporal fold | `fit_temporal_fold` | `src/temporal_fold.rs` | `100,000` training or target rows |
| composed temporal holdout | `evaluate_temporal_holdout` | `src/temporal_evaluation.rs` | `16,384` held-out rows |

The stage bounds are intentionally different. The broad point-estimator ceiling
must not be presented as the composed temporal pipeline capacity.

Existing primitives validate deterministic arithmetic, probability support,
outcome watermarks, weight limits, per-depth ESS, lineage separation and exact
plan digests. They deliberately do not authenticate caller-supplied identities,
prove causal exchangeability, select a candidate or establish future-calendar
efficacy.

## Explicit strict numerical profiles

The default point and sequential entry points retain their original V1 evidence
domains. The explicit strict entry points preserve the original Q64 SNIPS
weight/outcome accumulation until the final division. Reported ESS still uses
rounded Q32 weights. A separate fixed Q80 outward calculation certifies ESS
thresholds on exact ratios of the supplied encoded probabilities, and the
strict sequential profile also checks cumulative-ratio caps on their exact
products. Precision-unresolved cases fail closed; some exact boundary cases are
conservatively rejected. This check does not authenticate the actual assignment
law or certify unrounded-real point-estimate accuracy. Original Q32 admission
guards remain in force, so a sequential `WeightLimit` can also describe a
quantized-product rejection at an exact-real boundary.

`ProductEvaluationRunnerV1::evaluate_temporal_comparison_strict_support_v3`
and the current retained input/result owners consume these explicit profiles
through the same current original holdout owner and complete cohort plan.
Historical no-cohort input, result and qualification readers use distinct
`HistoricalProduct*` types and explicit `HistoricalProductNumericProfileV1`.
They preserve original domains and bytes without producing current qualification
or new computation. Default current APIs, historical reads and fresh strict
computations remain separate entry points.

## Added implementation closure

The normative API classification is in
[`PRODUCTION_CONTRACT.md`](PRODUCTION_CONTRACT.md).

| Design operation | Native symbol | Source | Status |
|---|---|---|---|
| freeze complete V2 cross-fold + metric-role plan | `freeze_cross_fold_plan_v2` | `src/metric_roles.rs` | production plan-freeze surface |
| single-host durable holdout owner | `DurableFinalHoldoutJournalV1` | `src/durable_holdout.rs` | implemented; cooperative/single-host only |
| multi-writer fenced holdout owner | `FencedFinalHoldoutOwnerV1` / `FinalHoldoutCasStoreV1` | `src/fenced_holdout.rs` | implemented canonical owner |
| concrete locked-file CAS + anti-rollback recovery | `LockedFileFinalHoldoutCasStoreV1` / `FinalHoldoutCasAnchorV1` / `HoldoutFenceIssuerV1` | `src/fenced_holdout_file.rs`, `src/fenced_holdout.rs` | implemented cross-process backend |
| product preregistration/evaluation/qualification | `freeze_product_evaluation_plan_v1` / `ProductEvaluationRunnerV1` | `src/product_runner.rs` | implemented source product composition |
| durable local product publication | `LockedFileProductEvidenceSinkV1` | `src/product_publication.rs` | bounded, exact-decision idempotency and checkpointed lookup; no receipt-seal recovery or authority |
| same-execution product consumption | `consume_product_qualification_v1` | `src/product_consumption.rs` | exact sealed bundle/current decision; Qualification scope only |
| signed independent verification primitive | `decide_with_signed_evidence_v2` | `src/signed_evaluation.rs` | public signed verifier; product runner and attested-decision consumers use it with different provenance guarantees |
| signed observed-time longitudinal verification primitive | crate-internal `decide_with_signed_longitudinal_evidence_v3` | `src/longitudinal_time.rs` | crate-internal V3; used by product runner and self-evolution selection preparation |
| trusted direct compatibility | `trusted_inprocess::decide_independently{,_v2}` | `src/lib.rs` | feature-gated; not production ingress |
| legacy threshold comparator | `trusted_inprocess::evaluate_legacy_inprocess_v1` | `src/lib.rs` | deprecated trusted-only compatibility |

`freeze_cross_fold_plan_v2` retains the complete V1 lineage and holdout
invariants while also binding preregistered metric roles and margins into the
frozen digest. Two to thirty-two folds are canonicalized and checked for
training/holdout leakage; the final holdout never enters training and is covered
exactly once. Local seals detect mutation but are not credentials.

`DurableFinalHoldoutJournalV1` persists the semantic journal under an
authorized regular file, file lock, synchronous writes and an independently
retained anchor. It is suitable only when the host guarantees one authoritative
namespace and cooperating local writers.

`FencedFinalHoldoutOwnerV1` is the canonical production boundary for contended
ownership. `LockedFileFinalHoldoutCasStoreV1` supplies a concrete locked-file
CAS/replay backend with a separately retained minimum anchor; alternate target
hosts may implement `FinalHoldoutCasStoreV1` with an equivalent linearizable
store. `HoldoutWriterFenceV1` binds owner, monotonic generation and
lease digest. A newer generation takes over only by CAS without rewriting
journal history; a stale owner then conflicts on its next write. An
accepted-or-unknown store commit returns `Indeterminate`, poisons the handle
and requires reload/reconciliation.

`ProductEvaluationRunnerV1::qualify_and_persist` invokes the public signed V2
verifier, which authenticates the generator's frozen-plan
attestation and the evaluator's exact V2 request bytes against host-owned trust,
then verifies principal/key/credential/controller separation before invoking the
bound V2 statistical decision. `decide_with_signed_longitudinal_evidence_v3`
adds an independently signed observer and real observed-time window contract.
Synthetic future IDs cannot satisfy that stronger claim.

The output remains one of:

```text
EligibleForIndependentSelection
Ineligible
InsufficientEvidence
```

Even the first state has `DENY_ALL` authority. A separate selector must consume
it with all other gates. `hepta-intelligence/src/evaluated_shadow.rs` consumes a
sealed `ProductQualificationReceiptV1` and authenticates actual candidate bytes
and generation. Agentd's cross-owner-terminal consumer additionally binds the
current selection, source/publication owners and actual terminal artifact.
Agentd Action compatibility and plasticity instead use signed V2 bundles
without that product receipt. Their signatures and current-use checks do not
establish sealed estimator/holdout/publication provenance. An action/proposal ID
must not be treated as a qualified policy artifact. None of these evaluation
compositions alone authorizes activation, promotion or release.

Configured Agentd `ObjectiveStart` requires the explicit published-product
invocation. Its provider call retains the original bounded worker and RunStart
deadline. The distinct model-qualified Product V2 input binds actual model bytes
and generation separately from the selected action. Neither path removes the
public signed V2 primitive or its compatibility consumers. Production
provider/trust provisioning, persisted seal recovery and FinalUse remain
separate obligations; source integration does not prove deployment.

## Identity, causal and statistical obligations

The default production closure does not trust caller-constructed identity fields. `LearningEvidenceVerifierV1` verifies signed evidence against host-owned current trust before the signed evaluation path accepts generator/evaluator identities. Direct identity-based evaluators are available only behind the explicit `trusted-inprocess-eval` compatibility feature.

Causal identification remains conditional on the frozen plan's assumptions:
consistency, support, correct propensity, appropriate cluster independence and
absence or bounded treatment of confounding. Unsupported assumptions produce
insufficient evidence; an outcome model cannot repair zero support.

Cluster and temporal estimator receipts now carry private integrity seals. `ProductEvaluationRunnerV1` derives each final `MetricGateV1` from the sealed candidate/baseline interval selected by the preregistered product metric-source contract; caller-supplied intervals are not part of this product path. Privacy review, change-point admission and real future-window collection remain external evidence obligations.

## Product integration obligations

A product receipt must name:

1. the scheduler and immutable evaluation plan store;
2. the durable final-holdout-use registry, single-writer fence and
   canonical persistence/reload of frozen-plan and holdout-use receipts;
3. the authenticated dataset, outcome-observer and candidate manifests;
4. the exact fold assignments and nuisance-model runtime;
5. the target host, resource measurements and incomplete/censored counts;
6. future calendar windows and independently identified snapshots;
7. retention, subgroup/privacy and unlearning evidence;
8. the distinct selector, operator and release principals.

A fixture using synthetic future timestamps cannot satisfy the future-calendar
or longitudinal claim.

## Qualification mapping

Focused tests live in:

- `src/lib_tests.rs`;
- `src/ope_tests.rs` and `src/ope_confidence_tests.rs`;
- `src/sequential_tests.rs`;
- `tests/propensity_support.rs`, `tests/snips_precision.rs` and
  `tests/sequential_strict_intermediate_range.rs` for the explicit strict profiles;
- `src/temporal_fold_tests.rs` and `src/temporal_evaluation_tests.rs`;
- `src/closure_tests.rs`;
- `src/durable_holdout_tests.rs`, `src/fenced_holdout_tests.rs` and `src/fenced_holdout_file_tests.rs`;
- `src/product_runner_tests.rs` and `src/longitudinal_time_tests.rs`.

Cross-crate composition is exercised by
`../hepta-shadow-qualification/src/lane_e_closure_tests.rs`. Exact dossier IDs,
test functions and CI jobs are registered in
`../../qualification/lane-e/TEST_TRACEABILITY.json`.

## DecisionCell split mapping

| Boundary | API | Implementation | Obligation |
| --- | --- | --- | --- |
| CellSplit subject/estimand binding | `cell_split_bound_estimand_digest_v1` | `src/cell_split_evaluation.rs` | binds `CellSplitV1::evaluation_subject_digest()` before holdout |
| CellSplit joint observed-bundle adapter | `evaluate_cell_split_long_horizon_v1` / `cell_split_resource_observation_signing_payload_v2` | `src/cell_split_evaluation_observed.rs` | original V2 resource + complete sealed product bundle; evidence only |
| CellSplit standalone-resource adapter | `evaluate_cell_split_long_horizon_with_standalone_resource_v1` | `src/cell_split_evaluation.rs` | existing resource-aware producer and six exact resource support bindings; evidence only |
| CellSplit lifecycle gate | `CellSplitLifecycleJournalV1` | `src/cell_split_lifecycle.rs` | replayable proposal/evaluate/canary/retain/quarantine/retire/rollback boundary |
| CellSplit retained-completion coordinator | `run_cell_split_automation_v1` / `CellSplitAutomationExecutorV1` | `src/cell_split_retained_observation_driver.rs` | original read-only typed phase observations; never dispatch or retry effects |
| CellSplit explicit dispatch coordinator | `run_cell_split_dispatch_automation_v1` / `CellSplitDispatchAutomationExecutorV1` | `src/cell_split_automation_driver.rs` | existing pending/unknown-ACK reconciliation and no-repeat execution contract |
| CellSplit witnessed-reference TaskFlow | `CellSplitTaskFlowJournalOwnerV1` | `src/cell_split_retained_taskflow*.rs` / `src/cell_split_retained_role_ledger.rs` | original 256-byte csl1/csl2 tokens and full witnessed ledger payloads; no cross-store atomicity claim |
| CellSplit evidence-carrier TaskFlow | `CellSplitTaskFlowEvidenceJournalOwnerV1` | `src/cell_split_automation_taskflow.rs` | existing 16 KiB WaitWithEvidence carrier, complete paginated replay and terminal suffix recovery |
| CellSplit resource evidence | `CellSplitResourceReceiptV1` | `src/cell_split_resources.rs` | host-observer-signed cost payload; local simulation rejected by production adapter |

The governed planner is implemented by `cell_split_planner.rs`,
`cell_split_planner_plan.rs` and `cell_split_planner_build.rs`. The
orchestration, durable ledger, TaskFlow writer, paginated reader and token codec
are private implementation modules with explicit exports from
`cell_split_automation.rs`.

`cell_split_lifecycle_tests.rs` retains canary/fence and tamper checks.
`cell_split_ledger_owner_tests.rs` covers real witnessed files and exact
last-record payload retries. `cell_split_taskflow_tests.rs` is registered
under the original automation test module and covers complete role payloads,
same-run pagination, invalid-candidate zero writes and terminal crash recovery.
The original automation tests are independently registered under the retained
observation coordinator. `cell_split_role_ledger_positive_tests.rs` preserves
the complete ordinary SQLite/witnessed-ledger reference round trip and its
preflight rejection boundaries. Additional controls keep an unknown observation
at the same durable predecessor and verify the original V2 evaluator through
the real product producer. Current dispatch/WaitWithEvidence tests keep their
original bodies under the explicitly renamed interfaces.
The operator-acceptance target-host fixture remains a source simulation and
does not establish external target-host or production qualification.

## Explicit historical selection and completed artifact evaluation

| Contract | Public entry | Source | Preserved boundary |
| --- | --- | --- | --- |
| Original qualification-free signed selection | `self_evolution_compatibility_v1::prepare_self_evolution_selection_v1` | `src/self_evolution_compatibility_v1.rs` | original ten inputs, authoritative dataset/ledger, signed longitudinal timing and independent Selector; original V1 payload |
| Original product-bound selection | `self_evolution_compatibility_v1::prepare_self_evolution_product_selection_v1` | `src/self_evolution_compatibility_product.rs` | real sealed qualification and candidate binding; original product-bound V2 payload |
| Current qualified selection | root `prepare_self_evolution_selection_v1` / `prepare_self_evolution_product_selection_v1` | `src/self_evolution_selection.rs`, `src/self_evolution_product_selection.rs` | mandatory sealed qualification; current V2/V3 payloads and retained current-use checks |
| Original selected-candidate citation census | `self_evolution_compatibility_v1::verify_memory_citation_census_v1` | `src/self_evolution_compatibility_citation.rs` | original independent census/audit verification; accepts only this namespace's opaque selected token |
| Completed artifact-bound evaluation | `ProductEvaluationRunnerV1::evaluate_or_readback_artifact_temporal_comparison` / `readback_artifact_temporal_comparison` | `src/artifact_product_replay.rs` | actual artifact bytes, original execution store, evaluator signature, current holdout and temporal-plan checks; no repeated provider release |
| Original threshold classification | `trusted_inprocess::evaluate_legacy_failed_metrics_first_v1` | `src/legacy_threshold_compatibility.rs` | feature-gated historical failed-metrics-first diagnostic and original V1 evidence digest; not production ingress |

Compatibility selection/rollback/census tokens have distinct Rust types from the
root qualified types. There is no implicit conversion, fallback or promotion to
current qualified admission. Existing Agentd qualified consumers keep the root
APIs and current signature versions. Both selection profiles retain `DENY_ALL`;
rollback evidence does not establish compatibility with current durable state,
writer fencing or preservation of successor writes.

The original artifact replay success is represented by authenticated readback
of the completed execution. Its returned holdout disposition is the recorded
`Recorded` value; the provider and attestor remain at one call and the durable
anchors do not advance. The original repeated-release count of two and synthetic
`IdempotentReplay` result are not claimed for this API. The current direct
artifact evaluation entry continues to reject a second release, and pending or
unknown execution acknowledgements never authorize recomputation.
