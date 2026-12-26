//! Synthetic normal-path fixtures using the real sealed ProductRunner API.
//! These rows and test keys are not evidence of model quality or production trust.

use std::io::Write;

use codex_hepta_intelligence_eval::*;
use codex_hepta_learning_ledger::DatasetFreezeRequestV1;
use codex_hepta_learning_ledger::freeze_dataset_receipt_v3;
use codex_hepta_types::ProbabilityQ32;

use super::*;
use crate::AgentdProductEvaluationV1;
use crate::intelligence_product_evaluation_binding_payload_v1;

struct Provider(Option<TemporalComparisonInputsV1>);

impl FinalHoldoutProviderV1 for Provider {
    fn manifest_digest(&mut self) -> Result<Digest32, ProductProviderErrorV1> {
        Ok(digest("product-test-holdout"))
    }

    fn release_after_consumption(
        &mut self,
        receipt: &FinalHoldoutJournalReceiptV1,
    ) -> Result<TemporalComparisonInputsV1, ProductProviderErrorV1> {
        if receipt.sequence == 0 {
            return Err(ProductProviderErrorV1::Rejected);
        }
        self.0.take().ok_or(ProductProviderErrorV1::Rejected)
    }
}

struct Sink(tempfile::NamedTempFile);

impl ProductQualificationEvidenceSinkV1 for Sink {
    fn persist(
        &mut self,
        execution_digest: Digest32,
        decision: &SignedEvaluationDecisionV1,
    ) -> Result<Digest32, ProductEvidenceSinkErrorV1> {
        let bytes =
            format!("test-product-publication:{execution_digest}:{decision:?}").into_bytes();
        self.0
            .write_all(&bytes)
            .and_then(|()| self.0.as_file().sync_all())
            .map_err(|_| ProductEvidenceSinkErrorV1::Indeterminate)?;
        Ok(Digest32::of_bytes(&bytes))
    }
}

pub(in crate::intelligence_product) fn product_fixture(
    binding: &AgentdEvaluationBindingV1,
    now: u64,
) -> (ActivatedLearningTrustV1, AgentdProductEvaluationV1) {
    let (trust, signed) = evidence_fixture(binding, now);
    let dataset = freeze_dataset_receipt_v3(
        DatasetFreezeRequestV1 {
            snapshot_id: id("product-dataset"),
            producer: signed.bundle.generator.clone(),
            ledger_head_digest: digest("product-test-ledger"),
            objective_digest: binding.objective_digest,
            eligible_frontier: 1,
            outcome_watermark: 20,
            correction_cut_digest: digest("corrections"),
            revocation_cut_digest: digest("revocations"),
            inclusion_policy_digest: digest("inclusion"),
            source_record_digests: vec![digest("product-test-record")],
            pending_outcomes: 0,
            censored_outcomes: 0,
        },
        now,
    )
    .unwrap();
    let roles = vec![MetricRoleContractV2 {
        metric_id: id("task-utility"),
        role: MetricRoleV2::PrimarySuperiority {
            minimum_improvement: FixedQ32::ZERO,
        },
    }];
    let candidate_plan = temporal_plan("candidate", binding.objective_digest);
    let baseline_plan = temporal_plan("baseline", binding.objective_digest);
    let mut provider = provider(dataset.snapshot.snapshot_id.clone());
    let rows = provider.0.as_ref().unwrap();
    let frozen = freeze_product_evaluation_plan_v1(
        CrossFoldPlanV1 {
            plan_id: id("product-plan"),
            claim_scope: EvaluationClaimScopeV1::Qualification,
            candidate_id: binding.selected_candidate_id.clone(),
            baseline_id: id("baseline"),
            objective_digest: binding.objective_digest,
            dataset_digest: dataset.snapshot.dataset_digest,
            estimand_digest: digest("product-estimand"),
            metric_contracts: vec![MetricContractV1 {
                metric_id: id("task-utility"),
                direction: EvaluationDirectionV1::Maximize,
                safety_floor: None,
            }],
            family_alpha_ppm: 50_000,
            simultaneous_comparisons: 1,
            folds: vec![
                fold(/*index*/ 0),
                CrossFoldPartitionV1 {
                    fold_id: id("product-final-fold"),
                    training_principals: rows
                        .training
                        .iter()
                        .map(|row| row.principal_lineage.clone())
                        .collect(),
                    training_episodes: rows
                        .training
                        .iter()
                        .map(|row| row.episode_lineage.clone())
                        .collect(),
                    training_windows: rows
                        .training
                        .iter()
                        .map(|row| row.window_id.clone())
                        .collect(),
                    holdout_principals: rows
                        .targets
                        .iter()
                        .map(|row| row.principal_lineage.clone())
                        .collect(),
                    holdout_episodes: rows
                        .targets
                        .iter()
                        .map(|row| row.episode_lineage.clone())
                        .collect(),
                    holdout_windows: vec![id("product-window")],
                    model_digest: digest("product-model"),
                    predictions_digest: digest("product-predictions"),
                },
            ],
            final_holdout_window_id: id("product-window"),
            final_holdout_digest: digest("product-test-holdout"),
        },
        roles.clone(),
        vec![ProductMetricSourceContractV1 {
            metric_id: id("task-utility"),
            source: ProductMetricSourceV1::DoublyRobust,
        }],
        &candidate_plan,
        &baseline_plan,
    )
    .unwrap();
    let holdout = tempfile::NamedTempFile::new().unwrap();
    let holdout_binding = digest("product-holdout-owner");
    let store =
        LockedFileFinalHoldoutCasStoreV1::create(holdout.reopen().unwrap(), holdout_binding)
            .unwrap();
    let owner = FencedFinalHoldoutOwnerV1::initialize(
        store,
        holdout_binding,
        HoldoutWriterFenceV1 {
            owner_id: id("product-test-owner"),
            generation: 1,
            lease_digest: digest("product-test-lease"),
        },
    )
    .unwrap();
    let mut runner = ProductEvaluationRunnerV1::new(owner);
    let temporal = runner
        .evaluate_temporal_comparison(&frozen, &candidate_plan, &baseline_plan, &mut provider)
        .unwrap();
    let context = ProductQualificationContextV1 {
        generator: signed.bundle.generator,
        evaluator: signed.bundle.evaluator,
        retention_receipt_digests: Vec::new(),
        unlearning_receipt_digest: Digest32::ZERO,
    };
    let bundle = runner.qualification_bundle(&temporal, &context).unwrap();
    let evidence = SignedEvaluationEvidenceV1 {
        generator_plan: sign(
            trust.verifier(),
            &context.generator,
            &SigningKey::from_bytes(&[31; 32]),
            LearningEvidenceRoleV1::Generator,
            binding.objective_digest,
            bundle.frozen_plan.plan_digest.as_array(),
        ),
        evaluator_bundle: sign(
            trust.verifier(),
            &context.evaluator,
            &fixture_evaluator_key(),
            LearningEvidenceRoleV1::Evaluator,
            binding.objective_digest,
            &evaluation_signing_payload_v2(&bundle, &roles).unwrap(),
        ),
    };
    let qualification = runner
        .qualify_and_persist(
            &temporal,
            &context,
            &evidence,
            ProductTimingEvidenceV1::Qualification,
            trust.verifier(),
            now,
            &mut Sink(tempfile::NamedTempFile::new().unwrap()),
        )
        .unwrap();
    let payload =
        intelligence_product_evaluation_binding_payload_v1(binding, &qualification).unwrap();
    let use_attestation = sign(
        trust.verifier(),
        &context.evaluator,
        &fixture_evaluator_key(),
        LearningEvidenceRoleV1::Evaluator,
        binding.objective_digest,
        &payload,
    );
    (
        trust,
        AgentdProductEvaluationV1 {
            qualification,
            dataset,
            use_attestation,
        },
    )
}

fn temporal_plan(name: &str, objective_digest: Digest32) -> TemporalEvaluationPlan {
    let mut plan = TemporalEvaluationPlan {
        plan_digest: Digest32::ZERO,
        evaluation_id: id(name),
        objective_digest,
        fold: TemporalFoldPlan {
            plan_digest: digest(&format!("{name}-fold")),
            fold_id: id(&format!("{name}-fold")),
            training_watermark: 10,
            evaluation_start: 20,
            minimum_per_action: 2,
        },
        ope: OpePlan {
            plan_digest: digest(&format!("{name}-ope")),
            outcome_watermark: 100,
            minimum_rows: 2,
            minimum_ess: FixedQ32::ONE,
            maximum_weight: FixedQ32::from_raw(3_i64 << 31),
        },
        confidence: ClusterConfidencePlan {
            plan_digest: digest(&format!("{name}-confidence")),
            assumptions_digest: digest("synthetic-clusters"),
            family_alpha_ppm: 50_000,
            simultaneous_comparisons: 1,
            minimum_clusters: 2,
        },
    };
    plan.plan_digest = plan.canonical_digest().unwrap();
    plan
}

fn provider(snapshot_id: StableId) -> Provider {
    let mut training = Vec::new();
    for action in ["a", "b"] {
        for index in 0..2 {
            training.push(OutcomeTrainingSample {
                decision_id: id(&format!("training-{action}-{index}")),
                principal_lineage: id(&format!("training-principal-{action}-{index}")),
                episode_lineage: id(&format!("training-episode-{action}-{index}")),
                window_id: id(&format!("training-window-{action}-{index}")),
                action_id: id(action),
                outcome: if action == "a" {
                    FixedQ32::ONE
                } else {
                    FixedQ32::ZERO
                },
                observed_at: 5,
                evidence_digest: digest("synthetic-training"),
            });
        }
    }
    let mut targets = Vec::new();
    let mut candidate_observations = Vec::new();
    let mut baseline_observations = Vec::new();
    let mut assignments = Vec::new();
    for index in 0..1024 {
        let decision_id = id(&format!("held-{index}"));
        targets.push(HeldOutTarget {
            decision_id: decision_id.clone(),
            principal_lineage: id(&format!("held-principal-{index}")),
            episode_lineage: id(&format!("held-episode-{index}")),
            window_id: id("product-window"),
            decision_at: 20,
            actions: vec![id("a"), id("b")],
        });
        let observation = |a_probability, b_probability| OpeRow {
            decision_id: decision_id.clone(),
            chosen_action: id("a"),
            complete_candidates: true,
            actions: vec![
                OpeAction {
                    action_id: id("a"),
                    behavior_probability: ProbabilityQ32::from_raw(1 << 31).unwrap(),
                    evaluation_probability: ProbabilityQ32::from_raw(a_probability).unwrap(),
                    predicted_outcome: FixedQ32::ZERO,
                },
                OpeAction {
                    action_id: id("b"),
                    behavior_probability: ProbabilityQ32::from_raw(1 << 31).unwrap(),
                    evaluation_probability: ProbabilityQ32::from_raw(b_probability).unwrap(),
                    predicted_outcome: FixedQ32::ZERO,
                },
            ],
            finalized_outcome: Some(FixedQ32::ONE),
            outcome_observed_at: 50,
            outcome_evidence: digest("synthetic-outcome"),
            outcome_model_evidence: digest("replaced-by-estimator"),
        };
        candidate_observations.push(observation(3 << 30, 1 << 30));
        baseline_observations.push(observation(1 << 30, 3 << 30));
        assignments.push(ClusterAssignment {
            decision_id,
            cluster_id: id(&format!("cluster-{index}")),
        });
    }
    Provider(Some(TemporalComparisonInputsV1 {
        training,
        targets,
        candidate_observations,
        baseline_observations,
        assignments,
        snapshot_ids: vec![snapshot_id],
        future_window_ids: vec![id("product-window")],
    }))
}
