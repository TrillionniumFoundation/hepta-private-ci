use super::*;
use crate::OpeAction;
use pretty_assertions::assert_eq;

const Q: u64 = 1 << 32;

fn must<T, E: fmt::Debug>(value: Result<T, E>) -> T {
    match value {
        Ok(value) => value,
        Err(error) => panic!("unexpected error: {error:?}"),
    }
}

fn id(value: &str) -> StableId {
    must(StableId::new(value))
}

fn probability(raw: u64) -> ProbabilityQ32 {
    must(ProbabilityQ32::from_raw(raw))
}

struct Fixture {
    ope: OpePlan,
    plan: PairedClusterIpsPlanV1,
    candidate: Vec<OpeRow>,
    baseline: Vec<OpeRow>,
    assignments: Vec<ClusterAssignment>,
}

impl Fixture {
    fn estimate(&self) -> Result<PairedClusterIpsEstimateV1, PairedClusterIpsErrorV1> {
        estimate_paired_cluster_ips_v1(
            &self.ope,
            &self.plan,
            &self.candidate,
            &self.baseline,
            &self.assignments,
        )
    }
}

fn fixture() -> Fixture {
    let baseline: Vec<_> = [FixedQ32::ONE, FixedQ32::ZERO]
        .into_iter()
        .enumerate()
        .map(|(index, reward)| OpeRow {
            decision_id: id(&format!("decision-{index}")),
            chosen_action: id("a"),
            complete_candidates: true,
            actions: ["a", "b"]
                .into_iter()
                .map(|name| OpeAction {
                    action_id: id(name),
                    behavior_probability: probability(Q / 2),
                    evaluation_probability: probability(Q / 2),
                    predicted_outcome: FixedQ32::ZERO,
                })
                .collect(),
            finalized_outcome: Some(reward),
            outcome_observed_at: 1,
            outcome_evidence: Digest32::of_bytes(b"observed-reward"),
            outcome_model_evidence: Digest32::of_bytes(b"independent-zero-model"),
        })
        .collect();
    let mut candidate = baseline.clone();
    for row in &mut candidate {
        row.actions[0].evaluation_probability = probability(5 * Q / 8);
        row.actions[1].evaluation_probability = probability(3 * Q / 8);
    }
    let assignments = baseline
        .iter()
        .enumerate()
        .map(|(index, row)| ClusterAssignment {
            decision_id: row.decision_id.clone(),
            cluster_id: id(&format!("cluster-{index}")),
        })
        .collect();
    Fixture {
        ope: OpePlan {
            plan_digest: Digest32::of_bytes(b"frozen-point-plan"),
            outcome_watermark: 10,
            minimum_rows: 2,
            minimum_ess: FixedQ32::ONE,
            maximum_weight: FixedQ32::from_raw(2 << 32),
        },
        plan: PairedClusterIpsPlanV1 {
            confidence: ClusterConfidencePlan {
                plan_digest: Digest32::of_bytes(b"frozen-paired-plan"),
                assumptions_digest: Digest32::of_bytes(b"declared-external-assumptions"),
                family_alpha_ppm: 50_000,
                simultaneous_comparisons: 1,
                minimum_clusters: 2,
            },
            maximum_policy_shift: probability(Q / 4),
        },
        candidate,
        baseline,
        assignments,
    }
}

#[test]
fn hand_computed_paired_point_retains_both_point_reports() {
    let f = fixture();
    let result = must(f.estimate());
    assert_eq!(
        (
            result.candidate.ips.raw(),
            result.baseline.ips.raw(),
            result.paired_difference.raw()
        ),
        (5 << 29, 1 << 31, 1 << 29),
    );
    assert_eq!(result.candidate, must(estimate_ope(&f.ope, &f.candidate)));
    assert_eq!(result.baseline, must(estimate_ope(&f.ope, &f.baseline)));
    assert_eq!(
        (
            result.cluster_count,
            result.largest_cluster_rows,
            result.authority
        ),
        (2, 1, AuthorityPosture::DENY_ALL)
    );
    // Public-path plumbing: 2D=Q/2, n=2, sum(n_g^2)=2 and ceil(log2(40))=6.
    let center = i128::from(result.paired_difference.raw());
    let left = center - i128::from(result.difference_interval.lower.raw());
    let right = i128::from(result.difference_interval.upper.raw()) - center;
    assert_eq!(left, right);
    let outward = must(u128::try_from(right - 8));
    let numerator = u128::from(Q / 2).pow(2) * 6 * 2;
    assert!(outward.pow(2) * 8 >= numerator);
    assert!((outward - 1).pow(2) * 8 < numerator);
}

#[test]
fn direct_signed_subunit_rounding_uses_known_rational_answers() {
    // Exact contributions are -1/3, -2/3, -1/2 and -3/2 raw units.
    for (m, reward, expected) in [(3, 1, 0), (3, 2, -1), (2, 1, 0), (2, 3, -2)] {
        let mut f = fixture();
        f.plan.maximum_policy_shift = probability(Q);
        for row in f.candidate.iter_mut().chain(&mut f.baseline) {
            row.chosen_action = id("b");
            row.finalized_outcome = Some(FixedQ32::from_raw(reward));
            for (action, raw) in row.actions.iter_mut().zip([Q - m, m]) {
                action.behavior_probability = probability(raw);
                action.evaluation_probability = probability(raw);
            }
        }
        for row in &mut f.candidate {
            row.actions[0].evaluation_probability = probability(Q - m + 1);
            row.actions[1].evaluation_probability = probability(m - 1);
        }
        assert_eq!(must(f.estimate()).paired_difference.raw(), expected);
        std::mem::swap(&mut f.candidate, &mut f.baseline);
        assert_eq!(must(f.estimate()).paired_difference.raw(), -expected);
    }
}

#[test]
fn zero_bound_is_exact_but_zero_observed_differences_do_not_fit_the_bound() {
    let mut f = fixture();
    f.candidate = f.baseline.clone();
    let nonzero_bound = must(f.estimate());
    assert!(nonzero_bound.difference_interval.lower < FixedQ32::ZERO);
    assert!(nonzero_bound.difference_interval.upper > FixedQ32::ZERO);
    f.plan.maximum_policy_shift = probability(0);
    let zero_bound = must(f.estimate());
    assert_eq!(zero_bound.paired_difference, FixedQ32::ZERO);
    assert_eq!(
        zero_bound.difference_interval,
        OpeInterval {
            lower: FixedQ32::ZERO,
            upper: FixedQ32::ZERO
        }
    );
    assert_ne!(zero_bound.evidence_digest, nonzero_bound.evidence_digest);
}

#[test]
fn each_event_and_logging_mismatch_is_rejected_after_point_validation() {
    for case in 0..7 {
        let mut f = fixture();
        let row = &mut f.baseline[0];
        match case {
            0 => row.finalized_outcome = Some(FixedQ32::ZERO),
            1 => row.outcome_observed_at = 2,
            2 => row.outcome_evidence = Digest32::of_bytes(b"different-event"),
            3 => row.chosen_action = id("b"),
            4 => row.decision_id = id("different-decision"),
            5 => row.actions[1].action_id = id("different-action"),
            6 => {
                row.actions[0].behavior_probability = probability(Q / 2 + 1);
                row.actions[1].behavior_probability = probability(Q / 2 - 1);
            }
            _ => unreachable!(),
        }
        must(estimate_ope(&f.ope, &f.baseline));
        assert_eq!(
            f.estimate(),
            Err(PairedClusterIpsErrorV1::Pairing),
            "case {case}"
        );
    }
}

#[test]
fn one_unit_distribution_tolerance_is_not_inherited_by_paired_core() {
    for case in 0..4 {
        let mut f = fixture();
        f.plan.maximum_policy_shift = probability(Q);
        match case {
            0 => f.candidate[0].actions[0].evaluation_probability = probability(5 * Q / 8 + 1),
            1 => f.candidate[0].actions[0].evaluation_probability = probability(5 * Q / 8 - 1),
            2 => f.baseline[0].actions[0].evaluation_probability = probability(Q / 2 + 1),
            3 => {
                f.candidate[0].actions[0].behavior_probability = probability(Q / 2 + 1);
                f.baseline[0].actions[0].behavior_probability = probability(Q / 2 + 1);
            }
            _ => unreachable!(),
        }
        must(estimate_ope(&f.ope, &f.candidate));
        must(estimate_ope(&f.ope, &f.baseline));
        assert_eq!(
            f.estimate(),
            Err(PairedClusterIpsErrorV1::ExactDistribution),
            "case {case}"
        );
    }
}

#[test]
fn unchosen_action_must_satisfy_the_frozen_difference_envelope() {
    let mut f = fixture();
    for row in f.candidate.iter_mut().chain(&mut f.baseline) {
        for (action, raw) in row.actions.iter_mut().zip([3 * Q / 4, Q / 4]) {
            action.behavior_probability = probability(raw);
            action.evaluation_probability = probability(raw);
        }
    }
    for row in &mut f.candidate {
        row.actions[0].evaluation_probability = probability(7 * Q / 8);
        row.actions[1].evaluation_probability = probability(Q / 8);
    }
    // The chosen ratio difference is 1/6, but the unchosen one is -1/2.
    must(estimate_ope(&f.ope, &f.candidate));
    assert_eq!(f.estimate(), Err(PairedClusterIpsErrorV1::PolicyDifference));
}

#[test]
fn every_decision_requires_one_assignment_and_enough_clusters() {
    let mut f = fixture();
    f.assignments[1] = f.assignments[0].clone();
    assert_eq!(
        f.estimate(),
        Err(PairedClusterIpsErrorV1::Confidence(
            ClusterConfidenceError::DuplicateAssignment
        ))
    );
    let mut f = fixture();
    f.assignments[1].decision_id = id("unobserved-decision");
    assert_eq!(
        f.estimate(),
        Err(PairedClusterIpsErrorV1::Confidence(
            ClusterConfidenceError::AssignmentMismatch
        ))
    );
    let mut f = fixture();
    f.assignments[1].cluster_id = f.assignments[0].cluster_id.clone();
    assert_eq!(
        f.estimate(),
        Err(PairedClusterIpsErrorV1::Confidence(
            ClusterConfidenceError::InsufficientClusters
        ))
    );
}

#[test]
fn all_output_fields_are_invariant_to_row_action_and_assignment_order() {
    let mut f = fixture();
    let expected = must(f.estimate());
    f.candidate.reverse();
    f.assignments.reverse();
    for row in f.candidate.iter_mut().chain(&mut f.baseline) {
        row.actions.reverse();
    }
    assert_eq!(must(f.estimate()), expected);
}

#[test]
fn separate_prediction_models_do_not_change_the_paired_ips_value() {
    let mut f = fixture();
    let original = must(f.estimate());
    for row in &mut f.baseline {
        row.outcome_model_evidence = Digest32::of_bytes(b"different-independent-model");
        for action in &mut row.actions {
            action.predicted_outcome = FixedQ32::from_raw(1 << 31);
        }
    }
    let changed = must(f.estimate());
    assert_eq!(
        (changed.paired_difference, changed.difference_interval),
        (original.paired_difference, original.difference_interval)
    );
    assert_ne!(changed.evidence_digest, original.evidence_digest);
}

#[test]
fn outward_radius_meets_independent_integer_inequalities_at_boundaries() {
    for bound in [1_u128, u128::from(Q / 4), u128::from(Q)] {
        for log_upper in [5_u128, 6, 31] {
            for (count, squares) in [(2_u128, 2_u128), (4, 10), (1_000_000, 500_000_000_000)] {
                let radius = must(super::super::radius(2 * bound, log_upper, squares, count));
                let outward = must(u128::try_from(radius - 8));
                let numerator = (2 * bound).pow(2) * log_upper * squares;
                let denominator = 2 * count.pow(2);
                assert!(outward.pow(2) * denominator >= numerator);
                assert!((outward - 1).pow(2) * denominator < numerator);
            }
        }
    }
}
