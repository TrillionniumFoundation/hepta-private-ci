use pretty_assertions::assert_eq;

use super::RoleMetricAcceptancePolicyV1;
use super::RoleMetricDecisionDispositionV1;
use super::RoleMetricDirectionV1;
use super::RoleMetricPolicyErrorV1;
use super::tests::policy;
use super::tests::profile;
use super::tests::receipt;
use super::tests::thresholds;

#[test]
fn reordered_thresholds_retain_the_frozen_policy_commitment() {
    let profile = profile();
    let mut reordered = thresholds(profile.role);
    reordered.reverse();
    let policy = RoleMetricAcceptancePolicyV1::new(&profile, reordered).expect("same declaration");
    let measured = receipt(&profile, /*sample_count*/ 2, /*value*/ 900_000);
    let decision = policy.evaluate(&profile, &measured).expect("decision");
    assert_eq!(decision.disposition, RoleMetricDecisionDispositionV1::Pass);
    decision
        .validate_against(&policy, &profile, &measured)
        .expect("replayed decision");
}

#[test]
fn changed_threshold_terms_cannot_rebind_a_frozen_profile() {
    let profile = profile();
    let original = policy(&profile);
    let measured = receipt(&profile, /*sample_count*/ 2, /*value*/ 900_000);
    let mut value = original.clone();
    value.thresholds[0].threshold_value += 1;
    let mut tolerance = original.clone();
    tolerance.thresholds[0].tolerance += 1;
    let mut support = original.clone();
    support.thresholds[0].minimum_sample_count += 1;
    let mut direction = original;
    direction.thresholds[0].direction = RoleMetricDirectionV1::AtLeast;
    for mut changed in [value, tolerance, support, direction] {
        changed.policy_digest = changed.content_digest();
        assert_eq!(
            changed.validate_against(&profile),
            Err(RoleMetricPolicyErrorV1::PolicyCommitmentMismatch)
        );
        assert_eq!(
            changed.evaluate(&profile, &measured),
            Err(RoleMetricPolicyErrorV1::PolicyCommitmentMismatch)
        );
    }
}

#[test]
fn threshold_commitment_rejects_incomplete_or_duplicate_declarations() {
    let profile = profile();
    let mut incomplete = thresholds(profile.role);
    incomplete.pop();
    assert_eq!(
        RoleMetricAcceptancePolicyV1::threshold_commitment(profile.role, &incomplete),
        Err(RoleMetricPolicyErrorV1::MetricSetMismatch)
    );
    let mut duplicate = thresholds(profile.role);
    duplicate[1] = duplicate[0];
    assert_eq!(
        RoleMetricAcceptancePolicyV1::threshold_commitment(profile.role, &duplicate),
        Err(RoleMetricPolicyErrorV1::DuplicateMetric(duplicate[0].kind))
    );
}
