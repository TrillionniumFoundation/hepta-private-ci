//! Compatibility exports of the single current Types contract.

pub use codex_hepta_types::CellRoleGateErrorV1;
pub use codex_hepta_types::CellRoleMetricKindV1;
pub use codex_hepta_types::CellRoleMetricProfileV1;
pub use codex_hepta_types::CellRoleMetricReceiptV1;
pub use codex_hepta_types::CellRoleMetricUnitV1;
pub use codex_hepta_types::CellRoleMetricV1;
pub use codex_hepta_types::CellRoleStateTransformKindV1;
pub use codex_hepta_types::CellRoleStateTransformV1;
pub use codex_hepta_types::CellRoleTransitionModeV1;
pub use codex_hepta_types::CellRoleTransitionV1;
pub use codex_hepta_types::ROLE_GATES_SCHEMA_V1;

#[cfg(test)]
use codex_hepta_types::AuthorityPosture;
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

    fn digest(seed: u8) -> Digest32 {
        Digest32::of_bytes(&[seed])
    }

    fn id(value: &str) -> StableId {
        StableId::new(value).expect("stable id")
    }

    fn transform() -> CellRoleStateTransformV1 {
        CellRoleStateTransformV1 {
            kind: CellRoleStateTransformKindV1::Revalidate,
            source_state_schema_digest: digest(/*seed*/ 1),
            destination_state_schema_digest: digest(/*seed*/ 2),
            transform_digest: digest(/*seed*/ 3),
            precondition_digest: digest(/*seed*/ 4),
            loss_budget_ppm: 10,
        }
    }

    fn transition(mode: CellRoleTransitionModeV1) -> CellRoleTransitionV1 {
        CellRoleTransitionV1 {
            transition_id: id("transition.1"),
            parent_role: CellRoleV1::Decision,
            child_role: CellRoleV1::Value,
            mode,
            parent_definition_digest: digest(/*seed*/ 5),
            child_definition_digest: digest(/*seed*/ 6),
            compatibility_digest: digest(/*seed*/ 7),
            state_transform: transform(),
            port_abi_digest: digest(/*seed*/ 8),
            evaluation_profile_digest: digest(/*seed*/ 9),
            lineage_digest: digest(/*seed*/ 10),
            authority: AuthorityPosture::DENY_ALL,
        }
    }

    #[test]
    fn cross_role_transition_requires_explicit_mode() {
        assert_eq!(
            transition(CellRoleTransitionModeV1::SameRole).validate(),
            Err(CellRoleGateErrorV1::ImplicitRoleTransition)
        );
        let explicit = transition(CellRoleTransitionModeV1::CrossRoleExplicit);
        assert!(
            !explicit
                .content_digest()
                .expect("transition digest")
                .is_zero()
        );
    }

    #[test]
    fn same_role_transition_cannot_claim_cross_role() {
        let mut value = transition(CellRoleTransitionModeV1::SameRole);
        value.child_role = value.parent_role;
        value.mode = CellRoleTransitionModeV1::CrossRoleExplicit;
        assert_eq!(
            value.validate(),
            Err(CellRoleGateErrorV1::RedundantCrossRoleTransition)
        );
    }

    #[test]
    fn standard_profile_requires_all_role_metrics() {
        let profile = CellRoleMetricProfileV1::standard_for_role(
            CellRoleV1::Router,
            digest(/*seed*/ 20),
            digest(/*seed*/ 21),
            digest(/*seed*/ 22),
            digest(/*seed*/ 23),
        );
        assert_eq!(profile.required_metrics.len(), 5);
        assert!(profile.validate().is_ok());
        let profile_digest = profile.content_digest().expect("profile digest");
        let metrics = profile
            .required_metrics
            .iter()
            .map(|kind| CellRoleMetricV1 {
                kind: *kind,
                unit: kind.unit(),
                value: 1,
                sample_count: 1,
                observation_digest: digest(kind.tag()),
            })
            .collect();
        let receipt = CellRoleMetricReceiptV1 {
            cell_id: id("cell.router.1"),
            generation: Generation::new(/*value*/ 2).expect("generation"),
            role: CellRoleV1::Router,
            proposer_id: id("planner.router.proposer"),
            evaluator_id: id("learning.eval.router"),
            profile_digest,
            baseline_digest: digest(/*seed*/ 21),
            evaluation_window_digest: digest(/*seed*/ 23),
            metrics,
            evidence_digest: digest(/*seed*/ 25),
            authority: AuthorityPosture::DENY_ALL,
        };
        assert!(receipt.validate_structure_against(&profile).is_ok());
    }

    #[test]
    fn receipt_rejects_missing_metric_and_nonzero_digest_is_required() {
        let profile = CellRoleMetricProfileV1::standard_for_role(
            CellRoleV1::Decision,
            digest(/*seed*/ 30),
            digest(/*seed*/ 31),
            digest(/*seed*/ 32),
            digest(/*seed*/ 33),
        );
        let receipt = CellRoleMetricReceiptV1 {
            cell_id: id("cell.decision.1"),
            generation: Generation::new(/*value*/ 1).expect("generation"),
            role: CellRoleV1::Decision,
            proposer_id: id("decision.proposer"),
            evaluator_id: id("learning.eval.decision"),
            profile_digest: profile.content_digest().expect("profile"),
            baseline_digest: digest(/*seed*/ 31),
            evaluation_window_digest: digest(/*seed*/ 33),
            metrics: vec![CellRoleMetricV1 {
                kind: CellRoleMetricKindV1::DecisionRegret,
                unit: CellRoleMetricKindV1::DecisionRegret.unit(),
                value: 2,
                sample_count: 1,
                observation_digest: digest(/*seed*/ 35),
            }],
            evidence_digest: digest(/*seed*/ 36),
            authority: AuthorityPosture::DENY_ALL,
        };
        assert!(matches!(
            receipt.validate_structure_against(&profile),
            Err(CellRoleGateErrorV1::MissingMetric(_))
        ));
        let mut bad = receipt;
        bad.evidence_digest = Digest32::ZERO;
        assert_eq!(
            bad.validate_structure_against(&profile),
            Err(CellRoleGateErrorV1::EmptyDigest("evidence"))
        );
    }

    #[test]
    fn metric_units_and_signed_values_are_explicit() {
        let mut metric = CellRoleMetricV1 {
            kind: CellRoleMetricKindV1::ValueBias,
            unit: CellRoleMetricUnitV1::Q32,
            value: -1,
            sample_count: 1,
            observation_digest: digest(/*seed*/ 40),
        };
        assert!(metric.validate().is_ok());
        metric.unit = CellRoleMetricUnitV1::Ppm;
        assert_eq!(
            metric.validate(),
            Err(CellRoleGateErrorV1::MetricUnitMismatch(
                CellRoleMetricKindV1::ValueBias
            ))
        );
        metric.kind = CellRoleMetricKindV1::DecisionCoverage;
        metric.unit = CellRoleMetricUnitV1::Ppm;
        metric.value = -1;
        assert_eq!(
            metric.validate(),
            Err(CellRoleGateErrorV1::InvalidMetricValue(
                CellRoleMetricKindV1::DecisionCoverage
            ))
        );
        metric.kind = CellRoleMetricKindV1::PredictorNll;
        metric.unit = CellRoleMetricUnitV1::Q32;
        metric.value = 2_000_000;
        assert!(metric.validate().is_ok());
        metric.value = -1;
        assert_eq!(
            metric.validate(),
            Err(CellRoleGateErrorV1::InvalidMetricValue(
                CellRoleMetricKindV1::PredictorNll
            ))
        );
    }
}
