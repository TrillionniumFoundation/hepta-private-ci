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
use crate::ContributionSet;
use crate::EvaluationDisposition;
use crate::FeasibilityPosture;
use crate::NduError;
use crate::NduEvaluationReceipt;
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
            value: q32(1),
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
            maximum: q32(10),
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
    let abstain = contribution("abstain", 0, 0);
    let mut unsafe_candidate = contribution("unsafe-high-score", 100, 0);
    unsafe_candidate.feasibility = FeasibilityPosture::HardConstraintViolation;

    let receipt = must(evaluate_candidates(
        set(vec![abstain, unsafe_candidate]),
        profile(),
        None,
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
            contribution("abstain", 0, 0),
            contribution("fast", 1, 1),
            contribution("accurate", 2, 2),
        ]),
        profile(),
        None,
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
            contribution("abstain", 0, 0),
            contribution("fast", 1, 1),
            contribution("accurate", 2, 2),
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
        set(vec![contribution("abstain", 0, 0)]),
        required,
        None,
    ));

    assert_eq!(error.code(), "NDU-E003");
}

#[test]
fn infeasible_abstain_is_rejected_before_any_recommendation() {
    let mut abstain = contribution("abstain", 0, 0);
    abstain.feasibility = FeasibilityPosture::HardConstraintViolation;

    let error = must_err(evaluate_candidates(
        set(vec![abstain, contribution("safe", 1, 1)]),
        profile(),
        None,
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
            contribution_from("abstain", "planner", 0, 0),
            contribution_from("abstain", "observer", 0, 0),
            contribution_from("work", "planner", 1, 0),
            contribution_from("work", "observer", 2, 0),
        ]),
        profile,
        None,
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

    assert_eq!(success.value, q32(2));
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
            contribution_from("abstain", "planner", 0, 0),
            contribution_from("abstain", "observer", 0, 0),
            contribution_from("work", "planner", 1, 0),
            contribution_from("work", "observer", 2, 0),
        ]),
        profile,
        None,
        policy,
    ));

    assert_eq!(error.code(), "NDU-E004");
}

#[test]
fn pareto_tolerance_is_digest_bound_and_changes_dominance() {
    let profile = profile();
    let contributions = vec![
        contribution("abstain", 0, 0),
        contribution("near", 1, 0),
        contribution("better", 2, 0),
    ];
    let exact = must(evaluate_candidates(
        set(contributions.clone()),
        profile.clone(),
        None,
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
    .value = q32(1);
    let tolerant = must(evaluate_candidates_with_policy(
        set(contributions),
        profile,
        None,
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
    let abstain = contribution("abstain", 0, 0);
    let mut work = contribution("work", 1, 1);
    work.uncertainty.retain(|value| value.axis == id("success"));

    let error = must_err(evaluate_candidates(
        set(vec![abstain, work]),
        profile(),
        None,
    ));
    assert_eq!(error.code(), "NDU-E004");
}

#[test]
fn negative_nonutility_observations_cannot_be_hidden_by_aggregation() {
    let mut negative_risk = contribution_from("work", "observer", 1, 0);
    negative_risk.risk[0].value = FixedQ32::from_raw(-1);
    let mut negative_resource = contribution_from("work", "observer", 1, 0);
    negative_resource.resource[0].value = FixedQ32::from_raw(-1);
    let mut negative_uncertainty = contribution_from("work", "observer", 1, 0);
    negative_uncertainty.uncertainty[0].value = FixedQ32::from_raw(-1);

    for (field, axis, negative) in [
        ("risk", "privacy-risk", negative_risk),
        ("resource", "compute", negative_resource),
        ("uncertainty", "success", negative_uncertainty),
    ] {
        let mut profile = profile();
        profile.required_organs.organ_ids.push(id("observer"));
        profile.risk_ceilings[0].maximum = q32(10);
        let mut positive = contribution_from("work", "planner", 1, 0);
        for value in positive
            .risk
            .iter_mut()
            .chain(&mut positive.resource)
            .chain(&mut positive.uncertainty)
        {
            value.value = q32(1);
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
                    contribution_from("abstain", "planner", 0, 0),
                    contribution_from("abstain", "observer", 0, 0),
                ];
                contributions.extend(work_rows);
                let error = must_err(evaluate_candidates_with_policy(
                    set(contributions),
                    profile.clone(),
                    None,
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
    for nonnegative in [FixedQ32::ZERO, q32(2)] {
        let mut profile = profile();
        profile.risk_ceilings[0].maximum = q32(2);
        profile.resource_ceilings[0].maximum = q32(2);
        let policy = must(legacy_evaluation_policy(&profile));
        let mut abstain = contribution("abstain", -2, 0);
        let mut work = contribution("work", -1, -1);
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
            None,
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

#[test]
fn candidate_support_digest_binds_organ_and_contribution_semantics() {
    let mut open_profile = profile();
    open_profile.required_organs.organ_ids.clear();
    let first = must(evaluate_candidates(
        set(vec![
            contribution("abstain", 0, 0),
            contribution("work", 1, 1),
        ]),
        open_profile.clone(),
        None,
    ));
    let first_support = must_some(
        first
            .evaluated_candidates
            .iter()
            .find(|candidate| candidate.candidate_id == id("work")),
        "work candidate",
    )
    .support_digest;

    let mut changed = contribution("work", 1, 1);
    changed.organ_id = id("other-organ");
    let second = must(evaluate_candidates(
        set(vec![contribution("abstain", 0, 0), changed]),
        open_profile,
        None,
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

fn explicit_profile_weights(values: &[(&str, FixedQ32)]) -> ScalarizationProfile {
    ScalarizationProfile {
        profile_id: id("explicit-profile-test-v1"),
        weights: values
            .iter()
            .map(|(axis, value)| AxisValue { axis: id(axis), value: *value })
            .collect(),
    }
}

#[test]
fn explicit_profile_invalid_weights_reject_in_every_candidate_branch() {
    let invalid = [
        (vec![], NduError::IncompleteScalarization),
        (vec![("success", FixedQ32::ONE)], NduError::IncompleteScalarization),
        (vec![("foreign", FixedQ32::ONE), ("latency", FixedQ32::ZERO)],
            NduError::IncompleteScalarization),
        (vec![("success", FixedQ32::ONE), ("latency", FixedQ32::from_raw(-1))],
            NduError::InvalidWeight("latency".to_owned())),
        (vec![("success", FixedQ32::ZERO),
              ("latency", FixedQ32::from_raw(FixedQ32::ONE.raw() + 1))],
            NduError::InvalidWeight("latency".to_owned())),
        (vec![("success", FixedQ32::ONE), ("latency", FixedQ32::ONE)],
            NduError::IncompleteScalarization),
        (vec![("success", FixedQ32::ZERO), ("latency", FixedQ32::ZERO)],
            NduError::IncompleteScalarization),
        (vec![("success", FixedQ32::ONE), ("success", FixedQ32::ZERO)],
            NduError::DuplicateAxis("success".to_owned())),
    ];
    let branches = [
        vec![contribution("abstain", 0, 0)],
        vec![contribution("abstain", 0, 0), contribution("unique", 1, 0)],
        vec![contribution("abstain", 0, 0),
             contribution("fast", 1, 1), contribution("accurate", 2, 2)],
    ];
    for contributions in branches {
        for (weights, expected) in &invalid {
            let profile = profile();
            let policy = must(legacy_evaluation_policy(&profile));
            let error = must_err(evaluate_candidates_with_policy(
                set(contributions.clone()), profile,
                Some(explicit_profile_weights(weights)), policy,
            ));
            assert_eq!(&error, expected);
        }
    }
}

#[test]
fn explicit_profile_valid_weights_preserve_single_candidate_recommendations() {
    let weights = explicit_profile_weights(&[
        ("success", FixedQ32::ONE), ("latency", FixedQ32::ZERO),
    ]);
    for contributions in [
        vec![contribution("abstain", 0, 0)],
        vec![contribution("abstain", 0, 0), contribution("unique", 1, 0)],
    ] {
        let profile = profile();
        let policy = must(legacy_evaluation_policy(&profile));
        let old = must(evaluate_candidates_with_policy(
            set(contributions.clone()), profile.clone(), None, policy.clone(),
        ));
        let new = must(evaluate_candidates_with_policy(
            set(contributions), profile, Some(weights.clone()), policy,
        ));
        assert_eq!(new.base.disposition, old.base.disposition);
        assert_eq!(new.base.advisory_recommendation, old.base.advisory_recommendation);
        assert_eq!(new.base.evaluated_candidates, old.base.evaluated_candidates);
        assert_eq!(new.base.pareto_frontier, old.base.pareto_frontier);
        assert_eq!(new.base.scalarization_profile_digest,
            Some(must(canonical_scalarization_digest(&weights))));
    }
}

#[test]
fn explicit_profile_scalarization_allows_a_nondominated_tradeoff() {
    let profile = profile();
    let policy = must(legacy_evaluation_policy(&profile));
    let half = FixedQ32::from_raw(1_i64 << 31);
    let receipt = must(evaluate_candidates_with_policy(
        set(vec![contribution("abstain", 0, 0),
                 contribution("baseline", 4, 4), contribution("tradeoff", 3, 1)]),
        profile, Some(explicit_profile_weights(&[("success", half), ("latency", half)])),
        policy,
    ));
    // Success falls 4 -> 3, while the declared scalar score rises 0 -> 1.
    assert_eq!(receipt.base.advisory_recommendation, Some(id("tradeoff")));
    assert_eq!(receipt.base.disposition, EvaluationDisposition::ScalarizedRecommendation);
    assert!(receipt.base.rejected_candidates.is_empty());
}

fn explicit_root_profile(cap: i64) -> UtilityProfile {
    let mut value = profile();
    value.profile_id = id("root-objective-absolute-cost-test-v1");
    value.axis_registry_digest = Digest32::of_bytes(
        b"root-value:max;physical-expected-MAC:nonnegative");
    value.normalization_manifest_digest = Digest32::of_bytes(
        b"synthetic-exact-integer-Q32;no-interval-conversion");
    value.dimensions = vec![(id("root-value"), AxisDirection::Maximize)];
    value.risk_ceilings.clear();
    value.resource_ceilings = vec![AxisLimit {
        axis: id("physical-expected-MAC"), maximum: q32(cap),
    }];
    value
}

fn explicit_root_row(name: &str, root_value: i64, macs: i64) -> UtilityContribution {
    let mut value = contribution(name, 0, 0);
    value.utility = vec![AxisValue { axis: id("root-value"), value: q32(root_value) }];
    value.uncertainty = vec![AxisValue { axis: id("root-value"), value: FixedQ32::ZERO }];
    value.risk.clear();
    value.resource = vec![AxisValue { axis: id("physical-expected-MAC"), value: q32(macs) }];
    value
}

#[test]
fn explicit_profile_root_objective_uses_an_absolute_resource_ceiling() {
    let contributions = vec![
        explicit_root_row("abstain", 0, 0),
        explicit_root_row("baseline", 3, 4),
        explicit_root_row("tradeoff", 4, 6),
    ];
    for (cap, winner, rejected) in [(10, "tradeoff", 0), (5, "baseline", 1)] {
        let profile = explicit_root_profile(cap);
        let mut policy = must(legacy_evaluation_policy(&profile));
        // One complete root value, not a sum of conditional CEs or per-organ scores.
        policy.policy_id = id("single-root-require-equal-test-v1");
        policy.utility_rules[0].operator = AggregationOperator::RequireEqual;
        let receipt = must(evaluate_candidates_with_policy(
            set(contributions.clone()), profile, None, policy,
        ));
        assert_eq!(receipt.base.advisory_recommendation, Some(id(winner)));
        assert_eq!(receipt.base.rejected_candidates.len(), rejected);
        if rejected == 1 {
            assert_eq!(receipt.base.rejected_candidates[0].reasons,
                vec![crate::CandidateRejectionReason::ResourceCeilingExceeded]);
        }
    }
}
