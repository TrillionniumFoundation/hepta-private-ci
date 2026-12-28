//! Synthetic public-API support regressions; no model or real observations.
//! Initially NOT_RUN. Five rejection cases expose legacy quantized-weight gates.

use std::fmt::Debug;

use codex_hepta_intelligence_eval::ClusterAssignment;
use codex_hepta_intelligence_eval::ClusterConfidenceError;
use codex_hepta_intelligence_eval::ClusterConfidencePlan;
use codex_hepta_intelligence_eval::FiniteHorizonEstimand;
use codex_hepta_intelligence_eval::OpeAction;
use codex_hepta_intelligence_eval::OpeError;
use codex_hepta_intelligence_eval::OpePlan;
use codex_hepta_intelligence_eval::OpeRow;
use codex_hepta_intelligence_eval::SequentialError;
use codex_hepta_intelligence_eval::SequentialEvidenceGap;
use codex_hepta_intelligence_eval::SequentialPlan;
use codex_hepta_intelligence_eval::TerminalRewardConvention;
use codex_hepta_intelligence_eval::Trajectory;
use codex_hepta_intelligence_eval::TrajectoryAction;
use codex_hepta_intelligence_eval::TrajectoryBoundary;
use codex_hepta_intelligence_eval::TrajectoryClaimScope;
use codex_hepta_intelligence_eval::TrajectoryStep;
use codex_hepta_intelligence_eval::estimate_cluster_intervals_strict_support_v3 as estimate_cluster_intervals;
use codex_hepta_intelligence_eval::estimate_ope_strict_support_v3 as estimate_ope;
use codex_hepta_intelligence_eval::estimate_sequential_strict_support_v2 as estimate_sequential;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::Generation;
use codex_hepta_types::ProbabilityQ32;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;

const SCALE: u64 = 1 << 32;
const COUNTER_PROBABILITIES: [(u64, u64); 2] = [(2_863_311_530, 1), (3_435_973_837, 2)];

fn must<T, E: Debug>(result: Result<T, E>) -> T {
    match result {
        Ok(value) => value,
        Err(error) => panic!("unexpected error: {error:?}"),
    }
}

fn id(value: &str) -> StableId {
    must(StableId::new(value))
}

fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

fn actions(behavior: u64, evaluation: u64) -> Vec<OpeAction> {
    [
        ("chosen", behavior, evaluation),
        ("other", SCALE - behavior, SCALE - evaluation),
    ]
    .into_iter()
    .map(|(name, behavior, evaluation)| OpeAction {
        action_id: id(name),
        behavior_probability: must(ProbabilityQ32::from_raw(behavior)),
        evaluation_probability: must(ProbabilityQ32::from_raw(evaluation)),
        predicted_outcome: FixedQ32::ZERO,
    })
    .collect()
}

fn point_fixture(count: usize) -> (OpePlan, Vec<OpeRow>) {
    let plan = OpePlan {
        plan_digest: digest("synthetic-exact-support-plan"),
        outcome_watermark: 200,
        minimum_rows: count,
        minimum_ess: FixedQ32::from_raw(must(i64::try_from(count)) << 32),
        maximum_weight: FixedQ32::from_raw(5_i64 << 32),
    };
    let rows = (0..count)
        .map(|index| {
            let (behavior, evaluation) = COUNTER_PROBABILITIES[index % 2];
            OpeRow {
                decision_id: id(&format!("row-{index}")),
                chosen_action: id("chosen"),
                complete_candidates: true,
                actions: actions(behavior, evaluation),
                finalized_outcome: Some(FixedQ32::ZERO),
                outcome_observed_at: 10,
                outcome_evidence: digest("synthetic-finalized-outcome"),
                outcome_model_evidence: digest("synthetic-zero-prediction"),
            }
        })
        .collect();
    (plan, rows)
}

fn sequential_fixture(
    count: usize,
    scope: TrajectoryClaimScope,
) -> (SequentialPlan, Vec<Trajectory>) {
    let (point_plan, point_rows) = point_fixture(count);
    let plan = SequentialPlan {
        plan_digest: digest("synthetic-exact-sequential-support"),
        estimand: FiniteHorizonEstimand {
            horizon: 1,
            terminal_reward: TerminalRewardConvention::IncludedInLastReward,
            scope,
        },
        behavior_policy: digest("synthetic-behavior-policy"),
        evaluation_policy: digest("synthetic-evaluation-policy"),
        observation_generation: must(Generation::new(/*value*/ 1)),
        outcome_watermark: point_plan.outcome_watermark,
        minimum_trajectories: count,
        minimum_depth_ess: point_plan.minimum_ess,
        maximum_step_ratio: point_plan.maximum_weight,
        maximum_cumulative_ratio: FixedQ32::ONE,
    };
    let rows = point_rows
        .into_iter()
        .enumerate()
        .map(|(index, row)| {
            let history = digest(&format!("history-{index}-0"));
            Trajectory {
                trajectory_id: id(&format!("episode-{index}")),
                cluster_id: id(&format!("synthetic-cluster-{index}")),
                initial_history: history,
                behavior_policy: plan.behavior_policy,
                evaluation_policy: plan.evaluation_policy,
                terminal_value: FixedQ32::ZERO,
                steps: vec![TrajectoryStep {
                    decision_id: row.decision_id,
                    history_digest: history,
                    next_history_digest: digest(&format!("history-{index}-1")),
                    observation_generation: plan.observation_generation,
                    complete_actions: true,
                    actions: row
                        .actions
                        .into_iter()
                        .map(|action| TrajectoryAction {
                            action_id: action.action_id,
                            behavior_probability: action.behavior_probability,
                            evaluation_probability: action.evaluation_probability,
                            predicted_return: FixedQ32::ZERO,
                        })
                        .collect(),
                    chosen_action: row.chosen_action,
                    reward: row.finalized_outcome,
                    discount: ProbabilityQ32::ONE,
                    boundary: TrajectoryBoundary::Terminal,
                    observed_at: row.outcome_observed_at,
                    outcome_evidence: row.outcome_evidence,
                    prediction_evidence: row.outcome_model_evidence,
                }],
            }
        })
        .collect();
    (plan, rows)
}

#[test]
fn point_support_uses_probability_ratios_before_weight_rounding() {
    let (plan, rows) = point_fixture(/*count*/ 2);
    // Actual ratio ESS = 83953181896914028609/44600127879872266169 < 2.
    // Both reported Q32 weights round to raw 2, giving legacy ESS exactly 2.
    assert_eq!(
        estimate_ope(&plan, &rows).map(|estimate| estimate.effective_sample_size),
        Err(OpeError::InsufficientSupport)
    );
}

#[test]
fn cluster_wrapper_preserves_the_strict_support_failure() {
    let (plan, rows) = point_fixture(/*count*/ 2);
    let confidence = ClusterConfidencePlan {
        plan_digest: digest("synthetic-cluster-plan"),
        assumptions_digest: digest("synthetic-declared-assumptions-not-authentication"),
        family_alpha_ppm: 50_000,
        simultaneous_comparisons: 1,
        minimum_clusters: 2,
    };
    let assignments: Vec<_> = rows
        .iter()
        .map(|row| ClusterAssignment {
            decision_id: row.decision_id.clone(),
            cluster_id: row.decision_id.clone(),
        })
        .collect();
    assert_eq!(
        estimate_cluster_intervals(&plan, &confidence, &rows, &assignments)
            .map(|estimate| estimate.point.effective_sample_size),
        Err(ClusterConfidenceError::Ope(OpeError::InsufficientSupport))
    );
}

#[test]
fn sequential_depth_support_uses_unrounded_probability_products() {
    let (plan, rows) = sequential_fixture(/*count*/ 2, TrajectoryClaimScope::Qualification);
    assert_eq!(
        estimate_sequential(&plan, &rows)
            .map(|estimate| estimate.depth_support[0].effective_sample_size),
        Err(SequentialError::InsufficientEvidence(
            SequentialEvidenceGap::DepthSupport
        ))
    );
}

#[test]
fn system_floor_four_hundred_is_not_reached_by_weight_quantization() {
    let (mut plan, rows) =
        sequential_fixture(/*count*/ 400, TrajectoryClaimScope::SystemLongitudinal);
    plan.minimum_depth_ess = FixedQ32::ONE;
    // 200 unique copies of each probability pair: exact ESS about 376.4705883.
    assert_eq!(
        estimate_sequential(&plan, &rows)
            .map(|estimate| estimate.depth_support[0].effective_sample_size),
        Err(SequentialError::InsufficientEvidence(
            SequentialEvidenceGap::DepthSupport
        ))
    );
}

#[test]
fn cumulative_cap_uses_the_product_of_probability_ratios() {
    let (mut plan, mut rows) =
        sequential_fixture(/*count*/ 1, TrajectoryClaimScope::Qualification);
    plan.estimand.horizon = 7;
    plan.maximum_step_ratio = FixedQ32::from_raw(50_i64 << 32);
    plan.maximum_cumulative_ratio = FixedQ32::from_raw(15_625_000_000);
    let row = &mut rows[0];
    let template = row.steps[0].clone();
    row.steps = (0..7)
        .map(|depth| {
            let mut step = template.clone();
            step.decision_id = id(&format!("cap-decision-{depth}"));
            step.history_digest = digest(&format!("cap-history-{depth}"));
            step.next_history_digest = digest(&format!("cap-history-{}", depth + 1));
            step.boundary = if depth == 6 {
                TrajectoryBoundary::Terminal
            } else {
                TrajectoryBoundary::Continuing
            };
            let (behavior, evaluation) = if depth == 0 {
                (3 * SCALE / 4, 1)
            } else {
                (SCALE / 64, 50 * SCALE / 64)
            };
            step.actions = actions(behavior, evaluation)
                .into_iter()
                .map(|action| TrajectoryAction {
                    action_id: action.action_id,
                    behavior_probability: action.behavior_probability,
                    evaluation_probability: action.evaluation_probability,
                    predicted_return: FixedQ32::ZERO,
                })
                .collect();
            step
        })
        .collect();
    row.initial_history = digest("cap-history-0");
    // Legacy stored final weight equals cap; exact probability product is 4/3 cap.
    assert_eq!(
        estimate_sequential(&plan, &rows).map(|estimate| estimate.doubly_robust),
        Err(SequentialError::InsufficientEvidence(
            SequentialEvidenceGap::WeightLimit
        ))
    );
}

#[test]
fn equal_nonbinary_one_step_ratios_keep_full_ess() {
    let (plan, mut rows) = point_fixture(/*count*/ 2);
    for row in &mut rows {
        row.actions = actions(3 * SCALE / 4, /*evaluation*/ 1);
    }
    let point = must(estimate_ope(&plan, &rows));
    assert_eq!(point.effective_sample_size, FixedQ32::from_raw(2_i64 << 32));
    assert_eq!(
        (point.ips, point.snips, point.doubly_robust),
        (FixedQ32::ZERO, FixedQ32::ZERO, FixedQ32::ZERO)
    );
}
