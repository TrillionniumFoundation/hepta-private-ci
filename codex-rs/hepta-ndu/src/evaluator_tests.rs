use std::fmt::Debug;

use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;

use super::canonical_evaluation_policy_digest;
use super::canonical_scalarization_digest;
use super::canonical_utility_profile_digest;
use super::evaluate_candidates_with_policy;
use super::legacy_evaluation_policy;
use crate::AggregationOperator;
use crate::AxisDirection;
use crate::AxisLimit;
use crate::AxisValue;
use crate::ContributionSet;
use crate::EvaluationDisposition;
use crate::EvaluationPolicyV1;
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

fn at_cap_profile() -> UtilityProfile {
    let mut result = profile();
    result.dimensions = (0..super::MAX_UTILITY_DIMENSIONS)
        .map(|index| (id(&format!("utility-{index:02}")), AxisDirection::Maximize))
        .collect();
    result.risk_ceilings = (0..super::MAX_RISK_RESOURCE_DIMENSIONS)
        .map(|index| AxisLimit {
            axis: id(&format!("risk-{index:02}")),
            maximum: FixedQ32::ONE,
        })
        .collect();
    result.resource_ceilings = (0..super::MAX_RISK_RESOURCE_DIMENSIONS)
        .map(|index| AxisLimit {
            axis: id(&format!("resource-{index:02}")),
            maximum: FixedQ32::ONE,
        })
        .collect();
    result.required_organs.organ_ids = (0..super::MAX_REQUIRED_ORGANS)
        .map(|index| id(&format!("organ-{index:02}")))
        .collect();
    result
}

fn at_cap_scalarization() -> ScalarizationProfile {
    ScalarizationProfile {
        profile_id: id("weights-at-cap"),
        weights: at_cap_profile()
            .dimensions
            .into_iter()
            .map(|(axis, _)| AxisValue {
                axis,
                value: FixedQ32::ONE,
            })
            .collect(),
    }
}

fn assert_profile_cap_rejected(input: UtilityProfile, expected: NduError) {
    let before = input.clone();
    let policy = must(legacy_evaluation_policy(&profile()));
    let policy_before = policy.clone();
    let contributions = set(vec![contribution(
        "abstain", /*success*/ 0, /*latency*/ 0,
    )]);
    let failures = [
        canonical_utility_profile_digest(&input).map(|_| ()),
        canonical_evaluation_policy_digest(&input, &policy).map(|_| ()),
        legacy_evaluation_policy(&input).map(|_| ()),
        evaluate_candidates_with_policy(
            contributions.clone(),
            input.clone(),
            /*scalarization*/ None,
            policy.clone(),
        )
        .map(|_| ()),
        evaluate_candidates(contributions, input.clone(), /*scalarization*/ None).map(|_| ()),
    ];
    for failure in failures {
        assert_eq!(failure, Err(expected.clone()));
    }
    assert_eq!(input, before);
    assert_eq!(policy, policy_before);
}

fn assert_policy_cap_rejected(input: EvaluationPolicyV1) {
    let before = input.clone();
    let bound_profile = at_cap_profile();
    let profile_before = bound_profile.clone();
    assert_eq!(
        canonical_evaluation_policy_digest(&bound_profile, &input),
        Err(NduError::DimensionLimitExceeded)
    );
    assert_eq!(
        evaluate_candidates_with_policy(
            set(vec![contribution(
                "abstain", /*success*/ 0, /*latency*/ 0
            )]),
            bound_profile.clone(),
            /*scalarization*/ None,
            input.clone(),
        ),
        Err(NduError::DimensionLimitExceeded)
    );
    assert_eq!(input, before);
    assert_eq!(bound_profile, profile_before);
}

#[test]
fn profile_dimension_cap_plus_one_is_rejected_without_borrowed_mutation() {
    let mut input = at_cap_profile();
    input.dimensions.push(input.dimensions[0].clone());
    assert_profile_cap_rejected(input, NduError::DimensionLimitExceeded);
}

#[test]
fn profile_risk_cap_plus_one_is_rejected_without_borrowed_mutation() {
    let mut input = at_cap_profile();
    input.risk_ceilings.push(input.risk_ceilings[0].clone());
    assert_profile_cap_rejected(input, NduError::DimensionLimitExceeded);
}

#[test]
fn profile_resource_cap_plus_one_is_rejected_without_borrowed_mutation() {
    let mut input = at_cap_profile();
    input
        .resource_ceilings
        .push(input.resource_ceilings[0].clone());
    assert_profile_cap_rejected(input, NduError::DimensionLimitExceeded);
}

#[test]
fn profile_organ_cap_plus_one_is_rejected_without_borrowed_mutation() {
    let mut input = at_cap_profile();
    input
        .required_organs
        .organ_ids
        .push(input.required_organs.organ_ids[0].clone());
    assert_profile_cap_rejected(input, NduError::RequiredOrganLimitExceeded);
}

#[test]
fn policy_utility_cap_plus_one_is_rejected_before_duplicate_rules() {
    let mut input = must(legacy_evaluation_policy(&at_cap_profile()));
    input.utility_rules.push(input.utility_rules[0].clone());
    assert_policy_cap_rejected(input);
}

#[test]
fn policy_risk_cap_plus_one_is_rejected_before_duplicate_rules() {
    let mut input = must(legacy_evaluation_policy(&at_cap_profile()));
    input.risk_rules.push(input.risk_rules[0].clone());
    assert_policy_cap_rejected(input);
}

#[test]
fn policy_resource_cap_plus_one_is_rejected_before_duplicate_rules() {
    let mut input = must(legacy_evaluation_policy(&at_cap_profile()));
    input.resource_rules.push(input.resource_rules[0].clone());
    assert_policy_cap_rejected(input);
}

#[test]
fn policy_uncertainty_cap_plus_one_is_rejected_before_duplicate_rules() {
    let mut input = must(legacy_evaluation_policy(&at_cap_profile()));
    input
        .uncertainty_rules
        .push(input.uncertainty_rules[0].clone());
    assert_policy_cap_rejected(input);
}

#[test]
fn policy_tolerance_cap_plus_one_is_rejected_before_duplicate_axes() {
    let mut input = must(legacy_evaluation_policy(&at_cap_profile()));
    input
        .pareto_absolute_tolerances
        .push(input.pareto_absolute_tolerances[0].clone());
    assert_policy_cap_rejected(input);
}

#[test]
fn scalarization_cap_plus_one_is_rejected_without_borrowed_mutation() {
    let mut input = at_cap_scalarization();
    input.weights.push(AxisValue {
        axis: id("utility-over-cap"),
        value: FixedQ32::ONE,
    });
    let before = input.clone();
    assert_eq!(
        canonical_scalarization_digest(&input),
        Err(NduError::DimensionLimitExceeded)
    );
    let bound_profile = profile();
    let policy = must(legacy_evaluation_policy(&bound_profile));
    assert_eq!(
        evaluate_candidates_with_policy(
            set(vec![contribution(
                "abstain", /*success*/ 0, /*latency*/ 0
            )]),
            bound_profile,
            Some(input.clone()),
            policy,
        ),
        Err(NduError::DimensionLimitExceeded)
    );
    assert_eq!(input, before);
}

#[test]
fn exact_caps_accept_reversed_digests_and_leave_all_inputs_unchanged() {
    let ordered_profile = at_cap_profile();
    let ordered_policy = must(legacy_evaluation_policy(&ordered_profile));
    let ordered_scalarization = at_cap_scalarization();
    let profile_digest = must(canonical_utility_profile_digest(&ordered_profile));
    let policy_digest = must(canonical_evaluation_policy_digest(
        &ordered_profile,
        &ordered_policy,
    ));
    let scalarization_digest = must(canonical_scalarization_digest(&ordered_scalarization));
    let mut reversed_profile = ordered_profile;
    reversed_profile.dimensions.reverse();
    reversed_profile.risk_ceilings.reverse();
    reversed_profile.resource_ceilings.reverse();
    reversed_profile.required_organs.organ_ids.reverse();
    let mut reversed_policy = ordered_policy;
    reversed_policy.utility_rules.reverse();
    reversed_policy.risk_rules.reverse();
    reversed_policy.resource_rules.reverse();
    reversed_policy.uncertainty_rules.reverse();
    reversed_policy.pareto_absolute_tolerances.reverse();
    let mut reversed_scalarization = ordered_scalarization;
    reversed_scalarization.weights.reverse();
    let profile_before = reversed_profile.clone();
    let policy_before = reversed_policy.clone();
    let scalarization_before = reversed_scalarization.clone();

    assert_eq!(
        must(canonical_utility_profile_digest(&reversed_profile)),
        profile_digest
    );
    assert_eq!(
        must(canonical_evaluation_policy_digest(
            &reversed_profile,
            &reversed_policy
        )),
        policy_digest
    );
    assert_eq!(
        must(canonical_scalarization_digest(&reversed_scalarization)),
        scalarization_digest
    );
    assert_eq!(reversed_profile, profile_before);
    assert_eq!(reversed_policy, policy_before);
    assert_eq!(reversed_scalarization, scalarization_before);
}

#[test]
fn bounded_legacy_empty_vectors_still_generate_the_original_empty_policy() {
    let mut input = profile();
    input.dimensions.clear();
    input.risk_ceilings.clear();
    input.resource_ceilings.clear();
    input.required_organs.organ_ids.clear();
    let before = input.clone();
    let expected = EvaluationPolicyV1 {
        policy_id: id("legacy-sum-max-zero-tolerance-v1"),
        utility_rules: Vec::new(),
        risk_rules: Vec::new(),
        resource_rules: Vec::new(),
        uncertainty_rules: Vec::new(),
        pareto_absolute_tolerances: Vec::new(),
    };
    assert_eq!(must(legacy_evaluation_policy(&input)), expected);
    assert_eq!(
        canonical_utility_profile_digest(&input),
        Err(NduError::DimensionLimitExceeded)
    );
    assert_eq!(input, before);
}

#[test]
fn bounded_legacy_zero_digests_still_generate_the_original_policy() {
    let mut input = profile();
    let expected = must(legacy_evaluation_policy(&input));
    input.axis_registry_digest = Digest32::ZERO;
    input.normalization_manifest_digest = Digest32::ZERO;
    let before = input.clone();
    assert_eq!(must(legacy_evaluation_policy(&input)), expected);
    assert_eq!(
        canonical_utility_profile_digest(&input),
        Err(NduError::EmptyProfileDigest("axis_registry"))
    );
    assert_eq!(input, before);
}
