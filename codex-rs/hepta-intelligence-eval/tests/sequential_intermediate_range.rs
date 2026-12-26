//! Data-only public-API regression fixtures. No model or user observations run.
//! Preserve reverse rounding while allowing bounded wide intermediate values.

use std::fmt::Debug;

use codex_hepta_intelligence_eval::DepthSupport;
use codex_hepta_intelligence_eval::FiniteHorizonEstimand;
use codex_hepta_intelligence_eval::SequentialError;
use codex_hepta_intelligence_eval::SequentialEvidenceGap;
use codex_hepta_intelligence_eval::SequentialPlan;
use codex_hepta_intelligence_eval::TerminalRewardConvention;
use codex_hepta_intelligence_eval::Trajectory;
use codex_hepta_intelligence_eval::TrajectoryAction;
use codex_hepta_intelligence_eval::TrajectoryBoundary;
use codex_hepta_intelligence_eval::TrajectoryClaimScope;
use codex_hepta_intelligence_eval::TrajectoryEstimate;
use codex_hepta_intelligence_eval::TrajectoryStep;
use codex_hepta_intelligence_eval::estimate_sequential;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::Generation;
use codex_hepta_types::ProbabilityQ32;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;

const SCALE: u64 = 1 << 32;

fn must<T, E: Debug>(result: Result<T, E>) -> T {
    match result {
        Ok(value) => value,
        Err(error) => panic!("unexpected error: {error:?}"),
    }
}

fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

fn id(value: &str) -> StableId {
    must(StableId::new(value))
}

fn fixture(suffix_steps: u16, sign: i64) -> (SequentialPlan, Trajectory) {
    let horizon = suffix_steps + 1;
    let plan = SequentialPlan {
        plan_digest: digest("synthetic-sequential-range-plan"),
        estimand: FiniteHorizonEstimand {
            horizon,
            terminal_reward: TerminalRewardConvention::IncludedInLastReward,
            scope: TrajectoryClaimScope::Qualification,
        },
        behavior_policy: digest("synthetic-behavior"),
        evaluation_policy: digest("synthetic-evaluation"),
        observation_generation: must(Generation::new(/*value*/ 1)),
        outcome_watermark: 200,
        minimum_trajectories: 1,
        minimum_depth_ess: FixedQ32::ONE,
        maximum_step_ratio: FixedQ32::from_raw(50_i64 << 32),
        maximum_cumulative_ratio: FixedQ32::from_raw(50_i64 << 32),
    };
    let steps = (0..horizon)
        .map(|depth| {
            let (behavior, evaluation) = if depth == 0 {
                (SCALE / 2, 1)
            } else {
                (SCALE / 64, 50 * SCALE / 64)
            };
            TrajectoryStep {
                decision_id: id(&format!("decision-{depth}")),
                history_digest: digest(&format!("history-{depth}")),
                next_history_digest: digest(&format!("history-{}", depth + 1)),
                observation_generation: plan.observation_generation,
                complete_actions: true,
                actions: [
                    ("chosen", behavior, evaluation),
                    ("other", SCALE - behavior, SCALE - evaluation),
                ]
                .into_iter()
                .map(|(name, behavior, evaluation)| TrajectoryAction {
                    action_id: id(name),
                    behavior_probability: must(ProbabilityQ32::from_raw(behavior)),
                    evaluation_probability: must(ProbabilityQ32::from_raw(evaluation)),
                    predicted_return: FixedQ32::ZERO,
                })
                .collect(),
                chosen_action: id("chosen"),
                reward: Some(if depth == 0 {
                    FixedQ32::ZERO
                } else {
                    FixedQ32::from_raw(sign * (1_i64 << 32))
                }),
                discount: ProbabilityQ32::ONE,
                boundary: if depth + 1 == horizon {
                    TrajectoryBoundary::Terminal
                } else {
                    TrajectoryBoundary::Continuing
                },
                observed_at: 10 + u64::from(depth),
                outcome_evidence: digest("synthetic-finalized-outcome"),
                prediction_evidence: digest("synthetic-zero-Q"),
            }
        })
        .collect();
    let row = Trajectory {
        trajectory_id: id("episode"),
        cluster_id: id("synthetic-cluster"),
        initial_history: digest("history-0"),
        behavior_policy: plan.behavior_policy,
        evaluation_policy: plan.evaluation_policy,
        terminal_value: FixedQ32::ZERO,
        steps,
    };
    (plan, row)
}

#[test]
fn representable_backward_dr_survives_a_wider_exact_suffix() {
    for sign in [-1, 1] {
        let (plan, row) = fixture(/*suffix_steps*/ 6, sign);
        let estimate = must(estimate_sequential(&plan, &[row]));
        // Exact Fraction derivation: (2 / SCALE) * sum(50^j, j=1..6).
        // The five-step suffix fits i64 Q32; the six-step suffix does not.
        let expected = FixedQ32::from_raw(sign * 31_887_755_100);
        let weights = [
            2,
            100,
            5_000,
            250_000,
            12_500_000,
            625_000_000,
            31_250_000_000,
        ];
        assert_eq!(
            (
                estimate.doubly_robust,
                estimate.per_decision_importance_sampling
            ),
            (expected, expected)
        );
        assert_eq!(
            estimate.trajectories,
            vec![TrajectoryEstimate {
                trajectory_id: id("episode"),
                doubly_robust: expected,
                per_decision_importance_sampling: expected,
                cumulative_weights: weights.into_iter().map(FixedQ32::from_raw).collect(),
            }]
        );
        let expected_support: Vec<_> = weights
            .into_iter()
            .enumerate()
            .map(|(depth, weight)| DepthSupport {
                depth: depth as u16,
                effective_sample_size: FixedQ32::ONE,
                maximum_cumulative_weight: FixedQ32::from_raw(weight),
                positive_weight_trajectories: 1,
            })
            .collect();
        assert_eq!(estimate.depth_support, expected_support);
        assert_eq!(estimate.cluster_count, 1);
        assert_eq!(estimate.authority, AuthorityPosture::DENY_ALL);
        assert!(!estimate.evidence_digest.is_zero());
    }
}

#[test]
fn one_less_suffix_step_is_an_existing_representable_control() {
    let (plan, row) = fixture(/*suffix_steps*/ 5, /*sign*/ 1);
    let estimate = must(estimate_sequential(&plan, &[row]));
    let expected = FixedQ32::from_raw(637_755_100);
    assert_eq!(
        (
            estimate.doubly_robust,
            estimate.per_decision_importance_sampling
        ),
        (expected, expected)
    );
}

#[test]
fn exact_cumulative_weight_limit_still_rejects_before_dr() {
    let (mut plan, row) = fixture(/*suffix_steps*/ 6, /*sign*/ 1);
    plan.maximum_cumulative_ratio = FixedQ32::from_raw(31_250_000_000 - 1);
    assert_eq!(
        estimate_sequential(&plan, &[row]),
        Err(SequentialError::InsufficientEvidence(
            SequentialEvidenceGap::WeightLimit
        ))
    );
}

#[test]
fn zero_prefix_annihilates_a_749_bit_suffix_without_losing_depth_support() {
    let (mut plan, mut zero_weight) = fixture(/*suffix_steps*/ 127, /*sign*/ 1);
    plan.minimum_trajectories = 2;
    zero_weight.steps[0].actions[0].evaluation_probability = ProbabilityQ32::ZERO;
    zero_weight.steps[0].actions[1].evaluation_probability = ProbabilityQ32::ONE;
    let mut companion = zero_weight.clone();
    companion.trajectory_id = id("companion");
    companion.cluster_id = id("companion-cluster");
    companion.initial_history = digest("companion-history-0");
    for (depth, step) in companion.steps.iter_mut().enumerate() {
        step.decision_id = id(&format!("companion-decision-{depth}"));
        step.history_digest = digest(&format!("companion-history-{depth}"));
        step.next_history_digest = digest(&format!("companion-history-{}", depth + 1));
        for action in &mut step.actions {
            action.behavior_probability = must(ProbabilityQ32::from_raw(SCALE / 2));
            action.evaluation_probability = action.behavior_probability;
        }
        step.reward = Some(FixedQ32::ZERO);
    }
    let estimate = must(estimate_sequential(&plan, &[zero_weight, companion]));
    assert_eq!(
        (
            estimate.doubly_robust,
            estimate.per_decision_importance_sampling
        ),
        (FixedQ32::ZERO, FixedQ32::ZERO)
    );
    assert_eq!(
        estimate.trajectories,
        vec![
            TrajectoryEstimate {
                trajectory_id: id("companion"),
                per_decision_importance_sampling: FixedQ32::ZERO,
                doubly_robust: FixedQ32::ZERO,
                cumulative_weights: vec![FixedQ32::ONE; 128],
            },
            TrajectoryEstimate {
                trajectory_id: id("episode"),
                per_decision_importance_sampling: FixedQ32::ZERO,
                doubly_robust: FixedQ32::ZERO,
                cumulative_weights: vec![FixedQ32::ZERO; 128],
            },
        ]
    );
    let expected_support: Vec<_> = (0..128)
        .map(|depth| DepthSupport {
            depth,
            effective_sample_size: FixedQ32::ONE,
            maximum_cumulative_weight: FixedQ32::ONE,
            positive_weight_trajectories: 1,
        })
        .collect();
    assert_eq!(estimate.depth_support, expected_support);
}

#[test]
fn zero_discount_annihilates_a_wide_suffix_with_positive_quantized_weights() {
    let (plan, mut row) = fixture(/*suffix_steps*/ 127, /*sign*/ 1);
    row.steps[0].actions[0].behavior_probability = must(ProbabilityQ32::from_raw(3 * SCALE / 4));
    row.steps[0].actions[1].behavior_probability = must(ProbabilityQ32::from_raw(SCALE / 4));
    row.steps[0].discount = ProbabilityQ32::ZERO;
    // This tests the existing Q32 cumulative-weight profile. It does not assert
    // a cap on the unrounded probability product: RN(1 * (1.5 - 4/SCALE)) = 1.
    for step in row.steps.iter_mut().skip(1).take(121) {
        step.actions[0].behavior_probability = must(ProbabilityQ32::from_raw(SCALE / 4));
        step.actions[1].behavior_probability = must(ProbabilityQ32::from_raw(3 * SCALE / 4));
        step.actions[0].evaluation_probability = must(ProbabilityQ32::from_raw(3 * SCALE / 8 - 1));
        step.actions[1].evaluation_probability = must(ProbabilityQ32::from_raw(5 * SCALE / 8 + 1));
    }
    let estimate = must(estimate_sequential(&plan, &[row]));
    let mut weights = vec![1; 122];
    weights.extend([50, 2_500, 125_000, 6_250_000, 312_500_000, 15_625_000_000]);
    assert_eq!(
        (
            estimate.doubly_robust,
            estimate.per_decision_importance_sampling
        ),
        (FixedQ32::ZERO, FixedQ32::ZERO)
    );
    assert_eq!(
        estimate.trajectories,
        vec![TrajectoryEstimate {
            trajectory_id: id("episode"),
            per_decision_importance_sampling: FixedQ32::ZERO,
            doubly_robust: FixedQ32::ZERO,
            cumulative_weights: weights.into_iter().map(FixedQ32::from_raw).collect(),
        }]
    );
    assert!(estimate.depth_support.iter().all(|depth| {
        depth.effective_sample_size == FixedQ32::ONE && depth.positive_weight_trajectories == 1
    }));
}

#[test]
fn positive_prefixes_and_discounts_still_require_wide_reverse_arithmetic() {
    for sign in [-1, 1] {
        let (plan, mut row) = fixture(/*suffix_steps*/ 127, sign);
        row.steps[0].actions[0].behavior_probability =
            must(ProbabilityQ32::from_raw(3 * SCALE / 4));
        row.steps[0].actions[1].behavior_probability = must(ProbabilityQ32::from_raw(SCALE / 4));
        row.steps[0].discount = must(ProbabilityQ32::from_raw(/*raw*/ 1));
        for step in row.steps.iter_mut().skip(1).take(8) {
            step.actions[0].behavior_probability = must(ProbabilityQ32::from_raw(SCALE / 4));
            step.actions[1].behavior_probability = must(ProbabilityQ32::from_raw(3 * SCALE / 4));
            step.actions[0].evaluation_probability = must(ProbabilityQ32::from_raw(SCALE / 8 + 1));
            step.actions[1].evaluation_probability =
                must(ProbabilityQ32::from_raw(7 * SCALE / 8 - 1));
            step.reward = Some(FixedQ32::ZERO);
        }
        for step in row.steps.iter_mut().skip(9).take(113) {
            step.actions[0].behavior_probability = must(ProbabilityQ32::from_raw(SCALE / 4));
            step.actions[1].behavior_probability = must(ProbabilityQ32::from_raw(3 * SCALE / 4));
            step.actions[0].evaluation_probability =
                must(ProbabilityQ32::from_raw(3 * SCALE / 8 - 1));
            step.actions[1].evaluation_probability =
                must(ProbabilityQ32::from_raw(5 * SCALE / 8 + 1));
        }
        // Original per-operation RNE values, not an unrounded IS identity.
        // Both the cumulative cap and ESS below concern quantized weights.
        let estimate = must(estimate_sequential(&plan, &[row]));
        let expected_dr = FixedQ32::from_raw(sign * 1_147_377_616_163_590_771);
        let expected_pdis = FixedQ32::from_raw(sign * 4);
        assert_eq!(
            (
                estimate.doubly_robust,
                estimate.per_decision_importance_sampling
            ),
            (expected_dr, expected_pdis)
        );
        let mut weights = vec![1; 122];
        weights.extend([50, 2_500, 125_000, 6_250_000, 312_500_000, 15_625_000_000]);
        assert_eq!(
            estimate.trajectories,
            vec![TrajectoryEstimate {
                trajectory_id: id("episode"),
                per_decision_importance_sampling: expected_pdis,
                doubly_robust: expected_dr,
                cumulative_weights: weights.into_iter().map(FixedQ32::from_raw).collect(),
            }]
        );
        assert!(estimate.depth_support.iter().all(|depth| {
            depth.effective_sample_size == FixedQ32::ONE && depth.positive_weight_trajectories == 1
        }));
    }
}
