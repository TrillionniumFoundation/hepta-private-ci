//! Synthetic observations and keys; actual sealed product/selection constructors.
use codex_hepta_intelligence_eval as eval;
use codex_hepta_intelligence_eval::*;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use std::fs::OpenOptions;
use std::io::Write;
use std::path::Path;

use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::ProbabilityQ32;

use eval::ClusterConfidencePlan;
use eval::CrossFoldPartitionV1;
use eval::EvaluationDirectionV1;
use eval::HoldoutWriterFenceV1;
use eval::MetricContractV1;
use eval::OpeAction;
use eval::OpePlan;
use eval::TemporalFoldPlan;

fn id(value: &str) -> StableId {
    match StableId::new(value) {
        Ok(value) => value,
        Err(error) => panic!("invalid id {value}: {error}"),
    }
}

fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

struct Provider {
    manifest: Digest32,
    inputs: Option<TemporalComparisonInputsV1>,
    release_count: usize,
}

impl FinalHoldoutProviderV1 for Provider {
    fn manifest_digest(&mut self) -> Result<Digest32, ProductProviderErrorV1> {
        Ok(self.manifest)
    }

    fn release_after_consumption(
        &mut self,
        receipt: &FinalHoldoutJournalReceiptV1,
    ) -> Result<TemporalComparisonInputsV1, ProductProviderErrorV1> {
        if receipt.sequence == 0 {
            return Err(ProductProviderErrorV1::Rejected);
        }
        self.release_count += 1;
        self.inputs.take().ok_or(ProductProviderErrorV1::Rejected)
    }
}

struct Sink {
    path: std::path::PathBuf,
}
impl ProductQualificationEvidenceSinkV1 for Sink {
    fn persist(
        &mut self,
        execution: Digest32,
        decision: &SignedEvaluationDecisionV1,
    ) -> Result<Digest32, ProductEvidenceSinkErrorV1> {
        let mut bytes = b"qualification.cross-owner.product-evidence.v1".to_vec();
        bytes.extend_from_slice(execution.as_array());
        bytes.extend_from_slice(decision.decision.evidence_digest.as_array());
        bytes.extend_from_slice(decision.authentication_digest.as_array());
        let mut file = OpenOptions::new()
            .create_new(true)
            .write(true)
            .open(&self.path)
            .unwrap_or_else(|error| panic!("new evidence file: {error:?}"));
        file.write_all(&bytes)
            .unwrap_or_else(|error| panic!("write evidence: {error:?}"));
        file.sync_all()
            .unwrap_or_else(|error| panic!("persist evidence: {error:?}"));
        Ok(Digest32::of_bytes(&bytes))
    }
}

struct Fixture {
    cross_fold: CrossFoldPlanV1,
    roles: Vec<MetricRoleContractV2>,
    sources: Vec<ProductMetricSourceContractV1>,
    candidate_plan: TemporalEvaluationPlan,
    baseline_plan: TemporalEvaluationPlan,
    provider: Provider,
}

fn temporal_plan(name: &str, objective: Digest32) -> TemporalEvaluationPlan {
    let mut plan = TemporalEvaluationPlan {
        plan_digest: Digest32::ZERO,
        evaluation_id: id(name),
        objective_digest: objective,
        fold: TemporalFoldPlan {
            plan_digest: digest(&format!("{name}-fold-plan")),
            fold_id: id(&format!("{name}-fold")),
            training_watermark: 10,
            evaluation_start: 20,
            minimum_per_action: 2,
        },
        ope: OpePlan {
            plan_digest: digest(&format!("{name}-ope-plan")),
            outcome_watermark: 100,
            minimum_rows: 2,
            minimum_ess: FixedQ32::ONE,
            maximum_weight: FixedQ32::from_raw(4_i64 << 32),
        },
        confidence: ClusterConfidencePlan {
            plan_digest: digest(&format!("{name}-confidence-plan")),
            assumptions_digest: digest("independent-clusters"),
            family_alpha_ppm: 50_000,
            simultaneous_comparisons: 1,
            minimum_clusters: 2,
        },
    };
    plan.plan_digest = match plan.canonical_digest() {
        Ok(digest) => digest,
        Err(error) => panic!("canonical temporal plan: {error}"),
    };
    plan
}

fn fixture(
    artifact: &codex_hepta_bellman_operator::TabularOperatorArtifactV1,
    dataset: Digest32,
    evaluation_model_digest: Digest32,
) -> Fixture {
    let objective = artifact.objective_digest;
    let manifest = digest("final-holdout");
    let candidate_plan = temporal_plan("candidate-evaluation", objective);
    let baseline_plan = temporal_plan("baseline-evaluation", objective);
    let mut cross_fold = CrossFoldPlanV1 {
        plan_id: id("product-plan"),
        claim_scope: EvaluationClaimScopeV1::SystemLongitudinal,
        candidate_id: artifact.artifact_id.clone(),
        baseline_id: id("baseline"),
        objective_digest: objective,
        dataset_digest: dataset,
        estimand_digest: digest("task-success-estimand"),
        metric_contracts: vec![MetricContractV1 {
            metric_id: id("task-success"),
            direction: EvaluationDirectionV1::Maximize,
            safety_floor: Some(FixedQ32::ZERO),
        }],
        family_alpha_ppm: 50_000,
        simultaneous_comparisons: 1,
        folds: vec![
            CrossFoldPartitionV1 {
                fold_id: id("fold-a"),
                training_principals: vec![id("train-principal-a")],
                training_episodes: vec![id("train-episode-a")],
                training_windows: vec![id("past-a")],
                holdout_principals: vec![id("holdout-principal-a")],
                holdout_episodes: vec![id("holdout-episode-a")],
                holdout_windows: vec![id("final-window")],
                model_digest: evaluation_model_digest,
                predictions_digest: digest("predictions-a"),
            },
            CrossFoldPartitionV1 {
                fold_id: id("fold-b"),
                training_principals: vec![id("train-principal-b")],
                training_episodes: vec![id("train-episode-b")],
                training_windows: vec![id("past-b")],
                holdout_principals: vec![id("holdout-principal-b")],
                holdout_episodes: vec![id("holdout-episode-b")],
                holdout_windows: vec![id("other-window")],
                model_digest: evaluation_model_digest,
                predictions_digest: digest("predictions-b"),
            },
        ],
        final_holdout_window_id: id("final-window"),
        final_holdout_digest: manifest,
    };
    let roles = vec![MetricRoleContractV2 {
        metric_id: id("task-success"),
        role: MetricRoleV2::PrimarySuperiority {
            minimum_improvement: FixedQ32::ZERO,
        },
    }];
    let sources = vec![ProductMetricSourceContractV1 {
        metric_id: id("task-success"),
        source: ProductMetricSourceV1::DoublyRobust,
    }];

    let mut training = Vec::new();
    for action in ["a", "b"] {
        for index in 0..2 {
            training.push(OutcomeTrainingSample {
                decision_id: id(&format!("train-{action}-{index}")),
                principal_lineage: id(&format!("train-principal-{action}-{index}")),
                episode_lineage: id(&format!("train-episode-{action}-{index}")),
                window_id: id(&format!("train-window-{action}-{index}")),
                action_id: id(action),
                outcome: if action == "a" {
                    FixedQ32::ONE
                } else {
                    FixedQ32::ZERO
                },
                observed_at: 5,
                evidence_digest: digest("training-evidence"),
            });
        }
    }

    let mut targets = Vec::new();
    let mut candidate_observations = Vec::new();
    let mut baseline_observations = Vec::new();
    let mut assignments = Vec::new();
    // Deterministic positive control within the temporal evaluator's row cap.
    // Alpha, weight envelope and superiority/safety thresholds stay unchanged;
    // this synthetic policy contrast is not measured learning improvement.
    for index in 0..4_096 {
        let decision = id(&format!("decision-{index}"));
        targets.push(HeldOutTarget {
            decision_id: decision.clone(),
            principal_lineage: id(&format!("principal-{index}")),
            episode_lineage: id(&format!("episode-{index}")),
            window_id: id("final-window"),
            decision_at: 20,
            actions: vec![id("a"), id("b")],
        });
        let make = |candidate: bool| OpeRow {
            decision_id: decision.clone(),
            chosen_action: id(if index % 2 == 0 { "a" } else { "b" }),
            complete_candidates: true,
            actions: vec![
                OpeAction {
                    action_id: id("a"),
                    behavior_probability: match ProbabilityQ32::from_raw(1 << 31) {
                        Ok(value) => value,
                        Err(error) => panic!("behavior probability: {error}"),
                    },
                    evaluation_probability: match ProbabilityQ32::from_raw(if candidate {
                        7 << 29
                    } else {
                        1 << 29
                    }) {
                        Ok(value) => value,
                        Err(error) => panic!("evaluation probability: {error}"),
                    },
                    predicted_outcome: FixedQ32::ZERO,
                },
                OpeAction {
                    action_id: id("b"),
                    behavior_probability: match ProbabilityQ32::from_raw(1 << 31) {
                        Ok(value) => value,
                        Err(error) => panic!("behavior probability: {error}"),
                    },
                    evaluation_probability: match ProbabilityQ32::from_raw(if candidate {
                        1 << 29
                    } else {
                        7 << 29
                    }) {
                        Ok(value) => value,
                        Err(error) => panic!("evaluation probability: {error}"),
                    },
                    predicted_outcome: FixedQ32::ZERO,
                },
            ],
            finalized_outcome: Some(if index % 2 == 0 {
                FixedQ32::ONE
            } else {
                FixedQ32::ZERO
            }),
            outcome_observed_at: 50,
            outcome_evidence: digest("heldout-outcome"),
            outcome_model_evidence: digest("ignored-model"),
        };
        candidate_observations.push(make(true));
        baseline_observations.push(make(false));
        assignments.push(ClusterAssignment {
            decision_id: decision,
            cluster_id: id(&format!("cluster-{index}")),
        });
    }
    let final_fold = &mut cross_fold.folds[0];
    final_fold.training_principals = training
        .iter()
        .map(|row| row.principal_lineage.clone())
        .collect();
    final_fold.training_episodes = training
        .iter()
        .map(|row| row.episode_lineage.clone())
        .collect();
    final_fold.training_windows = training.iter().map(|row| row.window_id.clone()).collect();
    final_fold.holdout_principals = targets
        .iter()
        .map(|row| row.principal_lineage.clone())
        .collect();
    final_fold.holdout_episodes = targets
        .iter()
        .map(|row| row.episode_lineage.clone())
        .collect();
    Fixture {
        cross_fold,
        roles,
        sources,
        candidate_plan,
        baseline_plan,
        provider: Provider {
            manifest,
            inputs: Some(TemporalComparisonInputsV1 {
                training,
                targets,
                candidate_observations,
                baseline_observations,
                assignments,
                snapshot_ids: vec![id("snapshot-1"), id("snapshot-2")],
                future_window_ids: vec![id("final-window"), id("other-window")],
            }),
            release_count: 0,
        },
    }
}

// The product runner estimates only its frozen final-holdout cohort. The second
// observed window is evaluated through a separate real fenced owner; it is not
// silently pooled into the first window's metric or counted as external users.
fn additional_observation(
    root: &Path,
    artifact: &codex_hepta_bellman_operator::TabularOperatorArtifactV1,
    dataset: Digest32,
    evaluation_model_digest: Digest32,
) -> Digest32 {
    let mut data = fixture(artifact, dataset, evaluation_model_digest);
    data.cross_fold.plan_id = id("additional-observation-plan");
    data.cross_fold.final_holdout_window_id = id("other-window");
    data.cross_fold.final_holdout_digest = digest("additional-holdout");
    data.provider.manifest = digest("additional-holdout");
    let inputs = data
        .provider
        .inputs
        .as_mut()
        .unwrap_or_else(|| panic!("unreleased inputs"));
    for target in &mut inputs.targets {
        target.window_id = id("other-window");
        target.decision_id = id(&format!("later-{}", target.decision_id.as_str()));
        target.episode_lineage = id(&format!("later-{}", target.episode_lineage.as_str()));
    }
    for row in inputs
        .candidate_observations
        .iter_mut()
        .chain(&mut inputs.baseline_observations)
    {
        row.decision_id = id(&format!("later-{}", row.decision_id.as_str()));
    }
    for assignment in &mut inputs.assignments {
        assignment.decision_id = id(&format!("later-{}", assignment.decision_id.as_str()));
    }
    inputs.snapshot_ids = vec![id("snapshot-2")];
    inputs.future_window_ids = vec![id("other-window")];
    // Keep this separately frozen final fold aligned with its actual cohort.
    data.cross_fold.folds[0].holdout_windows = vec![id("other-window")];
    data.cross_fold.folds[0].holdout_episodes = inputs
        .targets
        .iter()
        .map(|row| row.episode_lineage.clone())
        .collect();
    data.cross_fold.folds[1].holdout_windows = vec![id("final-window")];
    let frozen = freeze_product_evaluation_plan_v1(
        data.cross_fold,
        data.roles,
        data.sources,
        &data.candidate_plan,
        &data.baseline_plan,
    )
    .unwrap_or_else(|error| panic!("additional frozen plan: {error:?}"));
    let file = OpenOptions::new()
        .create_new(true)
        .read(true)
        .write(true)
        .open(root.join("holdout-additional"))
        .unwrap_or_else(|error| panic!("additional holdout file: {error:?}"));
    let binding = digest("additional-cross-owner-holdout");
    let store = LockedFileFinalHoldoutCasStoreV1::create(file, binding)
        .unwrap_or_else(|error| panic!("additional locked CAS: {error:?}"));
    let holdout = FencedFinalHoldoutOwnerV1::initialize(
        store,
        binding,
        HoldoutWriterFenceV1 {
            owner_id: id("independent-evaluation-owner"),
            generation: 1,
            lease_digest: digest("additional-observation-lease"),
        },
    )
    .unwrap_or_else(|error| panic!("additional fenced owner: {error:?}"));
    let mut runner = ProductEvaluationRunnerV1::new(holdout);
    let observed = runner
        .evaluate_temporal_comparison(
            &frozen,
            &data.candidate_plan,
            &data.baseline_plan,
            &mut data.provider,
        )
        .unwrap_or_else(|error| panic!("additional actual held-out estimator: {error:?}"));
    assert_eq!(data.provider.release_count, 1);
    observed.execution_digest
}

pub(super) fn qualify(
    root: &Path,
    candidate: &crate::SharedTerminalCandidateV1,
    dataset: &codex_hepta_learning_ledger::DatasetSnapshotReceiptV3,
    snapshot: &codex_hepta_learning_ledger::LedgerSnapshot,
    signing: &super::owners::Signing,
    selection_id: StableId,
) -> (
    ProductQualificationReceiptV1,
    VerifiedSelfEvolutionSelectionV1,
) {
    qualify_artifact(
        root,
        candidate.artifact(),
        candidate.artifact().artifact_digest,
        codex_hepta_types::Generation::new(1)
            .unwrap_or_else(|error| panic!("generation: {error:?}")),
        dataset,
        snapshot,
        signing,
        selection_id,
    )
}

/// The public read ranker binds the exact encoded payload digest. Preserve the
/// original cross-owner artifact-digest convention in `qualify` above.
pub(super) fn qualify_published_payload(
    root: &Path,
    artifact: &codex_hepta_bellman_operator::TabularOperatorArtifactV1,
    dataset: &codex_hepta_learning_ledger::DatasetSnapshotReceiptV3,
    snapshot: &codex_hepta_learning_ledger::LedgerSnapshot,
    signing: &super::owners::Signing,
) -> (
    ProductQualificationReceiptV1,
    VerifiedSelfEvolutionSelectionV1,
) {
    let payload = codex_hepta_bellman_operator::encode_tabular_payload_v1(artifact)
        .unwrap_or_else(|error| panic!("actual candidate payload: {error:?}"));
    let predecessor = artifact
        .generation
        .get()
        .checked_sub(1)
        .unwrap_or_else(|| panic!("predecessor"));
    qualify_artifact(
        root,
        artifact,
        Digest32::of_bytes(&payload),
        codex_hepta_types::Generation::new(predecessor)
            .unwrap_or_else(|error| panic!("nonzero predecessor: {error:?}")),
        dataset,
        snapshot,
        signing,
        id("recipient-independent-selection"),
    )
}

fn qualify_artifact(
    root: &Path,
    artifact: &codex_hepta_bellman_operator::TabularOperatorArtifactV1,
    selected_digest: Digest32,
    predecessor_generation: codex_hepta_types::Generation,
    dataset: &codex_hepta_learning_ledger::DatasetSnapshotReceiptV3,
    snapshot: &codex_hepta_learning_ledger::LedgerSnapshot,
    signing: &super::owners::Signing,
    selection_id: StableId,
) -> (
    ProductQualificationReceiptV1,
    VerifiedSelfEvolutionSelectionV1,
) {
    let additional = additional_observation(
        root,
        artifact,
        dataset.snapshot.dataset_digest,
        selected_digest,
    );
    let mut fixture = fixture(artifact, dataset.snapshot.dataset_digest, selected_digest);
    fixture
        .provider
        .inputs
        .as_mut()
        .unwrap_or_else(|| panic!("unreleased final cohort"))
        .snapshot_ids
        .push(dataset.snapshot.snapshot_id.clone());
    let frozen = freeze_product_evaluation_plan_v1(
        fixture.cross_fold.clone(),
        fixture.roles.clone(),
        fixture.sources.clone(),
        &fixture.candidate_plan,
        &fixture.baseline_plan,
    )
    .unwrap_or_else(|error| panic!("actual product plan: {error:?}"));
    let file = OpenOptions::new()
        .create_new(true)
        .read(true)
        .write(true)
        .open(root.join("holdout"))
        .unwrap_or_else(|error| panic!("holdout file: {error:?}"));
    let store = LockedFileFinalHoldoutCasStoreV1::create(file, digest("cross-owner-holdout"))
        .unwrap_or_else(|error| panic!("real locked CAS store: {error:?}"));
    let holdout = FencedFinalHoldoutOwnerV1::initialize(
        store,
        digest("cross-owner-holdout"),
        HoldoutWriterFenceV1 {
            owner_id: id("independent-evaluation-owner"),
            generation: 1,
            lease_digest: digest("qualification-evaluation-lease"),
        },
    )
    .unwrap_or_else(|error| panic!("fenced holdout owner: {error:?}"));
    let mut runner = ProductEvaluationRunnerV1::new(holdout);
    let temporal = runner
        .evaluate_temporal_comparison(
            &frozen,
            &fixture.candidate_plan,
            &fixture.baseline_plan,
            &mut fixture.provider,
        )
        .unwrap_or_else(|error| panic!("actual estimator and holdout consumption: {error:?}"));
    assert_eq!(fixture.provider.release_count, 1);
    let context = ProductQualificationContextV1 {
        generator: signing.principals[0].clone(),
        evaluator: signing.principals[2].clone(),
        retention_receipt_digests: vec![
            digest("qualification-retention-a"),
            digest("qualification-retention-b"),
        ],
        unlearning_receipt_digest: digest("qualification-unlearning"),
    };
    let bundle = runner
        .qualification_bundle(&temporal, &context)
        .unwrap_or_else(|error| panic!("sealed bundle: {error:?}"));
    let minimum = 50_000;
    let frozen_at = signing.now - 400_000;
    let mut timing = LongitudinalTimeEvidenceV1 {
        frozen_unix_micros: frozen_at,
        windows: vec![
            ObservedFutureWindowV1 {
                window_id: id("final-window"),
                snapshot_id: id("snapshot-1"),
                starts_unix_micros: signing.now - 350_000,
                ends_unix_micros: signing.now - 300_000,
                observation_count: 4_096,
                observed_source_cut: temporal.execution_digest,
            },
            ObservedFutureWindowV1 {
                window_id: id("other-window"),
                snapshot_id: id("snapshot-2"),
                starts_unix_micros: signing.now - 250_000,
                ends_unix_micros: signing.now - 200_000,
                observation_count: 4_096,
                observed_source_cut: additional,
            },
        ],
        observer: signing.sign(
            LearningEvidenceRoleV1::Observer,
            b"placeholder never admitted",
        ),
    };
    timing.observer = signing.sign_at(
        LearningEvidenceRoleV1::Observer,
        &future_window_signing_payload_v1(&bundle, &timing, minimum)
            .unwrap_or_else(|error| panic!("window payload: {error:?}")),
        signing.now - 150_000,
    );
    let evidence = SignedEvaluationEvidenceV1 {
        generator_plan: signing.sign_at(
            LearningEvidenceRoleV1::Generator,
            bundle.frozen_plan.plan_digest.as_array(),
            frozen_at,
        ),
        evaluator_bundle: signing.sign(
            LearningEvidenceRoleV1::Evaluator,
            &longitudinal_evaluation_signing_payload_v3(&bundle, &fixture.roles, &timing, minimum)
                .unwrap_or_else(|error| panic!("longitudinal evaluation payload: {error:?}")),
        ),
    };
    let mut sink = Sink {
        path: root.join("evaluation-evidence"),
    };
    let qualification = runner
        .qualify_and_persist(
            &temporal,
            &context,
            &evidence,
            ProductTimingEvidenceV1::SystemLongitudinal {
                timing: &timing,
                minimum_window_micros: minimum,
            },
            &signing.verifier,
            super::super::now_pair()
                .unwrap_or_else(|error| panic!("actual evaluation clock: {error:?}"))
                .1,
            &mut sink,
        )
        .unwrap_or_else(|error| panic!("sealed independent qualification: {error:?}"));
    eprintln!(
        "qualification-only metric intervals: {:?}; decision: {:?}",
        temporal.metrics, qualification.decision.decision
    );
    assert_eq!(
        qualification.decision.decision.disposition,
        IndependentEvaluationDispositionV1::EligibleForIndependentSelection,
        "synthetic positive control must satisfy the unchanged estimator and selection contract"
    );
    let policy = SelfEvolutionSelectionPolicyV1 {
        no_change_baseline_id: id("baseline"),
        no_change_baseline_digest: digest("baseline-model"),
        minimum_dataset_records: 2,
        minimum_future_window_micros: minimum,
    };
    let selected_request = SelfEvolutionSelectionRequestV1 {
        selection_id,
        predecessor_id: id("baseline"),
        predecessor_generation,
        predecessor_artifact_digest: digest("baseline-model"),
        candidate_id: artifact.artifact_id.clone(),
        candidate_generation: artifact.generation,
        candidate_artifact_digest: selected_digest,
    };
    let prepared = prepare_self_evolution_selection_v1(
        &policy,
        selected_request,
        bundle,
        fixture.roles,
        &evidence,
        &timing,
        dataset,
        snapshot,
        &signing.verifier,
        super::super::now_pair()
            .unwrap_or_else(|error| panic!("actual preparation clock: {error:?}"))
            .1,
    )
    .unwrap_or_else(|error| panic!("actual ledger-backed selection preparation: {error:?}"));
    let selector = signing.sign(
        LearningEvidenceRoleV1::Selector,
        &selection_signing_payload_v1(prepared.receipt())
            .unwrap_or_else(|error| panic!("selection payload: {error:?}")),
    );
    let selected = admit_self_evolution_selection_v1(
        prepared,
        &selector,
        &signing.verifier,
        super::super::now_pair()
            .unwrap_or_else(|error| panic!("actual admission clock: {error:?}"))
            .1,
    )
    .unwrap_or_else(|error| panic!("independent opaque selector admission: {error:?}"));
    (qualification, selected)
}
