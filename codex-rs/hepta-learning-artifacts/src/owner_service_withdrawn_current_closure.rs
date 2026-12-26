//! End only an already-CURRENT, unacknowledged operation with a withdrawn source.

use super::*;
use crate::ArtifactWithdrawnCurrentClosureV1;

impl LearningArtifactOwnerService {
    /// Record DENY_ALL history after an actual source withdrawal. This retains
    /// the full original admission and all immutable publication evidence, but
    /// never fabricates an ACK, rolls back CURRENT, or grants artifact use.
    /// An expired manifest without a matching withdrawal is not eligible for
    /// this profile. The latest signed head, trust and writer lease must still
    /// pass the original current-time gates. Requires Unix directory fsync and
    /// same-directory create-only hard links; no platform fallback is used.
    pub fn close_withdrawn_pending_current(
        &mut self,
        request: &LearningArtifactPublishRequestV1,
        now: u64,
    ) -> Result<ArtifactWithdrawnCurrentClosureV1, LearningArtifactOwnerServiceError> {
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
        let closed = match self.host.close_withdrawn_current(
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
        self.registry = self.host.recover_current_registry(now)?;
        self.recovery_required = None;
        self.release_settled_observation()?;
        Ok(closed)
    }
}
