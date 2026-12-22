use super::*;
use codex_hepta_cell_roles::ROLE_METRIC_DECISION_SCHEMA_V1;
use pretty_assertions::assert_eq;

fn fixture() -> (
    TypedRoleArtifactV1,
    CellRoleMetricProfileV1,
    CellRoleMetricReceiptV1,
    TypedRoleEvaluationOwnerV1,
) {
    let (artifact, _) = artifact(CellRoleV1::Value);
    let profile = CellRoleMetricProfileV1::standard_for_role(
        CellRoleV1::Value,
        digest(50),
        digest(51),
        digest(52),
        digest(53),
    );
    let metrics = CellRoleMetricReceiptV1 {
        cell_id: artifact.definition.cell_id.clone(),
        generation: artifact.definition.generation,
        role: profile.role,
        proposer_id: id("proposal.typed-role"),
        evaluator_id: id("observer.typed-role"),
        profile_digest: profile.content_digest().expect("profile"),
        baseline_digest: profile.no_change_baseline_digest,
        evaluation_window_digest: profile.future_window_digest,
        metrics: profile
            .required_metrics
            .iter()
            .map(|kind| CellRoleMetricV1 {
                kind: *kind,
                unit: kind.unit(),
                value: 0,
                sample_count: 2,
                observation_digest: digest(kind.tag()),
            })
            .collect(),
        evidence_digest: digest(70),
        authority: AuthorityPosture::DENY_ALL,
    };
    let evaluator =
        TypedRoleEvaluationOwnerV1::new(id("observer.typed-role")).expect("evaluator");
    (artifact, profile, metrics, evaluator)
}

fn policy_with_bias(
    profile: &CellRoleMetricProfileV1,
    direction: RoleMetricDirectionV1,
    threshold_value: i64,
    tolerance: i64,
    minimum_sample_count: u64,
) -> RoleMetricAcceptancePolicyV1 {
    RoleMetricAcceptancePolicyV1::new(
        profile,
        profile
            .required_metrics
            .iter()
            .map(|kind| {
                if *kind == CellRoleMetricKindV1::ValueBias {
                    RoleMetricThresholdV1 {
                        kind: *kind,
                        direction,
                        threshold_value,
                        tolerance,
                        minimum_sample_count,
                    }
                } else {
                    RoleMetricThresholdV1 {
                        kind: *kind,
                        direction: RoleMetricDirectionV1::AtMost,
                        threshold_value: 0,
                        tolerance: 0,
                        minimum_sample_count: 2,
                    }
                }
            })
            .collect(),
    )
    .expect("policy")
}

#[test]
fn evaluation_policy_preserves_signed_saturating_bounds_and_complete_receipts() {
    let (artifact, profile, mut metrics, evaluator) = fixture();
    let values = [i64::MIN, i64::MIN + 1, -1, 0, 1, i64::MAX - 1, i64::MAX];
    for actual in values {
        metrics
            .metrics
            .iter_mut()
            .find(|metric| metric.kind == CellRoleMetricKindV1::ValueBias)
            .expect("signed bias metric")
            .value = actual;
        let expected_evaluation = evaluator
            .record(&artifact, &profile, &metrics)
            .expect("evaluation");
        for direction in [RoleMetricDirectionV1::AtLeast, RoleMetricDirectionV1::AtMost] {
            for threshold in values {
                for tolerance in [0, 1, i64::MAX] {
                    let policy = policy_with_bias(
                        &profile,
                        direction,
                        threshold,
                        tolerance,
                        /*minimum_sample_count*/ 2,
                    );
                    let bound = match direction {
                        RoleMetricDirectionV1::AtLeast => {
                            i128::from(threshold) - i128::from(tolerance)
                        }
                        RoleMetricDirectionV1::AtMost => {
                            i128::from(threshold) + i128::from(tolerance)
                        }
                    }
                    .clamp(i128::from(i64::MIN), i128::from(i64::MAX));
                    let accepted = match direction {
                        RoleMetricDirectionV1::AtLeast => i128::from(actual) >= bound,
                        RoleMetricDirectionV1::AtMost => i128::from(actual) <= bound,
                    };
                    let mut expected = RoleMetricDecisionReceiptV1 {
                        schema: ROLE_METRIC_DECISION_SCHEMA_V1,
                        cell_id: metrics.cell_id.clone(),
                        generation: metrics.generation,
                        role: metrics.role,
                        profile_digest: policy.profile_digest,
                        policy_digest: policy.policy_digest,
                        metric_receipt_digest: expected_evaluation.metric_receipt_digest,
                        disposition: if accepted {
                            RoleMetricDecisionDispositionV1::Pass
                        } else {
                            RoleMetricDecisionDispositionV1::Fail
                        },
                        failed_metrics: if accepted {
                            Vec::new()
                        } else {
                            vec![CellRoleMetricKindV1::ValueBias]
                        },
                        insufficient_metrics: Vec::new(),
                        authority: AuthorityPosture::DENY_ALL,
                        decision_digest: Digest32::ZERO,
                    };
                    expected.decision_digest = expected.content_digest();
                    let (evaluation, decision) = evaluator
                        .evaluate_policy(&artifact, &profile, &policy, &metrics)
                        .expect("policy evaluation");
                    assert_eq!(evaluation, expected_evaluation);
                    assert_eq!(decision, expected);
                    decision
                        .validate_against(&policy, &profile, &metrics)
                        .expect("replay");
                }
            }
        }
    }
}

#[test]
fn evaluation_policy_preserves_validation_and_insufficient_evidence_order() {
    let (artifact, profile, mut metrics, evaluator) = fixture();
    let policy = policy_with_bias(
        &profile,
        RoleMetricDirectionV1::AtLeast,
        i64::MIN,
        /*tolerance*/ 1,
        /*minimum_sample_count*/ 3,
    );
    metrics.metrics[0].value = 1;
    let (_, decision) = evaluator
        .evaluate_policy(&artifact, &profile, &policy, &metrics)
        .expect("policy evaluation");
    assert_eq!(decision.disposition, RoleMetricDecisionDispositionV1::InsufficientEvidence);
    assert_eq!(decision.failed_metrics, [CellRoleMetricKindV1::ValueBellmanResidual]);
    assert_eq!(decision.insufficient_metrics, [CellRoleMetricKindV1::ValueBias]);
    assert_eq!(decision.authority, AuthorityPosture::DENY_ALL);
    decision
        .validate_against(&policy, &profile, &metrics)
        .expect("replay");

    let mut invalid_policy = policy;
    invalid_policy
        .thresholds
        .iter_mut()
        .find(|threshold| threshold.kind == CellRoleMetricKindV1::ValueBias)
        .expect("signed bias threshold")
        .tolerance = -1;
    invalid_policy.policy_digest = invalid_policy.content_digest();
    assert_eq!(
        evaluator.evaluate_policy(&artifact, &profile, &invalid_policy, &metrics),
        Err(TypedRoleOwnerErrorV1::Policy(RoleMetricPolicyErrorV1::InvalidThreshold(
            CellRoleMetricKindV1::ValueBias
        )))
    );
    metrics.metrics[0].sample_count = 0;
    assert_eq!(
        evaluator.evaluate_policy(&artifact, &profile, &invalid_policy, &metrics),
        Err(TypedRoleOwnerErrorV1::Metric(CellRoleGateErrorV1::ZeroSampleCount(
            CellRoleMetricKindV1::ValueBellmanResidual
        )))
    );
}
