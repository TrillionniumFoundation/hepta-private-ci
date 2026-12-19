//! Explicit historical completion of an actual CURRENT, never an invented ACK.

use super::*;
use crate::ArtifactCurrentClosureV1;

impl LearningArtifactOwnerService {
    /// Close an ordinary already-CURRENT operation whose withdrawal frontier
    /// moved but whose full manifest remained admissible at this closing cut.
    /// The original request is rechecked, not replaced with bare caller digests.
    /// The returned history grants no current use and cannot mint an old ACK.
    /// Requires Unix directory sync and same-directory atomic hard links;
    /// unsupported hosts or filesystems refuse before completing this profile.
    pub fn close_pending_current_after_withdrawal(
        &mut self,
        request: &LearningArtifactPublishRequestV1,
        now: u64,
    ) -> Result<ArtifactCurrentClosureV1, LearningArtifactOwnerServiceError> {
        self.require_durable_withdrawal_floor()?;
        if self.draining {
            return Err(LearningArtifactOwnerServiceError::ShuttingDown);
        }
        if now < self.last_now {
            return Err(LearningArtifactOwnerServiceError::NonMonotonicTime);
        }
        self.last_now = now;
        if let Some(blocked) = &self.recovery_required
            && blocked != &request.operation_id
        {
            return Err(LearningArtifactOwnerServiceError::RecoveryRequired(
                blocked.clone(),
            ));
        }
        self.ensure_observation_guard()?;
        let previous_recovery = self.recovery_required.clone();
        match self.host.recover_publication(&request.operation_id) {
            Ok(Some(recovery))
                if recovery.checkpoint.phase != ArtifactPublicationPhaseV1::Acknowledged =>
            {
                self.recovery_required = Some(request.operation_id.clone());
            }
            Ok(Some(_)) | Ok(None) => {}
            Err(error) => {
                self.recovery_required = Some(request.operation_id.clone());
                return Err(error.into());
            }
        }
        self.validate_request(request)?;
        let closed = match self.host.close_current_after_withdrawal(
            &request.operation_id,
            &request.admission,
            &request.signed_current_head,
            &self.withdrawal_registry,
            self.storage_binding,
            now,
        ) {
            Ok(closed) => closed,
            Err(
                error @ (ArtifactOwnerHostError::PublicationRetired
                | ArtifactOwnerHostError::PublicationClosedWithoutAcknowledgement),
            ) => {
                self.recovery_required = previous_recovery;
                self.release_settled_observation()?;
                return Err(error.into());
            }
            Err(error) => {
                self.release_settled_observation()?;
                return Err(error.into());
            }
        };
        // RegistryDurable can lag a fully written CURRENT. Install the actual
        // newest registry, not the stale in-process predecessor or a pretend ACK.
        let registry = self.host.recover_current_registry(now)?;
        self.registry = registry;
        self.recovery_required = None;
        self.release_settled_observation()?;
        Ok(closed)
    }
}
