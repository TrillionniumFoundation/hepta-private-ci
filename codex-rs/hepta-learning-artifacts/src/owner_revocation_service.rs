//! Revocation uses the same named writer service and uncertain-I/O fence as
//! publication. An independently signed CURRENT authorizes the exact denial.
use super::*;
use crate::StateChange;

#[derive(Clone, Debug)]
pub struct LearningArtifactRevokeRequestV1 {
    pub operation_id: StableId,
    pub change: StateChange,
    pub signed_current_head: SignedCurrentArtifactHeadV1,
    pub expected_registry_predecessor_head: Digest32,
    pub now: u64,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ArtifactRevocationReceiptV1 {
    pub operation_id: StableId,
    pub change: StateChange,
    pub registry_head_digest: Digest32,
    pub witness_digest: Digest32,
    pub state_digest: Digest32,
    pub acknowledged_at: u64,
    pub authority: AuthorityPosture,
}

impl LearningArtifactOwnerService {
    /// Append one irreversible registry Revoke and publish its authenticated
    /// CURRENT under the existing writer fence. Descendants become ineligible
    /// through the original registry lineage rules. This neither deletes
    /// material nor asserts an admission or release outcome.
    pub fn revoke(
        &mut self,
        request: LearningArtifactRevokeRequestV1,
    ) -> Result<ArtifactRevocationReceiptV1, LearningArtifactOwnerServiceError> {
        self.with_live_read_excluded(|service| {
            service.require_durable_withdrawal_floor()?;
            if service.draining {
                return Err(LearningArtifactOwnerServiceError::ShuttingDown);
            }
            if request.now < service.last_now {
                return Err(LearningArtifactOwnerServiceError::NonMonotonicTime);
            }
            service.last_now = request.now;
            if service.original_preparation_fenced.load(Ordering::Acquire) {
                return Err(ArtifactOwnerHostError::CurrentObservationUnsettled.into());
            }
            if let Some(operation) = &service.original_preparation_active {
                return Err(LearningArtifactOwnerServiceError::RecoveryRequired(
                    operation.clone(),
                ));
            }
            if let Some(blocked) = &service.recovery_required
                && blocked != &request.operation_id
            {
                return Err(LearningArtifactOwnerServiceError::RecoveryRequired(
                    blocked.clone(),
                ));
            }
            service.ensure_observation_guard()?;
            let operation_id = request.operation_id.clone();
            if let Err(error) = service.host.require_unretired_operation(&operation_id) {
                service.rejected_requests = service.rejected_requests.saturating_add(1);
                if !matches!(
                    &error,
                    ArtifactOwnerHostError::PublicationRetired
                        | ArtifactOwnerHostError::PublicationClosedWithoutAcknowledgement
                ) {
                    service.recovery_required = Some(operation_id);
                }
                service.release_settled_observation()?;
                return Err(error.into());
            }
            let fenced_retry = service.recovery_required.as_ref() == Some(&operation_id);
            let result = service.revoke_inner(&request);
            let result = match result {
                Ok(receipt) => {
                    service.recovery_required = None;
                    service.successful_requests = service.successful_requests.saturating_add(1);
                    Ok(receipt)
                }
                Err(error) => {
                    service.rejected_requests = service.rejected_requests.saturating_add(1);
                    service.recovery_required = Some(operation_id.clone());
                    let uncertain = matches!(
                        error,
                        LearningArtifactOwnerServiceError::Host(
                            ArtifactOwnerHostError::Indeterminate
                        ) | LearningArtifactOwnerServiceError::Host(
                            ArtifactOwnerHostError::Storage(
                                crate::ArtifactStorageError::Indeterminate
                            )
                        )
                    );
                    match service.host.recover_publication(&operation_id) {
                        Ok(None) if !uncertain && !fenced_retry => service.recovery_required = None,
                        Ok(Some(recovery))
                            if recovery.checkpoint.phase
                                == ArtifactPublicationPhaseV1::Acknowledged
                                && !uncertain
                                && !fenced_retry =>
                        {
                            service.recovery_required = None
                        }
                        Ok(Some(_)) | Ok(None) => {}
                        Err(recovery_error) => return Err(recovery_error.into()),
                    }
                    // An in-flight or uncertain write remains fenced. A rejected
                    // request against an already-settled operation cannot turn a
                    // known rejection into a new denial of service.
                    Err(error)
                }
            };
            service.release_settled_observation()?;
            result
        })
    }

    fn revoke_inner(
        &mut self,
        request: &LearningArtifactRevokeRequestV1,
    ) -> Result<ArtifactRevocationReceiptV1, LearningArtifactOwnerServiceError> {
        if request.signed_current_head.binding != self.storage_binding
            || Some(request.signed_current_head.withdrawal_scope_digest)
                != self.withdrawal_registry.scope_digest()
        {
            return Err(LearningArtifactOwnerServiceError::RequestMismatch);
        }
        self.host.require_no_pending_dataset_revocation()?;
        self.host
            .require_publication_capacity(&self.registry, Some(&request.operation_id))?;
        let prior = self.host.recover_publication(&request.operation_id)?;
        if prior.is_none()
            && self.registry.snapshot().head_digest != request.expected_registry_predecessor_head
        {
            return Err(LearningArtifactOwnerServiceError::RequestMismatch);
        }
        let predecessor = self.host.recover_registry_from_current_chain(
            request.expected_registry_predecessor_head,
            request.now,
        )?;
        let (checkpoint, _) = self.host.apply_revocation(
            request,
            &predecessor,
            self.withdrawal_registry.head_digest(),
        )?;
        if prior
            .is_some_and(|prior| prior.checkpoint.phase == ArtifactPublicationPhaseV1::Acknowledged)
        {
            self.terminal_replays = self.terminal_replays.saturating_add(1);
        }
        // An acknowledged historical retry must not replace a newer in-memory
        // registry with its old staged snapshot.
        self.registry = self.host.recover_current_registry(request.now)?;
        let registry = checkpoint
            .registry_receipt
            .ok_or(LearningArtifactOwnerServiceError::CheckpointShape)?;
        let witness = checkpoint
            .witness_receipt
            .ok_or(LearningArtifactOwnerServiceError::CheckpointShape)?;
        Ok(ArtifactRevocationReceiptV1 {
            operation_id: checkpoint.operation_id,
            change: request.change.clone(),
            registry_head_digest: registry.head_digest,
            witness_digest: witness.witness_digest,
            state_digest: checkpoint.state_digest,
            acknowledged_at: checkpoint
                .acknowledged_at
                .ok_or(LearningArtifactOwnerServiceError::CheckpointShape)?,
            authority: AuthorityPosture::DENY_ALL,
        })
    }
}
