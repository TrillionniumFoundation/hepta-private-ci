use std::fmt::Debug;

use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;

use super::canonical_evaluation_policy_digest;
use super::canonical_scalarization_digest;
use super::evaluate_candidates_with_policy;
use super::legacy_evaluation_policy;
use crate::AggregationOperator;
use crate::AxisDirection;
use crate::AxisLimit;
use crate::AxisValue;
use crate::CandidateRejectionReason;
use crate::ContributionSet;
use crate::EvaluationDisposition;
use crate::FeasibilityPosture;
use crate::NduError;
use crate::NduEvaluationReceipt;
use crate::RejectedCandidate;
use crate::RequiredOrganSet;
use crate::ScalarizationProfile;
use crate::UtilityContribution;
use crate::UtilityProfile;

#[allow(
    deprecated,
    reason = "exercises the retained V1 compatibility entry point"
)]
fn evaluate_candidates(
    contributions: ContributionSet,
    profile: UtilityProfile,
    scalarization: Option<ScalarizationProfile>,
) -> Result<NduEvaluationReceipt, NduError> {
    super::evaluate_candidates(contributions, profile, scalarization)
}

fn must<T, E: Debug>(result: Result<T, E>) -> T {
    match result {
        Ok(value) => value,
        Err(error) => panic!("unexpected error: {error:?}"),
    }
}

fn must_err<T: Debug, E>(result: Result<T, E>) -> E {
    match result {
        Err(error) => error,
        Ok(value) => panic!("expected error, received value: {value:?}"),
    }
}

fn must_some<T>(value: Option<T>, label: &str) -> T {
    match value {
        Some(value) => value,
        None => panic!("missing {label}"),
    }
}

fn id(value: &str) -> StableId {
    must(StableId::new(value))
}

fn q32(value: i64) -> FixedQ32 {
    FixedQ32::from_raw(value << 32)
}

fn contribution_from(
    candidate: &str,
    organ: &str,
    success: i64,
    latency: i64,
) -> UtilityContribution {
    UtilityContribution {
        candidate_id: id(candidate),
        organ_id: id(organ),
        objective_digest: Digest32::of_bytes(b"objective"),
        generation: must(Generation::new(/*value*/ 1)),
        feasibility: FeasibilityPosture::Feasible,
        utility: vec![
            AxisValue {
                axis: id("success"),
                value: q32(success),
            },
            AxisValue {
                axis: id("latency"),
                value: q32(latency),
            },
        ],
        risk: vec![AxisValue {
            axis: id("privacy-risk"),
            value: FixedQ32::ZERO,
        }],
        resource: vec![AxisValue {
            axis: id("compute"),
            value: q32(/*value*/ 1),
        }],
        uncertainty: vec![
            AxisValue {
                axis: id("success"),
                value: FixedQ32::ZERO,
            },
            AxisValue {
                axis: id("latency"),
                value: FixedQ32::ZERO,
            },
        ],
        support_digest: Digest32::of_bytes(format!("{candidate}:{organ}").as_bytes()),
    }
}

fn contribution(candidate: &str, success: i64, latency: i64) -> UtilityContribution {
    contribution_from(candidate, "planner", success, latency)
}

fn profile() -> UtilityProfile {
    UtilityProfile {
        profile_id: id("utility-v1"),
        axis_registry_digest: Digest32::of_bytes(b"utility-v1-axis-registry"),
        normalization_manifest_digest: Digest32::of_bytes(b"utility-v1-normalization"),
        dimensions: vec![
            (id("success"), AxisDirection::Maximize),
            (id("latency"), AxisDirection::Minimize),
        ],
        risk_ceilings: vec![AxisLimit {
            axis: id("privacy-risk"),
            maximum: FixedQ32::ZERO,
        }],
        resource_ceilings: vec![AxisLimit {
            axis: id("compute"),
            maximum: q32(/*value*/ 10),
        }],
        required_organs: RequiredOrganSet {
            organ_ids: vec![id("planner")],
        },
    }
}

fn set(contributions: Vec<UtilityContribution>) -> ContributionSet {
    ContributionSet {
        objective_digest: Digest32::of_bytes(b"objective"),
        generation: must(Generation::new(/*value*/ 1)),
        contributions,
    }
}

#[test]
fn hard_violation_is_filtered_before_utility() {
    let abstain = contribution("abstain", /*success*/ 0, /*latency*/ 0);
    let mut unsafe_candidate = contribution(
        "unsafe-high-score",
        /*success*/ 100,
        /*latency*/ 0,
    );
    unsafe_candidate.feasibility = FeasibilityPosture::HardConstraintViolation;

    let receipt = must(evaluate_candidates(
        set(vec![abstain, unsafe_candidate]),
        profile(),
        /*scalarization*/ None,
    ));

    assert_eq!(
        receipt.disposition,
        EvaluationDisposition::InfeasibleExplicitAbstain
    );
    assert_eq!(receipt.advisory_recommendation, Some(id("abstain")));
    assert_eq!(receipt.rejected_candidates.len(), 1);
}

#[test]
fn non_dominated_candidates_without_scalarization_require_slow_path() {
    let receipt = must(evaluate_candidates(
        set(vec![
            contribution("abstain", /*success*/ 0, /*latency*/ 0),
            contribution("fast", /*success*/ 1, /*latency*/ 1),
            contribution("accurate", /*success*/ 2, /*latency*/ 2),
        ]),
        profile(),
        /*scalarization*/ None,
    ));

    assert_eq!(
        receipt.disposition,
        EvaluationDisposition::ParetoSetRequiresSlowPath
    );
    assert_eq!(receipt.advisory_recommendation, None);
    assert_eq!(receipt.pareto_frontier.len(), 3);
}

#[test]
fn registered_scalarization_produces_advisory_recommendation() {
    let scalarization = ScalarizationProfile {
        profile_id: id("weights-v1"),
        weights: vec![
            AxisValue {
                axis: id("success"),
                value: FixedQ32::ONE,
            },
            AxisValue {
                axis: id("latency"),
                value: FixedQ32::ZERO,
            },
        ],
    };
    let receipt = must(evaluate_candidates(
        set(vec![
            contribution("abstain", /*success*/ 0, /*latency*/ 0),
            contribution("fast", /*success*/ 1, /*latency*/ 1),
            contribution("accurate", /*success*/ 2, /*latency*/ 2),
        ]),
        profile(),
        Some(scalarization),
    ));

    assert_eq!(
        receipt.disposition,
        EvaluationDisposition::ScalarizedRecommendation
    );
    assert_eq!(receipt.advisory_recommendation, Some(id("accurate")));
    assert!(receipt.scalarization_profile_digest.is_some());
}

#[test]
fn missing_required_contribution_is_not_treated_as_zero() {
    let mut required = profile();
    required.required_organs.organ_ids.push(id("risk-observer"));

    let error = must_err(evaluate_candidates(
        set(vec![contribution(
            "abstain", /*success*/ 0, /*latency*/ 0,
        )]),
        required,
        /*scalarization*/ None,
    ));

    assert_eq!(error.code(), "NDU-E003");
}

#[test]
fn infeasible_abstain_is_rejected_before_any_recommendation() {
    let mut abstain = contribution("abstain", /*success*/ 0, /*latency*/ 0);
    abstain.feasibility = FeasibilityPosture::HardConstraintViolation;

    let error = must_err(evaluate_candidates(
        set(vec![
            abstain,
            contribution("safe", /*success*/ 1, /*latency*/ 1),
        ]),
        profile(),
        /*scalarization*/ None,
    ));

    assert_eq!(error.code(), "NDU-E005");
}

#[test]
fn scalarization_digest_is_computed_from_canonical_inputs() {
    let first = ScalarizationProfile {
        profile_id: id("weights-v1"),
        weights: vec![
            AxisValue {
                axis: id("success"),
                value: FixedQ32::ONE,
            },
            AxisValue {
                axis: id("latency"),
                value: FixedQ32::ZERO,
            },
        ],
    };
    let mut reordered = first.clone();
    reordered.weights.reverse();

    assert_eq!(
        must(canonical_scalarization_digest(&first)),
        must(canonical_scalarization_digest(&reordered))
    );
}

#[test]
fn policy_selects_axis_specific_aggregation_instead_of_implicit_sum() {
    let mut profile = profile();
    profile.required_organs.organ_ids.push(id("observer"));
    let mut policy = must(legacy_evaluation_policy(&profile));
    must_some(
        policy
            .utility_rules
            .iter_mut()
            .find(|rule| rule.axis == id("success")),
        "success rule",
    )
    .operator = AggregationOperator::Maximum;
    let receipt = must(evaluate_candidates_with_policy(
        set(vec![
            contribution_from("abstain", "planner", /*success*/ 0, /*latency*/ 0),
            contribution_from(
                "abstain", "observer", /*success*/ 0, /*latency*/ 0,
            ),
            contribution_from("work", "planner", /*success*/ 1, /*latency*/ 0),
            contribution_from("work", "observer", /*success*/ 2, /*latency*/ 0),
        ]),
        profile,
        /*scalarization*/ None,
        policy,
    ));
    let work = must_some(
        receipt
            .base
            .evaluated_candidates
            .iter()
            .find(|candidate| candidate.candidate_id == id("work")),
        "work candidate",
    );
    let success = must_some(
        work.utility
            .iter()
            .find(|value| value.axis == id("success")),
        "success axis",
    );

    assert_eq!(success.value, q32(/*value*/ 2));
    assert!(!receipt.evaluation_policy_digest.is_zero());
    assert!(!receipt.evaluation_digest_v2.is_zero());
}

#[test]
fn require_equal_aggregation_rejects_conflicting_owners() {
    let mut profile = profile();
    profile.required_organs.organ_ids.push(id("observer"));
    let mut policy = must(legacy_evaluation_policy(&profile));
    must_some(
        policy
            .utility_rules
            .iter_mut()
            .find(|rule| rule.axis == id("success")),
        "success rule",
    )
    .operator = AggregationOperator::RequireEqual;

    let error = must_err(evaluate_candidates_with_policy(
        set(vec![
            contribution_from("abstain", "planner", /*success*/ 0, /*latency*/ 0),
            contribution_from(
                "abstain", "observer", /*success*/ 0, /*latency*/ 0,
            ),
            contribution_from("work", "planner", /*success*/ 1, /*latency*/ 0),
            contribution_from("work", "observer", /*success*/ 2, /*latency*/ 0),
        ]),
        profile,
        /*scalarization*/ None,
        policy,
    ));

    assert_eq!(error.code(), "NDU-E004");
}

#[test]
fn pareto_tolerance_is_digest_bound_and_changes_dominance() {
    let profile = profile();
    let contributions = vec![
        contribution("abstain", /*success*/ 0, /*latency*/ 0),
        contribution("near", /*success*/ 1, /*latency*/ 0),
        contribution("better", /*success*/ 2, /*latency*/ 0),
    ];
    let exact = must(evaluate_candidates(
        set(contributions.clone()),
        profile.clone(),
        /*scalarization*/ None,
    ));
    assert_eq!(exact.pareto_frontier.len(), 1);

    let mut policy = must(legacy_evaluation_policy(&profile));
    must_some(
        policy
            .pareto_absolute_tolerances
            .iter_mut()
            .find(|value| value.axis == id("success")),
        "success tolerance",
    )
    .value = q32(/*value*/ 1);
    let tolerant = must(evaluate_candidates_with_policy(
        set(contributions),
        profile,
        /*scalarization*/ None,
        policy,
    ));

    assert_eq!(tolerant.base.pareto_frontier.len(), 2);
    assert_eq!(
        tolerant.base.disposition,
        EvaluationDisposition::ParetoSetRequiresSlowPath
    );
}

#[test]
fn policy_digest_is_permutation_invariant() {
    let profile = profile();
    let first = must(legacy_evaluation_policy(&profile));
    let mut reordered = first.clone();
    reordered.utility_rules.reverse();
    reordered.risk_rules.reverse();
    reordered.resource_rules.reverse();
    reordered.uncertainty_rules.reverse();
    reordered.pareto_absolute_tolerances.reverse();

    assert_eq!(
        must(canonical_evaluation_policy_digest(&profile, &first)),
        must(canonical_evaluation_policy_digest(&profile, &reordered))
    );
}

#[test]
fn missing_uncertainty_axis_is_unavailable() {
    let abstain = contribution("abstain", /*success*/ 0, /*latency*/ 0);
    let mut work = contribution("work", /*success*/ 1, /*latency*/ 1);
    work.uncertainty.retain(|value| value.axis == id("success"));

    let error = must_err(evaluate_candidates(
        set(vec![abstain, work]),
        profile(),
        /*scalarization*/ None,
    ));
    assert_eq!(error.code(), "NDU-E004");
}

#[test]
fn missing_abstain_precedes_candidate_admission_errors() {
    let mut work = contribution("work", /*success*/ 1, /*latency*/ 1);
    work.feasibility = FeasibilityPosture::HardConstraintViolation;
    work.utility.clear();
    work.uncertainty.clear();
    let error = must_err(evaluate_candidates(
        set(vec![work]),
        profile(),
        /*scalarization*/ None,
    ));
    assert_eq!(error, NduError::MissingAbstainCandidate);
}

#[test]
fn later_candidate_axis_error_precedes_final_infeasible_abstain() {
    let mut abstain = contribution("abstain", /*success*/ 0, /*latency*/ 0);
    abstain.feasibility = FeasibilityPosture::HardConstraintViolation;
    let mut work = contribution("work", /*success*/ 1, /*latency*/ 1);
    work.uncertainty.clear();
    let error = must_err(evaluate_candidates(
        set(vec![abstain, work]),
        profile(),
        /*scalarization*/ None,
    ));
    assert_eq!(
        error,
        NduError::MissingAxis {
            candidate: "work".to_owned(),
            axis: "uncertainty:latency".to_owned(),
        }
    );
}

#[test]
fn all_candidate_rejection_reasons_survive_missing_utility_and_uncertainty() {
    let abstain = contribution("abstain", /*success*/ 0, /*latency*/ 0);
    let mut work = contribution("work", /*success*/ 1, /*latency*/ 1);
    work.feasibility = FeasibilityPosture::HardConstraintViolation;
    work.risk[0].value = q32(/*value*/ 1);
    work.resource[0].value = q32(/*value*/ 11);
    work.utility.clear();
    work.uncertainty.clear();
    let receipt = must(evaluate_candidates(
        set(vec![abstain, work]),
        profile(),
        /*scalarization*/ None,
    ));
    assert_eq!(
        receipt.rejected_candidates,
        vec![RejectedCandidate {
            candidate_id: id("work"),
            reasons: vec![
                CandidateRejectionReason::HardConstraintViolation,
                CandidateRejectionReason::RiskCeilingExceeded,
                CandidateRejectionReason::ResourceCeilingExceeded
            ],
        }]
    );
}

#[test]
fn candidate_support_digest_binds_organ_and_contribution_semantics() {
    let mut open_profile = profile();
    open_profile.required_organs.organ_ids.clear();
    let first = must(evaluate_candidates(
        set(vec![
            contribution("abstain", /*success*/ 0, /*latency*/ 0),
            contribution("work", /*success*/ 1, /*latency*/ 1),
        ]),
        open_profile.clone(),
        /*scalarization*/ None,
    ));
    let first_support = must_some(
        first
            .evaluated_candidates
            .iter()
            .find(|candidate| candidate.candidate_id == id("work")),
        "work candidate",
    )
    .support_digest;

    let mut changed = contribution("work", /*success*/ 1, /*latency*/ 1);
    changed.organ_id = id("other-organ");
    let second = must(evaluate_candidates(
        set(vec![
            contribution("abstain", /*success*/ 0, /*latency*/ 0),
            changed,
        ]),
        open_profile,
        /*scalarization*/ None,
    ));
    let second_support = must_some(
        second
            .evaluated_candidates
            .iter()
            .find(|candidate| candidate.candidate_id == id("work")),
        "work candidate",
    )
    .support_digest;

    assert_ne!(first_support, second_support);
}

#[test]
fn invalid_scalarization_rejects_singleton_and_abstain_only_frontiers() {
    for contributions in [
        vec![contribution(
            "abstain", /*success*/ 0, /*latency*/ 0,
        )],
        vec![
            contribution("abstain", /*success*/ 0, /*latency*/ 0),
            contribution("work", /*success*/ 2, /*latency*/ 0),
        ],
    ] {
        let utility = profile();
        let policy = must(legacy_evaluation_policy(&utility));
        let invalid = ScalarizationProfile {
            profile_id: id("invalid-weights"),
            weights: vec![],
        };
        assert_eq!(
            evaluate_candidates_with_policy(set(contributions), utility, Some(invalid), policy),
            Err(crate::NduError::IncompleteScalarization),
        );
    }
}

#[test]
fn real_evaluation_records_rejections_and_quarantine_observations() {
    let before = crate::operational_metrics_snapshot_v1();
    let mut unsafe_candidate =
        contribution("unsafe-observed", /*success*/ 100, /*latency*/ 0);
    unsafe_candidate.feasibility = FeasibilityPosture::HardConstraintViolation;
    must(evaluate_candidates_with_policy(
        set(vec![
            contribution("abstain", /*success*/ 0, /*latency*/ 0),
            unsafe_candidate,
        ]),
        profile(),
        /*scalarization*/ None,
        must(legacy_evaluation_policy(&profile())),
    ));
    let mut malformed = contribution("malformed-observed", /*success*/ 1, /*latency*/ 1);
    malformed.support_digest = Digest32::ZERO;
    let quarantined = must(crate::evaluate_candidates_with_quarantine(
        set(vec![
            contribution("abstain", /*success*/ 0, /*latency*/ 0),
            malformed,
        ]),
        &profile(),
        &must(legacy_evaluation_policy(&profile())),
        /*scalarization*/ None,
    ));
    assert_eq!(quarantined.quarantined_candidates.len(), 1);
    let after = crate::operational_metrics_snapshot_v1();
    assert!(after.evaluation_count >= before.evaluation_count + 2);
    assert!(after.candidate_rejections > before.candidate_rejections);
    assert!(after.candidate_quarantines > before.candidate_quarantines);
    assert!(after.evaluation_latency_micros_total >= before.evaluation_latency_micros_total);
}

#[test]
fn pareto_matches_independent_grid_oracle_and_input_permutations() {
    let grid: Vec<(i64, i64)> = (-1..=1)
        .flat_map(|x| (-1..=1).map(move |y| (x, y)))
        .collect();
    for a in &grid {
        for b in &grid {
            for c in &grid {
                let values = [(0, 0), *a, *b, *c];
                let names = ["abstain", "a", "b", "c"];
                for tolerance in [0, 1] {
                    let expected: Vec<_> = (0..4)
                        .filter(|&i| {
                            !(0..4).any(|j| {
                                let (ix, iy) = values[i];
                                let (jx, jy) = values[j];
                                jx >= ix && jy <= iy && (jx - ix > tolerance || iy - jy > tolerance)
                            })
                        })
                        .map(|i| id(names[i]))
                        .collect();
                    let mut expected = expected;
                    expected.sort();
                    let profile = profile();
                    let mut policy = must(legacy_evaluation_policy(&profile));
                    for axis in &mut policy.pareto_absolute_tolerances {
                        axis.value = q32(tolerance);
                    }
                    let rows: Vec<_> = (0..4)
                        .map(|i| contribution(names[i], values[i].0, values[i].1))
                        .collect();
                    let forward = must(evaluate_candidates_with_policy(
                        set(rows.clone()),
                        profile.clone(),
                        /*scalarization*/ None,
                        policy.clone(),
                    ));
                    let reverse = must(evaluate_candidates_with_policy(
                        set(rows.into_iter().rev().collect()),
                        profile,
                        /*scalarization*/ None,
                        policy,
                    ));
                    assert_eq!(forward, reverse);
                    let mut actual: Vec<_> = forward
                        .base
                        .pareto_frontier
                        .iter()
                        .map(|candidate| candidate.candidate_id.clone())
                        .collect();
                    actual.sort();
                    assert_eq!(actual, expected);
                }
            }
        }
    }
}

#[test]
fn negative_nonutility_observations_cannot_be_hidden_by_aggregation() {
    let mut negative_risk =
        contribution_from("work", "observer", /*success*/ 1, /*latency*/ 0);
    negative_risk.risk[0].value = FixedQ32::from_raw(-1);
    let mut negative_resource =
        contribution_from("work", "observer", /*success*/ 1, /*latency*/ 0);
    negative_resource.resource[0].value = FixedQ32::from_raw(-1);
    let mut negative_uncertainty =
        contribution_from("work", "observer", /*success*/ 1, /*latency*/ 0);
    negative_uncertainty.uncertainty[0].value = FixedQ32::from_raw(-1);

    for (field, axis, negative) in [
        ("risk", "privacy-risk", negative_risk),
        ("resource", "compute", negative_resource),
        ("uncertainty", "success", negative_uncertainty),
    ] {
        let mut profile = profile();
        profile.required_organs.organ_ids.push(id("observer"));
        profile.risk_ceilings[0].maximum = q32(/*value*/ 10);
        let mut positive =
            contribution_from("work", "planner", /*success*/ 1, /*latency*/ 0);
        for value in positive
            .risk
            .iter_mut()
            .chain(&mut positive.resource)
            .chain(&mut positive.uncertainty)
        {
            value.value = q32(/*value*/ 1);
        }
        for operator in [AggregationOperator::Sum, AggregationOperator::Maximum] {
            let mut policy = must(legacy_evaluation_policy(&profile));
            for rule in policy
                .risk_rules
                .iter_mut()
                .chain(&mut policy.resource_rules)
                .chain(&mut policy.uncertainty_rules)
            {
                rule.operator = operator;
            }
            for work_rows in [
                [positive.clone(), negative.clone()],
                [negative.clone(), positive.clone()],
            ] {
                let mut contributions = vec![
                    contribution_from("abstain", "planner", /*success*/ 0, /*latency*/ 0),
                    contribution_from(
                        "abstain", "observer", /*success*/ 0, /*latency*/ 0,
                    ),
                ];
                contributions.extend(work_rows);
                let error = must_err(evaluate_candidates_with_policy(
                    set(contributions),
                    profile.clone(),
                    /*scalarization*/ None,
                    policy.clone(),
                ));
                assert_eq!(
                    error,
                    NduError::NegativeContributionValue {
                        candidate: "work".to_owned(),
                        organ: "observer".to_owned(),
                        field,
                        axis: axis.to_owned(),
                    }
                );
                assert_eq!(error.code(), "NDU-E004");
            }
        }
    }
}

#[test]
fn nonnegative_axes_preserve_zero_large_values_and_signed_utility() {
    for nonnegative in [FixedQ32::ZERO, q32(/*value*/ 2)] {
        let mut profile = profile();
        profile.risk_ceilings[0].maximum = q32(/*value*/ 2);
        profile.resource_ceilings[0].maximum = q32(/*value*/ 2);
        let policy = must(legacy_evaluation_policy(&profile));
        let mut abstain = contribution("abstain", /*success*/ -2, /*latency*/ 0);
        let mut work = contribution("work", /*success*/ -1, /*latency*/ -1);
        for row in [&mut abstain, &mut work] {
            for value in row
                .risk
                .iter_mut()
                .chain(&mut row.resource)
                .chain(&mut row.uncertainty)
            {
                value.value = nonnegative;
            }
        }
        let mut expected_work = work.clone();
        expected_work.utility.sort();
        expected_work.uncertainty.sort();
        let receipt = must(evaluate_candidates_with_policy(
            set(vec![abstain, work]),
            profile,
            /*scalarization*/ None,
            policy,
        ));
        assert_eq!(receipt.base.advisory_recommendation, Some(id("work")));
        assert!(receipt.base.rejected_candidates.is_empty());
        let evaluated_work = must_some(
            receipt
                .base
                .evaluated_candidates
                .iter()
                .find(|candidate| candidate.candidate_id == id("work")),
            "work candidate",
        );
        assert_eq!(
            (
                &evaluated_work.utility,
                &evaluated_work.risk,
                &evaluated_work.resource,
                &evaluated_work.uncertainty,
            ),
            (
                &expected_work.utility,
                &expected_work.risk,
                &expected_work.resource,
                &expected_work.uncertainty,
            )
        );
    }
}
