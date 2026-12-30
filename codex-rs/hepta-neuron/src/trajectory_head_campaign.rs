//! Observe real current-generation features under one fixed campaign objective.
//! The host supplies its actually adopted head and expected campaign snapshot.
//! Equality checks preserve that declaration; they do not prove host currentness,
//! source permission, teacher truth, candidate adoption or publication authority.

use codex_hepta_infer_core::durable_control::native::NativeRunRecord;
use codex_hepta_types::Digest32;
use codex_hepta_types::Digest32Builder;

use crate::AnchoredCellHeadCampaignV1;
use crate::CellHeadV1;
use crate::TrajectoryHeadErrorV1;
use crate::TrajectoryHeadObservationV1;
use crate::TrajectoryHeadSampleV1;
use crate::trajectory_head::TrajectoryHeadBindingV1;
use crate::trajectory_head::validated_native_label_v1;
use crate::trajectory_head_mcp::validated_mcp_label_v1;

/// Explicit bridge from a current head to the campaign's original observation
/// contract. The feature batch is never cloned with a replacement generation.
/// The host must retain the same current head/campaign pair through admission.
pub struct TrajectoryCampaignObservationV1<'a> {
    pub observation: TrajectoryHeadObservationV1<'a>,
    pub campaign: &'a AnchoredCellHeadCampaignV1,
    pub current_head: &'a CellHeadV1,
    pub expected_campaign_digest: Digest32,
}

impl TrajectoryHeadSampleV1 {
    /// Apply the same bounded native-source checks as the fixed-contract entry.
    pub fn from_campaign_native(
        observed: &TrajectoryCampaignObservationV1<'_>,
        record: &NativeRunRecord,
    ) -> Result<Self, TrajectoryHeadErrorV1> {
        let (digest, label) = validated_native_label_v1(observed.observation.source, record)?;
        Self::from_bound_label(TrajectoryHeadBindingV1::Campaign(observed), digest, label)
    }

    /// Apply the same strict MCP wire parser as the fixed-contract entry.
    pub fn from_campaign_mcp(
        observed: &TrajectoryCampaignObservationV1<'_>,
        request: &str,
        response: &str,
    ) -> Result<Self, TrajectoryHeadErrorV1> {
        let (digest, label) =
            validated_mcp_label_v1(observed.observation.source, request, response)?;
        Self::from_bound_label(TrajectoryHeadBindingV1::Campaign(observed), digest, &label)
    }
}

impl TrajectoryCampaignObservationV1<'_> {
    pub(crate) fn projection_digest(
        &self,
        original_projection_digest: Digest32,
        contract_digest: Digest32,
    ) -> Result<Digest32, TrajectoryHeadErrorV1> {
        use TrajectoryHeadErrorV1 as E;
        let observed = &self.observation;
        let contract = observed.contract;
        let head = self.current_head;
        if self.expected_campaign_digest != self.campaign.digest()
            || head != self.campaign.head()
            || contract != &self.campaign.anchor_declaration().contract
            || head.cell_id() != observed.cell_id
            || head.encoder_digest() != contract.encoder_digest
            || head.input_width() != contract.feature_width
            || head.action_width() != contract.action_ids.len()
        {
            return Err(E::ContractMismatch);
        }
        if observed.features.generation() != head.generation() {
            return Err(E::ProjectionMismatch);
        }
        let mut digest = Digest32Builder::default();
        digest.update(b"hepta.trajectory-head.campaign-projection.v1\0");
        for pin in [
            original_projection_digest,
            contract_digest,
            self.campaign.digest(),
            head.head_digest(),
            observed.features.encoder_digest(),
        ] {
            digest.update(pin.as_array());
        }
        digest.update(&observed.features.generation().get().to_be_bytes());
        let cell = observed.cell_id.as_str().as_bytes();
        digest.update(&(cell.len() as u64).to_be_bytes());
        digest.update(cell);
        Ok(digest.finish())
    }
}

#[cfg(test)]
#[path = "trajectory_head_campaign_tests.rs"]
mod tests;
