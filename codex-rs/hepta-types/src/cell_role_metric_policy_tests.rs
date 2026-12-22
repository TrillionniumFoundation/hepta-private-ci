use super::*;
use crate::AuthorityPosture;
use crate::cell_role_gates::CellRoleMetricV1;

fn digest(seed: u8) -> Digest32 {
    Digest32::from_array([seed; 32])
}

fn profile() -> CellRoleMetricProfileV1 {
    CellRoleMetricProfileV1::standard_for_role(
        CellRoleV1::Representation,
        digest(1),
        digest(2),
        digest(3),
        digest(4),
    )
}

fn policy(profile: &CellRoleMetricProfileV1) -> RoleMetricAcceptancePolicyV1 {
    RoleMetricAcceptancePolicyV1::new(
        profile,
        profile
            .required_metrics
            .iter()
            .map(|kind| RoleMetricThresholdV1 {
                kind: *kind,
                direction: RoleMetricDirectionV1::AtMost,
                threshold_value: 900_000,
                tolerance: 0,
                minimum_sample_count: 2,
            })
            .collect(),
    )
    .expect("policy")
}

fn receipt(
    profile: &CellRoleMetricProfileV1,
    sample_count: u64,
    value: i64,
) -> CellRoleMetricReceiptV1 {
    CellRoleMetricReceiptV1 {
        cell_id: StableId::new("cell.metric-policy").expect("id"),
        generation: Generation::new(1).expect("generation"),
        role: profile.role,
        proposer_id: StableId::new("proposal.metric-policy").expect("id"),
        evaluator_id: StableId::new("evaluator.metric-policy").expect("id"),
        profile_digest: profile.content_digest().expect("profile"),
        baseline_digest: profile.no_change_baseline_digest,
        evaluation_window_digest: profile.future_window_digest,
        metrics: profile
            .required_metrics
            .iter()
            .map(|kind| CellRoleMetricV1 {
                kind: *kind,
                unit: kind.unit(),
                value,
                sample_count,
                observation_digest: digest(kind.tag().saturating_add(10)),
            })
            .collect(),
        evidence_digest: digest(30),
        authority: AuthorityPosture::DENY_ALL,
    }
}

#[test]
fn executable_policy_rejects_threshold_and_low_support() {
    let profile = profile();
    let policy = policy(&profile);
    let exact = receipt(&profile, /*sample_count*/ 2, /*value*/ 900_000);
    assert_eq!(
        policy
            .evaluate(&profile, &exact)
            .expect("decision")
            .disposition,
        RoleMetricDecisionDispositionV1::Pass
    );
    let failed = receipt(&profile, /*sample_count*/ 2, /*value*/ 900_001);
    assert_eq!(
        policy
            .evaluate(&profile, &failed)
            .expect("decision")
            .disposition,
        RoleMetricDecisionDispositionV1::Fail
    );
    let insufficient = receipt(&profile, 1, 900_000);
    assert_eq!(
        policy
            .evaluate(&profile, &insufficient)
            .expect("decision")
            .disposition,
        RoleMetricDecisionDispositionV1::InsufficientEvidence
    );
}

#[test]
fn replay_rejects_forged_pass_disposition_and_metric_lists() {
    let profile = profile();
    let policy = policy(&profile);
    let failed = receipt(&profile, 2, 900_001);
    let mut forged = policy.evaluate(&profile, &failed).expect("decision");
    forged.disposition = RoleMetricDecisionDispositionV1::Pass;
    forged.failed_metrics.clear();
    forged.decision_digest = forged.content_digest();
    assert_eq!(
        forged.validate_against(&policy, &profile, &failed),
        Err(RoleMetricPolicyErrorV1::DecisionBinding)
    );
}

#[test]
fn minimum_and_maximum_thresholds_share_the_receipt_validation_path() {
    let profile = profile();
    let frozen = RoleMetricAcceptancePolicyV1::new(
        &profile,
        profile
            .required_metrics
            .iter()
            .enumerate()
            .map(|(index, kind)| RoleMetricThresholdV1 {
                kind: *kind,
                direction: if index == 0 {
                    RoleMetricDirectionV1::AtLeast
                } else {
                    RoleMetricDirectionV1::AtMost
                },
                threshold_value: 100,
                tolerance: 10,
                minimum_sample_count: 2,
            })
            .collect(),
    )
    .expect("policy");
    let mut observations = receipt(&profile, /*sample_count*/ 2, /*value*/ 110);
    observations.metrics[0].value = 90;
    let accepted = frozen.evaluate(&profile, &observations).expect("receipt");
    assert_eq!(accepted.disposition, RoleMetricDecisionDispositionV1::Pass);
    assert_eq!(accepted.authority, AuthorityPosture::DENY_ALL);
    accepted
        .validate_against(&frozen, &profile, &observations)
        .expect("replay");

    observations.metrics[0].value = 89;
    let below_range = frozen.evaluate(&profile, &observations).expect("receipt");
    assert_eq!(
        below_range.disposition,
        RoleMetricDecisionDispositionV1::Fail
    );
    assert_eq!(below_range.failed_metrics, [observations.metrics[0].kind]);
}

#[cfg(feature = "hia-native")]
#[test]
fn native_metric_arithmetic_errors_are_not_saturated_or_accepted() {
    use crate::FixedQ32Error;

    for direction in [RoleMetricDirectionV1::AtLeast, RoleMetricDirectionV1::AtMost] {
        for error in [
            FixedQ32Error::NativeBoundary,
            FixedQ32Error::DivisionByZero,
            FixedQ32Error::InvalidRange,
            FixedQ32Error::ProbabilityOutOfRange(u64::MAX),
        ] {
            let result = direction.accepts_native_with(
                /*actual*/ 0,
                /*threshold*/ 0,
                /*tolerance*/ 0,
                |_, _, _, _| Err(error),
            );
            assert!(matches!(
                result,
                Err(RoleMetricPolicyErrorV1::NativeArithmetic(actual)) if actual == error
            ));
        }
    }
}

#[cfg(feature = "hia-native")]
#[test]
fn native_metric_overflow_saturates_only_in_the_operation_direction() {
    use crate::FixedQ32Error;

    for (direction, threshold, actual, operation) in [
        (RoleMetricDirectionV1::AtLeast, i64::MIN, i64::MIN, 1),
        (RoleMetricDirectionV1::AtMost, i64::MAX, i64::MAX, 0),
    ] {
        for tolerance in [1, i64::MAX] {
            let result = direction.accepts_native_with(
                actual,
                threshold,
                tolerance,
                |op, a, b, c| {
                    assert!(op == operation && a == threshold as u64);
                    assert!(b == tolerance as u64 && c == 0);
                    Err(FixedQ32Error::Overflow)
                },
            );
            assert!(matches!(result, Ok(true)));
        }
    }
}
