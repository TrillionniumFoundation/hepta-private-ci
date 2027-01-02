//! Compatibility exports of the single current Types contract.

pub use codex_hepta_types::ROLE_SPLIT_METRIC_BINDING_SCHEMA_V1;
pub use codex_hepta_types::RoleSplitMetricAdmissionReceiptV1;
pub use codex_hepta_types::RoleSplitMetricAdmissionV1;
pub use codex_hepta_types::RoleSplitMetricBindingErrorV1;
pub use codex_hepta_types::RoleSplitMetricBindingSetV1;
pub use codex_hepta_types::RoleSplitMetricObservationBindingV1;

#[cfg(test)]
use crate::CellRoleMetricProfileV1;
#[cfg(test)]
use crate::CellRoleMetricReceiptV1;
#[cfg(test)]
use codex_hepta_types::AuthorityPosture;
#[cfg(test)]
use codex_hepta_types::CellRoleV1;
#[cfg(test)]
use codex_hepta_types::CellSplitV1;
#[cfg(test)]
use codex_hepta_types::Digest32;
#[cfg(test)]
use codex_hepta_types::Generation;
#[cfg(test)]
use codex_hepta_types::StableId;

#[cfg(test)]
fn digest_admission(receipt: &RoleSplitMetricAdmissionReceiptV1) -> Digest32 {
    let mut bytes = b"hepta.cell-role.role-split-metric-admission.v1".to_vec();
    bytes.push(receipt.role.tag());
    bytes.extend_from_slice(receipt.parent_cell_id.as_str().as_bytes());
    bytes.extend_from_slice(&receipt.successor_generation.get().to_be_bytes());
    bytes.extend_from_slice(receipt.split_subject_digest.as_array());
    bytes.extend_from_slice(receipt.binding_digest.as_array());
    bytes.extend_from_slice(receipt.proposer_id.as_str().as_bytes());
    bytes.extend_from_slice(receipt.evaluator_id.as_str().as_bytes());
    Digest32::of_bytes(&bytes)
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::CellRoleMetricV1;

    #[test]
    fn generic_binding_covers_all_communication_metrics() {
        let digest = |value: u8| Digest32::of_bytes(&[value]);
        let profile = CellRoleMetricProfileV1::standard_for_role(
            CellRoleV1::Communication,
            digest(1),
            digest(2),
            digest(3),
            digest(4),
        );
        let cell_id = StableId::new("communication.cell").expect("cell");
        let proposer_id = StableId::new("proposer").expect("proposer");
        let evaluator_id = StableId::new("evaluator").expect("evaluator");
        let metrics = profile
            .required_metrics
            .iter()
            .enumerate()
            .map(|(index, kind)| CellRoleMetricV1 {
                kind: *kind,
                unit: kind.unit(),
                value: 100,
                sample_count: 10,
                observation_digest: digest(10 + index as u8),
            })
            .collect::<Vec<_>>();
        let mut metrics = CellRoleMetricReceiptV1 {
            cell_id,
            generation: Generation::new(/*value*/ 2).expect("generation"),
            role: CellRoleV1::Communication,
            proposer_id,
            evaluator_id,
            profile_digest: profile.content_digest().expect("profile"),
            baseline_digest: profile.no_change_baseline_digest,
            evaluation_window_digest: profile.future_window_digest,
            metrics,
            evidence_digest: digest(30),
            authority: AuthorityPosture::DENY_ALL,
        };
        let observations = metrics
            .metrics
            .iter()
            .map(|metric| RoleSplitMetricObservationBindingV1 {
                kind: metric.kind,
                observation_digest: metric.observation_digest,
            })
            .collect::<Vec<_>>();
        let bindings = RoleSplitMetricBindingSetV1 {
            role: CellRoleV1::Communication,
            profile_digest: profile.content_digest().expect("profile"),
            metric_receipt_digest: metrics.content_digest(&profile).expect("metrics"),
            observations,
            authority: AuthorityPosture::DENY_ALL,
        };
        bindings
            .validate_against(&profile, &metrics)
            .expect("validate");
        metrics.metrics[0].observation_digest = Digest32::of_bytes(b"tamper");
        assert!(bindings.validate_against(&profile, &metrics).is_err());
    }
}

#[cfg(test)]
#[path = "role_split_metric_verification_tests.rs"]
mod verification_tests;
