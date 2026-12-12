//! Synthetic software-control cohort, using real heads, file CAS and estimator.

use super::*;
use codex_hepta_types::Generation;

use crate::cell_head_evaluation_test_support::*;

pub(super) fn cohort() -> TestResult<CellHeadHoldoutCohortV1> {
    let mut training = Vec::new();
    for action in ["a", "b", "abstain"] {
        for index in 0..2 {
            let name = format!("train-{action}-{index}");
            training.push(OutcomeTrainingSample {
                decision_id: id(&name),
                principal_lineage: id(&name),
                episode_lineage: id(&name),
                window_id: id("past"),
                action_id: id(action),
                outcome: if action == "a" {
                    FixedQ32::ONE
                } else {
                    FixedQ32::ZERO
                },
                observed_at: 5,
                evidence_digest: digest(&name),
            });
        }
    }
    let half = ProbabilityQ32::from_raw(1 << 31)?;
    let mut targets = Vec::new();
    let mut observations = Vec::new();
    let mut features = Vec::new();
    let mut assignments = Vec::new();
    for (index, action) in ["a", "b"].into_iter().enumerate() {
        let name = format!("held-{index}");
        targets.push(HeldOutTarget {
            decision_id: id(&name),
            principal_lineage: id(&name),
            episode_lineage: id(&name),
            window_id: id("final-window"),
            decision_at: 20,
            actions: vec![id("a"), id("b"), id("abstain")],
        });
        observations.push(CellHeadObservedDecisionV1 {
            decision_id: id(&name),
            chosen_action: id(action),
            actions: vec![
                CellHeadObservedActionV1 {
                    action_id: id("a"),
                    behavior_probability: half,
                },
                CellHeadObservedActionV1 {
                    action_id: id("b"),
                    behavior_probability: half,
                },
                CellHeadObservedActionV1 {
                    action_id: id("abstain"),
                    behavior_probability: ProbabilityQ32::ZERO,
                },
            ],
            finalized_outcome: if action == "a" {
                FixedQ32::ONE
            } else {
                FixedQ32::ZERO
            },
            outcome_observed_at: 30,
            outcome_evidence: digest(&name),
        });
        features.push(CellHeadDecisionFeaturesV1 {
            decision_id: id(&name),
            available_at: 19,
            batch: batch(&name, [Q, 0])?,
        });
        assignments.push(ClusterAssignment {
            decision_id: id(&name),
            cluster_id: id(&name),
        });
    }
    Ok(CellHeadHoldoutCohortV1 {
        source_binding_digest: digest("synthetic-software-cohort"),
        training,
        targets,
        observations,
        features,
        assignments,
        snapshot_ids: vec![id("snapshot")],
        future_window_ids: vec![id("final-window")],
    })
}

pub(super) fn pair<'a>(
    candidate: &'a [u8],
    baseline: &'a [u8],
) -> TestResult<ProductArtifactPairV1<'a>> {
    let generation = Generation::new(1)?;
    let runtime = digest("test-rust-runtime");
    let adapter = cell_head_policy_adapter_digest_v1();
    Ok(ProductArtifactPairV1 {
        candidate: ProductArtifactPayloadV1::new(candidate, generation, runtime, adapter)?,
        baseline: ProductArtifactPayloadV1::new(baseline, generation, runtime, adapter)?,
    })
}

pub(super) fn runner() -> TestResult<ProductEvaluationRunnerV1<LockedFileFinalHoldoutCasStoreV1>> {
    let binding = digest("head-file-holdout");
    let store = LockedFileFinalHoldoutCasStoreV1::create(tempfile::tempfile()?, binding)?;
    let fence = HoldoutWriterFenceV1 {
        owner_id: id("evaluator"),
        generation: 1,
        lease_digest: digest("lease"),
    };
    Ok(ProductEvaluationRunnerV1::new(
        FencedFinalHoldoutOwnerV1::initialize(store, binding, fence)?,
    ))
}

fn temporal(name: &str) -> TestResult<TemporalEvaluationPlan> {
    let mut plan = TemporalEvaluationPlan {
        plan_digest: Digest32::ZERO,
        evaluation_id: id(name),
        objective_digest: digest("objective"),
        fold: TemporalFoldPlan {
            plan_digest: digest(&format!("{name}-fold")),
            fold_id: id(name),
            training_watermark: 10,
            evaluation_start: 20,
            minimum_per_action: 2,
        },
        ope: OpePlan {
            plan_digest: digest(&format!("{name}-ope")),
            outcome_watermark: 100,
            minimum_rows: 2,
            minimum_ess: FixedQ32::ONE,
            maximum_weight: FixedQ32::from_raw(4 << 32),
        },
        confidence: ClusterConfidencePlan {
            plan_digest: digest(&format!("{name}-confidence")),
            assumptions_digest: digest("synthetic-independent-cluster-fixture"),
            family_alpha_ppm: 50_000,
            simultaneous_comparisons: 1,
            minimum_clusters: 2,
        },
    };
    plan.plan_digest = plan.canonical_digest()?;
    Ok(plan)
}

pub(super) fn plans(
    provider: &mut CellHeadArtifactHoldoutProviderV1,
    artifacts: ProductArtifactPairV1<'_>,
) -> TestResult<(
    ProductArtifactEvaluationPlanV1,
    TemporalEvaluationPlan,
    TemporalEvaluationPlan,
)> {
    let candidate = temporal("candidate")?;
    let baseline = temporal("baseline")?;
    let partitions = (0..2)
        .map(|index| {
            let suffix = index.to_string();
            CrossFoldPartitionV1 {
                fold_id: id(&format!("fold-{suffix}")),
                training_principals: vec![id(&format!("past-principal-{suffix}"))],
                training_episodes: vec![id(&format!("past-episode-{suffix}"))],
                training_windows: vec![id(&format!("past-window-{suffix}"))],
                holdout_principals: vec![id(&format!("held-principal-{suffix}"))],
                holdout_episodes: vec![id(&format!("held-episode-{suffix}"))],
                holdout_windows: vec![id(if index == 0 {
                    "final-window"
                } else {
                    "other-window"
                })],
                model_digest: digest(&format!("fixture-nuisance-{suffix}")),
                predictions_digest: digest(&format!("fixture-predictions-{suffix}")),
            }
        })
        .collect();
    let plan = CrossFoldPlanV1 {
        plan_id: id("head-plan"),
        claim_scope: EvaluationClaimScopeV1::Qualification,
        candidate_id: id("candidate"),
        baseline_id: id("baseline"),
        objective_digest: digest("objective"),
        dataset_digest: digest("synthetic-dataset"),
        estimand_digest: digest("synthetic-test-value"),
        metric_contracts: vec![MetricContractV1 {
            metric_id: id("value"),
            direction: EvaluationDirectionV1::Maximize,
            safety_floor: Some(FixedQ32::ZERO),
        }],
        family_alpha_ppm: 50_000,
        simultaneous_comparisons: 1,
        folds: partitions,
        final_holdout_window_id: id("final-window"),
        final_holdout_digest: provider.manifest_digest()?,
    };
    let frozen = freeze_product_artifact_evaluation_plan_v1(
        plan,
        vec![MetricRoleContractV2 {
            metric_id: id("value"),
            role: MetricRoleV2::PrimarySuperiority {
                minimum_improvement: FixedQ32::ZERO,
            },
        }],
        vec![ProductMetricSourceContractV1 {
            metric_id: id("value"),
            source: ProductMetricSourceV1::DoublyRobust,
        }],
        &candidate,
        &baseline,
        artifacts,
    )?;
    Ok((frozen, candidate, baseline))
}
