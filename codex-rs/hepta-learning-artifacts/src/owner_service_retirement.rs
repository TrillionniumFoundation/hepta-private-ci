//! Explicit disposition of the existing sole-owner recovery fence.

use super::*;
use crate::ArtifactPublicationRetirementV1;

impl LearningArtifactOwnerService {
    /// Stop only an unpublished pending operation whose exact withdrawal cut
    /// advanced. This does not acknowledge it or revoke a published artifact.
    /// The trusted host supplies `now`; no caller-supplied retirement is accepted.
    /// This profile requires Unix directory sync and same-directory hard links.
    /// Unsupported hosts or filesystems refuse; existing publication is unchanged.
    pub fn retire_pending_after_withdrawal(
        &mut self,
        operation: &StableId,
        now: u64,
    ) -> Result<ArtifactPublicationRetirementV1, LearningArtifactOwnerServiceError> {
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
                && blocked != operation
            {
                return Err(LearningArtifactOwnerServiceError::RecoveryRequired(
                    blocked.clone(),
                ));
            }
            service.ensure_observation_guard()?;
            let previous_recovery = service.recovery_required.clone();
            match service.host.recover_publication(operation) {
                Ok(Some(recovery))
                    if recovery.checkpoint.phase != ArtifactPublicationPhaseV1::Acknowledged =>
                {
                    service.recovery_required = Some(operation.clone());
                }
                Ok(Some(_)) | Ok(None) => {}
                Err(error) => {
                    service.recovery_required = Some(operation.clone());
                    return Err(error.into());
                }
            }
            // On any write/sync/readback failure the uncertainty fence stays set.
            // The Host method requires &mut service for the whole CURRENT-to-terminal
            // interval in addition to the original lifetime cross-process OS lock.
            let receipt = match service.host.retire_unpublished_after_withdrawal(
                operation,
                &service.withdrawal_registry,
                service.storage_binding,
                now,
            ) {
                Ok(receipt) => receipt,
                Err(error @ ArtifactOwnerHostError::PublicationClosedWithoutAcknowledgement) => {
                    service.recovery_required = previous_recovery;
                    service.release_settled_observation()?;
                    return Err(error.into());
                }
                Err(error) => {
                    service.release_settled_observation()?;
                    return Err(error.into());
                }
            };
            service.recovery_required = None;
            service.release_settled_observation()?;
            Ok(receipt)
        })
    }
}
