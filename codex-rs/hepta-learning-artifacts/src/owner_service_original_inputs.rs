//! Actual original withdrawal records and exact-operation readback.
//!
//! The same service and retained writer File publish the complete records and
//! the modern local floor. Neither read API resumes or admits publication.

use codex_hepta_types::StableId;

use super::LearningArtifactOwnerService;
use super::LearningArtifactOwnerServiceError;
use super::receipt_from_checkpoint;
use crate::ArtifactOwnerHostError;
use crate::ArtifactPublicationPhaseV1;
use crate::ArtifactPublicationReceiptV1;

impl LearningArtifactOwnerService {
    /// Read the actual acknowledged operation without a write or fresh grant.
    /// Pending or malformed phases remain errors. The returned receipt still
    /// carries DENY_ALL and is not a current selection or admission capability.
    pub fn read_original_publication(
        &self,
        operation: &StableId,
    ) -> Result<ArtifactPublicationReceiptV1, LearningArtifactOwnerServiceError> {
        self.require_original_withdrawal()?;
        let retained = self
            .host
            .recover_publication(operation)?
            .ok_or(ArtifactOwnerHostError::CheckpointMissing)?;
        if retained.checkpoint.phase != ArtifactPublicationPhaseV1::Acknowledged {
            return Err(ArtifactOwnerHostError::Indeterminate.into());
        }
        receipt_from_checkpoint(&retained.checkpoint)
    }

    pub(super) fn require_original_withdrawal(&self) -> Result<(), ArtifactOwnerHostError> {
        if !self.withdrawals_settled() {
            return Err(ArtifactOwnerHostError::Indeterminate);
        }
        self.host.require_original_withdrawal_frontier(
            &self.withdrawal_registry,
            self.storage_binding,
        )?;
        self.controls
            .require_complete_withdrawal_floor(&self.withdrawal_registry)
    }

    pub(super) fn persist_original_withdrawal_frontier(
        &mut self,
    ) -> Result<(), LearningArtifactOwnerServiceError> {
        // The newer in-memory frontier is never rolled back on failure. Exact
        // retries use the actual physical intent and complete the same target.
        self.original_withdrawal_pending = true;
        let recovered = self.host.recover_original_withdrawal_frontier(
            &self.withdrawal_registry,
            self.storage_binding,
        )?;
        if recovered.snapshot() != self.withdrawal_registry.snapshot() {
            return Err(ArtifactOwnerHostError::CurrentHeadRollback.into());
        }
        self.original_withdrawal_pending = false;
        Ok(())
    }
}
