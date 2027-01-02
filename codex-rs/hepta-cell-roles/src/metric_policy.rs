//! Compatibility exports of the single current Types contract.

pub use codex_hepta_types::ROLE_METRIC_DECISION_SCHEMA_V1;
pub use codex_hepta_types::ROLE_METRIC_POLICY_SCHEMA_V1;
pub use codex_hepta_types::RoleMetricAcceptancePolicyV1;
pub use codex_hepta_types::RoleMetricDecisionDispositionV1;
pub use codex_hepta_types::RoleMetricDecisionReceiptV1;
pub use codex_hepta_types::RoleMetricDirectionV1;
pub use codex_hepta_types::RoleMetricPolicyErrorV1;
pub use codex_hepta_types::RoleMetricThresholdV1;

#[cfg(test)]
use crate::CellRoleMetricProfileV1;
#[cfg(test)]
use crate::CellRoleMetricReceiptV1;
#[cfg(test)]
use codex_hepta_types::CellRoleV1;
#[cfg(test)]
use codex_hepta_types::Digest32;
#[cfg(test)]
use codex_hepta_types::Generation;
#[cfg(test)]
use codex_hepta_types::StableId;

#[cfg(test)]
mod tests {
    use super::*;
    use crate::role_gates::CellRoleMetricV1;
    use codex_hepta_types::AuthorityPosture;

    fn digest(seed: u8) -> Digest32 {
        Digest32::from_array([seed; 32])
    }

    fn profile() -> CellRoleMetricProfileV1 {
        CellRoleMetricProfileV1::standard_for_role(
            CellRoleV1::Representation,
            digest(/*seed*/ 1),
            digest(/*seed*/ 2),
            digest(/*seed*/ 3),
            digest(/*seed*/ 4),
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
            generation: Generation::new(/*value*/ 1).expect("generation"),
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
            evidence_digest: digest(/*seed*/ 30),
            authority: AuthorityPosture::DENY_ALL,
        }
    }

    #[test]
    fn executable_policy_produces_replayable_pass() {
        let profile = profile();
        let mut policy = policy(&profile);
        policy.policy_digest = policy.content_digest();
        let receipt = receipt(&profile, /*sample_count*/ 2, /*value*/ 900_000);
        let decision = policy.evaluate(&profile, &receipt).expect("decision");
        assert_eq!(decision.disposition, RoleMetricDecisionDispositionV1::Pass);
        decision
            .validate_against(&policy, &profile, &receipt)
            .expect("replay");
    }

    #[test]
    fn executable_policy_rejects_threshold_and_low_support() {
        let profile = profile();
        let mut policy = policy(&profile);
        policy.policy_digest = policy.content_digest();
        let failed = receipt(&profile, /*sample_count*/ 2, /*value*/ 900_001);
        assert_eq!(
            policy
                .evaluate(&profile, &failed)
                .expect("decision")
                .disposition,
            RoleMetricDecisionDispositionV1::Fail
        );
        let insufficient = receipt(&profile, /*sample_count*/ 1, /*value*/ 900_000);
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
        let mut policy = policy(&profile);
        policy.policy_digest = policy.content_digest();
        let failed = receipt(&profile, /*sample_count*/ 2, /*value*/ 900_001);
        let mut forged = policy.evaluate(&profile, &failed).expect("decision");
        forged.disposition = RoleMetricDecisionDispositionV1::Pass;
        forged.failed_metrics.clear();
        forged.decision_digest = forged.content_digest();
        assert_eq!(
            forged.validate_against(&policy, &profile, &failed),
            Err(RoleMetricPolicyErrorV1::DecisionBinding)
        );
    }
}
