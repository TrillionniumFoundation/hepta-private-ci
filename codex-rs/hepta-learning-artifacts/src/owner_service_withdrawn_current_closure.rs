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
            let closed = match service.host.close_withdrawn_current(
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
            service.registry = service.host.recover_current_registry(now)?;
            service.recovery_required = None;
            service.release_settled_observation()?;
            Ok(closed)
        })
    }
}
