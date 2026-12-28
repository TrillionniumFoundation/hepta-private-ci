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
        self.require_settled_withdrawals()?;
        if self.draining {
            return Err(LearningArtifactOwnerServiceError::ShuttingDown);
        }
        if self.original_preparation_fenced.load(Ordering::Acquire) {
            return Err(ArtifactOwnerHostError::Indeterminate.into());
        }
        if self.original_preparation_active {
            return Err(LearningArtifactOwnerServiceError::RecoveryRequired(
                self.recovery_required
                    .clone()
                    .unwrap_or_else(|| operation.clone()),
            ));
        }
        if now < self.last_now {
            return Err(LearningArtifactOwnerServiceError::NonMonotonicTime);
        }
        self.last_now = now;
        if let Some(blocked) = &self.recovery_required
            && blocked != operation
        {
            return Err(LearningArtifactOwnerServiceError::RecoveryRequired(
                blocked.clone(),
            ));
        }
        self.ensure_observation_guard()?;
        let previous_recovery = self.recovery_required.clone();
        match self.host.recover_publication(operation) {
            Ok(Some(recovery))
                if recovery.checkpoint.phase != ArtifactPublicationPhaseV1::Acknowledged =>
            {
                self.recovery_required = Some(operation.clone());
            }
            Ok(Some(_)) | Ok(None) => {}
            Err(error) => {
                self.recovery_required = Some(operation.clone());
                return Err(error.into());
            }
        }
        // Retain the actual operation fence before a full inventory scan can
        // reject damaged checkpoints or a foreign terminal staging entry.
        self.host.require_settled_revocations()?;
        // On any write/sync/readback failure the uncertainty fence stays set.
        // The Host method requires &mut self for the whole CURRENT-to-terminal
        // interval in addition to the original lifetime cross-process OS lock.
        let receipt = match self.host.retire_unpublished_after_withdrawal(
            operation,
            &self.withdrawal_registry,
            self.storage_binding,
            now,
        ) {
            Ok(receipt) => receipt,
            Err(error @ ArtifactOwnerHostError::PublicationClosedWithoutAcknowledgement) => {
                self.recovery_required = previous_recovery;
                if self.recovery_required.is_none() {
                    self.observation_guard = None;
                }
                return Err(error.into());
            }
            Err(error) => return Err(error.into()),
        };
        self.recovery_required = None;
        self.observation_guard = None;
        Ok(receipt)
    }
}
