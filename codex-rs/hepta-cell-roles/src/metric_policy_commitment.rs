use codex_hepta_types::CellRoleV1;
use codex_hepta_types::Digest32;

use super::CellRoleMetricKindV1;
use super::RoleMetricAcceptancePolicyV1;
use super::RoleMetricPolicyErrorV1;
use super::RoleMetricThresholdV1;

const THRESHOLD_COMMITMENT_DOMAIN: &[u8] = b"hepta.cell-role.metric-threshold-commitment.v1";

impl RoleMetricAcceptancePolicyV1 {
    /// Commit the complete threshold declaration before creating its profile.
    /// The profile and whole-policy digests are excluded to avoid a hash cycle.
    pub fn threshold_commitment(
        role: CellRoleV1,
        thresholds: &[RoleMetricThresholdV1],
    ) -> Result<Digest32, RoleMetricPolicyErrorV1> {
        let required = CellRoleMetricKindV1::standard_for_role(role);
        if thresholds.len() != required.len() {
            return Err(RoleMetricPolicyErrorV1::MetricSetMismatch);
        }
        for (index, threshold) in thresholds.iter().enumerate() {
            threshold.validate(role)?;
            if thresholds[..index]
                .iter()
                .any(|previous| previous.kind == threshold.kind)
            {
                return Err(RoleMetricPolicyErrorV1::DuplicateMetric(threshold.kind));
            }
        }
        let mut bytes = THRESHOLD_COMMITMENT_DOMAIN.to_vec();
        bytes.push(role.tag());
        bytes.extend_from_slice(&(required.len() as u64).to_be_bytes());
        for kind in required {
            let threshold = thresholds
                .iter()
                .find(|threshold| threshold.kind == *kind)
                .ok_or(RoleMetricPolicyErrorV1::MissingMetric(*kind))?;
            bytes.push(kind.tag());
            bytes.push(threshold.direction.tag());
            bytes.extend_from_slice(&threshold.threshold_value.to_be_bytes());
            bytes.extend_from_slice(&threshold.tolerance.to_be_bytes());
            bytes.extend_from_slice(&threshold.minimum_sample_count.to_be_bytes());
        }
        Ok(Digest32::of_bytes(&bytes))
    }
}
