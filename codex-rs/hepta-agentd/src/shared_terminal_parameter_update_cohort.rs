//! Predeclared controlled cohort. Unique IDs enable the original leakage checks;
//! they do not establish statistical independence or production generalization.

use codex_hepta_intelligence_eval::*;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::StableId;

use super::native;
use crate::AgentdPlasticityAdmissionInputV1;

pub(super) const ROWS: usize = 128;

pub(super) fn manifest() -> Digest32 {
    native::digest(concat!(
        "parameter-native-update-holdout-v1;",
        "128 fixed alternating a/b behavior actions;p(a)=p(b)=1/2;",
        "fixed controlled reward a=1,b=0;one distinct declared cluster per row;",
        "all numerical inputs=[0,0];policy action a iff raw Q24 score>=1;",
        "qualification-only;no empirical independence or production efficacy claim"
    ))
}

pub(super) fn temporal(name: &str, objective: Digest32) -> TemporalEvaluationPlan {
    let mut plan = TemporalEvaluationPlan {
        plan_digest: Digest32::ZERO,
        evaluation_id: native::id(name),
        objective_digest: objective,
        fold: TemporalFoldPlan {
            plan_digest: native::digest(&format!("{name}-training-plan")),
            fold_id: native::id(&format!("{name}-fold")),
            training_watermark: 10,
            evaluation_start: 20,
            minimum_per_action: 2,
        },
        ope: OpePlan {
            plan_digest: native::digest(&format!("{name}-ope-plan")),
            outcome_watermark: 100,
            minimum_rows: 2,
            minimum_ess: FixedQ32::ONE,
            maximum_weight: FixedQ32::from_raw(/*raw*/ 2_i64 << 32),
        },
        confidence: ClusterConfidencePlan {
            plan_digest: native::digest(&format!("{name}-confidence-plan")),
            assumptions_digest: native::digest(
                "synthetic-qualification-independent-cluster-contract",
            ),
            family_alpha_ppm: 50_000,
            simultaneous_comparisons: 1,
            minimum_clusters: 2,
        },
    };
    plan.plan_digest = plan
        .canonical_digest()
        .expect("original canonical temporal plan");
    plan
}

pub(super) fn training() -> Vec<OutcomeTrainingSample> {
    let mut rows = Vec::new();
    for action in ["a", "b"] {
        for index in 0..2 {
            rows.push(OutcomeTrainingSample {
                decision_id: native::id(&format!("train-{action}-{index}")),
                principal_lineage: native::id(&format!("train-principal-{action}-{index}")),
                episode_lineage: native::id(&format!("train-episode-{action}-{index}")),
                window_id: native::id(&format!("train-window-{action}-{index}")),
                action_id: native::id(action),
                outcome: if action == "a" {
                    FixedQ32::ONE
                } else {
                    FixedQ32::ZERO
                },
                observed_at: 5,
                evidence_digest: native::digest("declared-controlled-training-source"),
            });
        }
    }
    rows
}

pub(super) fn targets() -> Vec<HeldOutTarget> {
    (0..ROWS)
        .map(|index| HeldOutTarget {
            decision_id: native::id(&format!("decision-{index}")),
            principal_lineage: native::id(&format!("holdout-principal-{index}")),
            episode_lineage: native::id(&format!("holdout-episode-{index}")),
            window_id: native::id("parameter-update-final-window"),
            decision_at: 20,
            actions: vec![native::id("a"), native::id("b")],
        })
        .collect()
}

pub(super) fn cross_fold(
    input: &AgentdPlasticityAdmissionInputV1,
    candidate_id: &StableId,
    temporal: &TemporalEvaluationPlan,
) -> CrossFoldPlanV1 {
    let training = training();
    let targets = targets();
    // This fit sees training labels and held-out covariates, not held-out labels.
    let fitted = fit_temporal_fold(&temporal.fold, &training, &targets)
        .expect("original training-only nuisance fit");
    CrossFoldPlanV1 {
        plan_id: native::id("parameter-update-product-plan"),
        claim_scope: EvaluationClaimScopeV1::Qualification,
        candidate_id: candidate_id.clone(),
        baseline_id: input.baseline_id.clone(),
        objective_digest: input.objective_digest,
        dataset_digest: input.dataset_digest,
        estimand_digest: native::digest("declared-controlled-reward-ips"),
        metric_contracts: vec![MetricContractV1 {
            metric_id: native::id("controlled-reward"),
            direction: EvaluationDirectionV1::Maximize,
            safety_floor: Some(FixedQ32::ZERO),
        }],
        family_alpha_ppm: 50_000,
        simultaneous_comparisons: 1,
        folds: vec![
            CrossFoldPartitionV1 {
                fold_id: native::id("parameter-update-final-fold"),
                training_principals: training
                    .iter()
                    .map(|row| row.principal_lineage.clone())
                    .collect(),
                training_episodes: training
                    .iter()
                    .map(|row| row.episode_lineage.clone())
                    .collect(),
                training_windows: training.iter().map(|row| row.window_id.clone()).collect(),
                holdout_principals: targets
                    .iter()
                    .map(|row| row.principal_lineage.clone())
                    .collect(),
                holdout_episodes: targets
                    .iter()
                    .map(|row| row.episode_lineage.clone())
                    .collect(),
                holdout_windows: vec![native::id("parameter-update-final-window")],
                model_digest: fitted.model_digest,
                predictions_digest: fitted.predictions_digest,
            },
            // The original plan grammar requires another disjoint declared
            // fold. Only the designated final fold is executed by this runner;
            // this entry is a plan commitment, never a second fit/evaluation receipt.
            CrossFoldPartitionV1 {
                fold_id: native::id("parameter-update-declared-other-fold"),
                training_principals: vec![native::id("other-training-principal")],
                training_episodes: vec![native::id("other-training-episode")],
                training_windows: vec![native::id("other-training-window")],
                holdout_principals: vec![native::id("other-holdout-principal")],
                holdout_episodes: vec![native::id("other-holdout-episode")],
                holdout_windows: vec![native::id("other-holdout-window")],
                model_digest: native::digest("other-fold-declared-model"),
                predictions_digest: native::digest("other-fold-declared-predictions"),
            },
        ],
        final_holdout_window_id: native::id("parameter-update-final-window"),
        final_holdout_digest: manifest(),
    }
}

pub(super) fn roles() -> Vec<MetricRoleContractV2> {
    vec![MetricRoleContractV2 {
        metric_id: native::id("controlled-reward"),
        role: MetricRoleV2::PrimarySuperiority {
            minimum_improvement: FixedQ32::ZERO,
        },
    }]
}

pub(super) fn sources() -> Vec<ProductMetricSourceContractV1> {
    vec![ProductMetricSourceContractV1 {
        metric_id: native::id("controlled-reward"),
        source: ProductMetricSourceV1::Ips,
    }]
}
