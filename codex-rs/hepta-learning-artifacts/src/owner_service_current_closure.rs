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
        self.with_live_read_excluded(|service| {
            service.require_durable_withdrawal_floor()?;
            if service.draining {
                return Err(LearningArtifactOwnerServiceError::ShuttingDown);
            }
            if now < service.last_now {
                return Err(LearningArtifactOwnerServiceError::NonMonotonicTime);
            }
            service.last_now = now;
            if let Some(blocked) = &service.recovery_required
                && blocked != &request.operation_id
            {
                return Err(LearningArtifactOwnerServiceError::RecoveryRequired(
                    blocked.clone(),
                ));
            }
            service.ensure_observation_guard()?;
            let previous_recovery = service.recovery_required.clone();
            match service.host.recover_publication(&request.operation_id) {
                Ok(Some(recovery))
                    if recovery.checkpoint.phase != ArtifactPublicationPhaseV1::Acknowledged =>
                {
                    service.recovery_required = Some(request.operation_id.clone());
                }
                Ok(Some(_)) | Ok(None) => {}
                Err(error) => {
                    service.recovery_required = Some(request.operation_id.clone());
                    return Err(error.into());
                }
            }
            service.validate_request(request)?;
            let closed = match service.host.close_current_after_withdrawal(
                &request.operation_id,
                &request.admission,
                &request.signed_current_head,
                &service.withdrawal_registry,
                service.storage_binding,
                now,
            ) {
                Ok(closed) => closed,
                Err(
                    error @ (ArtifactOwnerHostError::PublicationRetired
                    | ArtifactOwnerHostError::PublicationClosedWithoutAcknowledgement),
                ) => {
                    service.recovery_required = previous_recovery;
                    service.release_settled_observation()?;
                    return Err(error.into());
                }
                Err(error) => {
                    service.release_settled_observation()?;
                    return Err(error.into());
                }
            };
            // RegistryDurable can lag a fully written CURRENT. Install the actual
            // newest registry, not the stale in-process predecessor or a pretend ACK.
            let registry = service.host.recover_current_registry(now)?;
            service.registry = registry;
            service.recovery_required = None;
            service.release_settled_observation()?;
            Ok(closed)
        })
    }
}
