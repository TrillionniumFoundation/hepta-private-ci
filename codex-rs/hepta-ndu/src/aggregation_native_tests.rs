use std::collections::BTreeMap;
use std::fmt::Debug;

use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;

use super::super::CandidateAccumulator;
use super::super::ValidatedEvaluationPolicy;
use super::super::group_contributions as original_group;
use super::super::legacy_evaluation_policy;
use super::super::validate_evaluation_policy;
use super::super::validate_profile;
use super::Category;
use super::Slot;
use super::Update;
use super::decode;
use super::execute_chunk;
use super::group_contributions;
use super::group_with;
use crate::AggregationOperator;
use crate::AxisDirection;
use crate::AxisLimit;
use crate::AxisValue;
use crate::ContributionSet;
use crate::FeasibilityPosture;
use crate::NduError;
use crate::RequiredOrganSet;
use crate::UtilityContribution;
use crate::UtilityProfile;
use codex_utils_hia_native::NativeAbiError;

fn must<T, E: Debug>(value: Result<T, E>) -> T {
    match value {
        Ok(value) => value,
        Err(error) => panic!("unexpected error: {error:?}"),
    }
}

fn error<T>(value: Result<T, NduError>) -> NduError {
    match value {
        Err(error) => error,
        Ok(_) => panic!("expected a domain or boundary error"),
    }
}

fn id(value: &str) -> StableId {
    must(StableId::new(value))
}

fn fixture(operators: [AggregationOperator; 4]) -> (UtilityProfile, ValidatedEvaluationPolicy) {
    let mut profile = UtilityProfile {
        profile_id: id("aggregation-full-width"),
        axis_registry_digest: Digest32::of_bytes(b"aggregation-axis-registry"),
        normalization_manifest_digest: Digest32::of_bytes(b"aggregation-normalization"),
        dimensions: (0..8)
            .map(|i| (id(&format!("axis-{i:02}")), AxisDirection::Maximize))
            .collect(),
        risk_ceilings: (0..32)
            .map(|i| AxisLimit {
                axis: id(&format!("axis-{i:02}")),
                maximum: FixedQ32::from_raw(i64::MAX),
            })
            .collect(),
        resource_ceilings: (0..32)
            .map(|i| AxisLimit {
                axis: id(&format!("axis-{i:02}")),
                maximum: FixedQ32::from_raw(i64::MAX),
            })
            .collect(),
        required_organs: RequiredOrganSet {
            organ_ids: Vec::new(),
        },
    };
    must(validate_profile(&mut profile));
    let mut policy = must(legacy_evaluation_policy(&profile));
    for (rules, operator) in [
        (&mut policy.utility_rules, operators[0]),
        (&mut policy.risk_rules, operators[1]),
        (&mut policy.resource_rules, operators[2]),
        (&mut policy.uncertainty_rules, operators[3]),
    ] {
        for rule in rules {
            rule.operator = operator;
        }
    }
    let validated = must(validate_evaluation_policy(&profile, &mut policy));
    (profile, validated)
}

fn values(count: usize, value: i64) -> Vec<AxisValue> {
    (0..count)
        .rev()
        .map(|i| AxisValue {
            axis: id(&format!("axis-{i:02}")),
            value: FixedQ32::from_raw(value),
        })
        .collect()
}

fn contribution(candidate: &str, organ: usize, raw: [i64; 4]) -> UtilityContribution {
    UtilityContribution {
        candidate_id: id(candidate),
        organ_id: id(&format!("organ-{organ}")),
        objective_digest: Digest32::of_bytes(b"aggregation-objective"),
        generation: must(Generation::new(1)),
        feasibility: FeasibilityPosture::Feasible,
        utility: values(8, raw[0]),
        risk: values(32, raw[1]),
        resource: values(32, raw[2]),
        uncertainty: values(8, raw[3]),
        support_digest: Digest32::of_bytes(format!("{candidate}:{organ}").as_bytes()),
    }
}

fn compare_groups(
    left: Result<BTreeMap<StableId, CandidateAccumulator>, NduError>,
    right: Result<BTreeMap<StableId, CandidateAccumulator>, NduError>,
) {
    match (left, right) {
        (Err(left), Err(right)) => {
            assert_eq!(left.code(), right.code());
            assert_eq!(format!("{left:?}"), format!("{right:?}"));
        }
        (Ok(left), Ok(mut right)) => {
            assert_eq!(left.len(), right.len());
            for (candidate, left) in left {
                let right = match right.remove(&candidate) {
                    Some(value) => value,
                    None => panic!("native reply omitted a candidate"),
                };
                assert_eq!(left.organs, right.organs);
                assert_eq!(left.utility, right.utility);
                assert_eq!(left.risk, right.risk);
                assert_eq!(left.resource, right.resource);
                assert_eq!(left.uncertainty, right.uncertainty);
                assert_eq!(left.support_digests, right.support_digests);
                assert_eq!(left.hard_violation, right.hard_violation);
            }
        }
        (Err(error), Ok(_)) => panic!("native omitted original error: {error:?}"),
        (Ok(_), Err(error)) => panic!("native rejected original success: {error:?}"),
    }
}

fn differential(
    contributions: Vec<UtilityContribution>,
    profile: &UtilityProfile,
    policy: &ValidatedEvaluationPolicy,
) {
    compare_groups(
        original_group(contributions.clone(), profile, policy),
        group_contributions(contributions, profile, policy),
    );
}

#[test]
fn aggregation_native_matches_all_operators_across_signed_extremes() {
    let extrema = [i64::MIN, i64::MIN + 1, -1, 0, 1, i64::MAX - 1, i64::MAX];
    for operator in [
        AggregationOperator::Sum,
        AggregationOperator::Maximum,
        AggregationOperator::Minimum,
        AggregationOperator::RequireEqual,
    ] {
        let (profile, policy) = fixture([operator; 4]);
        for seed in 0..49 {
            let input = (0..40)
                .map(|i| {
                    let value = extrema[(seed + i / 4) % extrema.len()];
                    contribution(&format!("candidate-{}", i % 4), i, [value; 4])
                })
                .collect();
            differential(input, &profile, &policy);
        }
    }
}

#[test]
fn aggregation_native_preserves_categories_candidate_ids_and_support_order() {
    let (profile, policy) = fixture([
        AggregationOperator::Sum,
        AggregationOperator::Maximum,
        AggregationOperator::Minimum,
        AggregationOperator::RequireEqual,
    ]);
    let mut input = Vec::new();
    for organ in 0..3 {
        for candidate in (0..128).rev() {
            let mut value = contribution(
                &format!("candidate-{candidate}"),
                organ,
                [
                    organ as i64 - 1,
                    i64::MIN + organ as i64,
                    i64::MAX - organ as i64,
                    -7,
                ],
            );
            if organ == 2 && candidate % 3 == 0 {
                value.feasibility = FeasibilityPosture::HardConstraintViolation;
            }
            input.push(value);
        }
    }
    differential(input, &profile, &policy);
}

#[test]
fn aggregation_native_preserves_request_error_order_across_candidate_sort() {
    let (profile, policy) = fixture([
        AggregationOperator::Sum,
        AggregationOperator::RequireEqual,
        AggregationOperator::Minimum,
        AggregationOperator::Maximum,
    ]);
    let z0 = contribution("z-first", 0, [i64::MAX, 0, 0, 0]);
    let z1 = contribution("z-first", 1, [1, 0, 0, 0]);
    let a0 = contribution("a-second", 0, [0, 0, 0, 0]);
    let a1 = contribution("a-second", 1, [0, 1, 0, 0]);
    for input in [
        vec![z0.clone(), a0.clone(), z1.clone(), a1.clone()],
        vec![z0.clone(), a0.clone(), a1.clone(), z1.clone()],
        vec![a0.clone(), z0.clone(), z1.clone(), a1.clone()],
        vec![a0, z0, a1, z1],
    ] {
        differential(input, &profile, &policy);
    }
}

#[test]
fn aggregation_native_preserves_metadata_error_precedence() {
    let (profile, policy) = fixture([AggregationOperator::Sum; 4]);
    let first = contribution("candidate", 0, [i64::MAX, 0, 0, 0]);
    let overflow = contribution("candidate", 1, [1, 0, 0, 0]);
    let mut duplicate_axis = contribution("later", 2, [0; 4]);
    duplicate_axis.utility[1].axis = duplicate_axis.utility[0].axis.clone();
    let mut unknown_axis = contribution("later", 2, [0; 4]);
    unknown_axis.risk[0].axis = id("unknown-axis");
    let mut too_many = contribution("later", 2, [0; 4]);
    too_many.utility.push(too_many.utility[0].clone());
    let duplicate_organ = contribution("candidate", 0, [0; 4]);
    for invalid in [duplicate_axis, unknown_axis, too_many, duplicate_organ] {
        differential(
            vec![first.clone(), overflow.clone(), invalid.clone()],
            &profile,
            &policy,
        );
        differential(
            vec![first.clone(), invalid, overflow.clone()],
            &profile,
            &policy,
        );
    }
}

#[test]
fn aggregation_native_chunks_the_full_original_contribution_budget() {
    let (profile, policy) = fixture([
        AggregationOperator::Sum,
        AggregationOperator::Maximum,
        AggregationOperator::Minimum,
        AggregationOperator::RequireEqual,
    ]);
    let input = (0..4096)
        .map(|i| {
            contribution(
                "candidate",
                i,
                [(i % 3) as i64 - 1, i as i64, -(i as i64), 17],
            )
        })
        .collect::<Vec<_>>();
    let mut calls = 0;
    let actual = group_with(
        input.clone(),
        &profile,
        &policy,
        |source, output, workspace| {
            calls += 1;
            assert!(source.len() <= 526240);
            assert!(output.len() <= 1328);
            assert!(workspace.len() <= 1280);
            codex_utils_hia_native::ndu_aggregation(source, output, workspace)
        },
    );
    compare_groups(original_group(input, &profile, &policy), actual);
    assert_eq!(calls, 10);
}

#[test]
fn aggregation_native_preserves_errors_after_a_chunk_boundary() {
    let (profile, policy) = fixture([AggregationOperator::Sum; 4]);
    let mut input = (0..1000)
        .map(|i| contribution("candidate", i, [0; 4]))
        .collect::<Vec<_>>();
    input[600].utility[0].value = FixedQ32::from_raw(i64::MAX);
    input[601].utility[0].value = FixedQ32::from_raw(1);
    differential(input, &profile, &policy);
}

#[test]
fn aggregation_native_keeps_empty_and_sparse_contribution_behavior() {
    let (profile, policy) = fixture([AggregationOperator::Sum; 4]);
    let mut empty = contribution("empty", 0, [0; 4]);
    empty.utility.clear();
    empty.risk.clear();
    empty.resource.clear();
    empty.uncertainty.clear();
    let mut sparse = contribution("sparse", 0, [-3, 0, 9, -1]);
    sparse.utility.truncate(1);
    sparse.risk.clear();
    sparse.resource.truncate(2);
    sparse.uncertainty.clear();
    differential(vec![empty, sparse], &profile, &policy);
}

#[test]
fn aggregation_native_rejects_malformed_replies_without_fallback() {
    let slots = [Slot {
        category: Category::Utility,
        axis: id("axis"),
        operator: AggregationOperator::Sum,
    }];
    let updates = [Update {
        slot: 0,
        value: 7,
        ordinal: 17,
    }];
    let good = vec![1_u64, 1, 0, 1, u64::MAX, 0, 1, 7];
    for (index, wrong) in [
        (0, 2),
        (1, 0),
        (2, 9),
        (3, 0),
        (4, 0),
        (5, 1),
        (6, 0),
        (6, 2),
    ] {
        let mut words = good.clone();
        words[index] = wrong;
        assert!(matches!(
            error(decode(&slots, &[None], &updates, &words)),
            NduError::NativeBoundary(_)
        ));
    }
    for written in [0_u32, 7, 56, 65, u32::MAX] {
        let mut calls = 0;
        let result = execute_chunk(&slots, &[None], &updates, &mut |_, output, _| {
            calls += 1;
            for (word, bytes) in good.iter().zip(output.chunks_exact_mut(8)) {
                bytes.copy_from_slice(&word.to_le_bytes());
            }
            Ok(written)
        });
        assert!(matches!(error(result), NduError::NativeBoundary(_)));
        assert_eq!(calls, 1);
    }
    let (profile, policy) = fixture([AggregationOperator::Sum; 4]);
    let mut calls = 0;
    let result = group_with(
        vec![contribution("candidate", 0, [1; 4])],
        &profile,
        &policy,
        |_, _, _| {
            calls += 1;
            Err(NativeAbiError::InvalidRequest)
        },
    );
    assert!(matches!(error(result), NduError::NativeBoundary(_)));
    assert_eq!(calls, 1);
}

#[test]
fn aggregation_native_rejects_impossible_domain_errors_and_unchanged_mutations() {
    let sum = [Slot {
        category: Category::Utility,
        axis: id("axis"),
        operator: AggregationOperator::Sum,
    }];
    let equal = [Slot {
        category: Category::Utility,
        axis: id("axis"),
        operator: AggregationOperator::RequireEqual,
    }];
    let updates = [Update {
        slot: 0,
        value: 5,
        ordinal: 17,
    }];
    // Neither 5+5 nor equal(5,5) can produce the advertised domain error.
    assert!(matches!(
        error(decode(
            &sum,
            &[Some(5)],
            &updates,
            &[1, 1, 1, 0, 0, 0, 1, 5]
        )),
        NduError::NativeBoundary(_)
    ));
    assert!(matches!(
        error(decode(
            &equal,
            &[Some(5)],
            &updates,
            &[1, 1, 2, 0, 0, 0, 1, 5]
        )),
        NduError::NativeBoundary(_)
    ));
    assert!(matches!(
        error(decode(
            &sum,
            &[Some(5)],
            &[],
            &[1, 1, 0, 0, u64::MAX, 0, 1, 6]
        )),
        NduError::NativeBoundary(_)
    ));
    assert!(matches!(
        error(decode(&sum, &[None], &[], &[1, 1, 0, 0, u64::MAX, 0, 0, 1])),
        NduError::NativeBoundary(_)
    ));
}

#[test]
fn aggregation_native_public_candidate_limit_follows_numerical_errors() {
    let (profile, _) = fixture([AggregationOperator::Sum; 4]);
    let policy = must(legacy_evaluation_policy(&profile));
    let input = (0..129)
        .map(|i| contribution(&format!("candidate-{i}"), 0, [0; 4]))
        .collect::<Vec<_>>();
    let envelope = |contributions| ContributionSet {
        objective_digest: Digest32::of_bytes(b"aggregation-objective"),
        generation: must(Generation::new(1)),
        contributions,
    };
    assert!(matches!(
        error(super::super::evaluate_candidates_with_policy(
            envelope(input.clone()),
            profile.clone(),
            None,
            policy.clone()
        )),
        NduError::CandidateLimitExceeded
    ));
    let mut input = input;
    input[0].utility[0].value = FixedQ32::from_raw(i64::MAX);
    let mut overflow = contribution("candidate-0", 1, [0; 4]);
    overflow.utility[0].value = FixedQ32::from_raw(1);
    input.push(overflow);
    assert!(matches!(
        error(super::super::evaluate_candidates_with_policy(
            envelope(input),
            profile,
            None,
            policy
        )),
        NduError::Arithmetic
    ));
}
