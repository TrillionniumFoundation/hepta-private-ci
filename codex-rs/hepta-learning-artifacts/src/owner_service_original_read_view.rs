//! Explicit original physical read-view profile on the current artifact owner.
//!
//! Default opening and its authenticated-frontier requirement stay unchanged.
//! The same exclusive writer publishes the original bounded snapshot; disk data
//! cannot substitute a newer authenticated startup input or renew authority.

use super::*;

impl LearningArtifactOwnerService {
    /// Open the current service, then publish its authenticated withdrawal
    /// snapshot for original physical readers. This opens no second writer.
    #[cfg(target_os = "linux")]
    pub fn open_with_original_read_view(
        config: LearningArtifactOwnerServiceConfigV1,
    ) -> Result<Self, LearningArtifactOwnerServiceError> {
        Self::enable_original_read_view(Self::open(config)?)
    }

    /// Keep complete V2 provenance while enabling the explicit physical profile.
    /// The same existing writer and independently authenticated startup cut remain.
    #[cfg(target_os = "linux")]
    pub fn open_with_complete_provenance_and_original_read_view(
        config: LearningArtifactOwnerServiceConfigV1,
    ) -> Result<Self, LearningArtifactOwnerServiceError> {
        Self::enable_original_read_view(Self::open_with_complete_provenance(config)?)
    }

    #[cfg(target_os = "linux")]
    fn enable_original_read_view(
        mut service: Self,
    ) -> Result<Self, LearningArtifactOwnerServiceError> {
        service.ensure_observation_guard()?;
        let recovered = service.host.recover_original_withdrawal_frontier(
            &service.withdrawal_registry,
            service.storage_binding,
        )?;
        if recovered.snapshot() != service.withdrawal_registry.snapshot() {
            return Err(ArtifactOwnerHostError::WithdrawalFloorConflict.into());
        }
        service.host.require_original_withdrawal_frontier(
            &service.withdrawal_registry,
            service.storage_binding,
        )?;
        service.original_withdrawal_frontier = Some(service.withdrawal_registry.clone());
        service.release_settled_observation()?;
        Ok(service)
    }

    /// Read an exact historical ACK from this explicitly opened profile.
    /// This is DENY_ALL checkpoint evidence, not current selection, a renewed
    /// grant, or permission to execute or resume the publication.
    pub fn read_original_publication(
        &self,
        operation: &StableId,
    ) -> Result<ArtifactPublicationReceiptV1, LearningArtifactOwnerServiceError> {
        self.require_durable_withdrawal_floor()?;
        if self.original_withdrawal_frontier.is_none() {
            return Err(LearningArtifactOwnerServiceError::InvalidConfiguration);
        }
        let retained = self
            .host
            .recover_publication(operation)?
            .ok_or(ArtifactOwnerHostError::CheckpointMissing)?;
        if retained.checkpoint.phase != ArtifactPublicationPhaseV1::Acknowledged {
            return Err(ArtifactOwnerHostError::Indeterminate.into());
        }
        receipt_from_checkpoint(&retained.checkpoint)
    }
}
