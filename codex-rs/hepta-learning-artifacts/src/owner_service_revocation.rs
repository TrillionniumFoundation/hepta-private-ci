//! Serialized service entry points for the original owner's Revoke transaction.

use super::*;
use crate::DatasetRevocationPublicationReceiptV1;
use crate::DatasetRevocationRequest;
use crate::PreparedDatasetRevocation;

impl LearningArtifactOwnerService {
    /// Preview the exact successor for signing. Preparation changes no files or
    /// current selection and does not authenticate a withdrawal notice.
    pub fn prepare_dataset_revocation(
        &self,
        request: &DatasetRevocationRequest,
        now: u64,
    ) -> Result<PreparedDatasetRevocation, LearningArtifactOwnerServiceError> {
        self.require_durable_withdrawal_floor()?;
        self.require_settled_withdrawals()?;
        if self.original_preparation_fenced.load(Ordering::Acquire) {
            return Err(ArtifactOwnerHostError::CurrentObservationUnsettled.into());
        }
        if let Some(operation) = &self.original_preparation_active {
            return Err(LearningArtifactOwnerServiceError::RecoveryRequired(
                operation.clone(),
            ));
        }
        if self.draining {
            return Err(LearningArtifactOwnerServiceError::ShuttingDown);
        }
        if now < self.last_now {
            return Err(LearningArtifactOwnerServiceError::NonMonotonicTime);
        }
        if let Some(operation) = &self.recovery_required {
            return Err(LearningArtifactOwnerServiceError::RecoveryRequired(
                operation.clone(),
            ));
        }
        let observation = self.observe_settled_current()?;
        let prepared = self.host.prepare_published_dataset_revocation(
            self.registry.snapshot().head_digest,
            request,
            now,
        )?;
        observation.validate()?;
        Ok(prepared)
    }

    /// Persist a verified Revoke successor, its independent witness and signed
    /// CURRENT under the original writer fence. The request's source digest is
    /// the exact event digest of a matching notice in the host-installed scoped
    /// withdrawal frontier; evaluator identity must equal the authenticated head
    /// signer. The source host still authenticates and durably distributes that
    /// frontier. This ACK does not acknowledge a source outbox or erase model data.
    pub fn publish_dataset_revocation(
        &mut self,
        request: DatasetRevocationRequest,
        head: SignedCurrentArtifactHeadV1,
        now: u64,
    ) -> Result<DatasetRevocationPublicationReceiptV1, LearningArtifactOwnerServiceError> {
        self.with_live_read_excluded(|service| {
            service.require_durable_withdrawal_floor()?;
            service.require_settled_withdrawals()?;
            if service.original_preparation_fenced.load(Ordering::Acquire) {
                return Err(ArtifactOwnerHostError::CurrentObservationUnsettled.into());
            }
            if let Some(operation) = &service.original_preparation_active {
                return Err(LearningArtifactOwnerServiceError::RecoveryRequired(
                    operation.clone(),
                ));
            }
            if service.draining {
                return Err(LearningArtifactOwnerServiceError::ShuttingDown);
            }
            if now < service.last_now {
                return Err(LearningArtifactOwnerServiceError::NonMonotonicTime);
            }
            service.last_now = now;
            if let Some(operation) = &service.recovery_required
                && operation != &request.operation_id
            {
                return Err(LearningArtifactOwnerServiceError::RecoveryRequired(
                    operation.clone(),
                ));
            }
            if head.binding != service.storage_binding {
                return Err(LearningArtifactOwnerServiceError::RequestMismatch);
            }
            service.ensure_observation_guard()?;
            let result = (|| {
                match service.host.publish_dataset_revocation(
                    &request,
                    &head,
                    &service.withdrawal_registry,
                    now,
                ) {
                    Ok((receipt, replayed)) => {
                        // Preserve uncertainty until the actual CURRENT snapshot is read.
                        service.recovery_required = Some(request.operation_id);
                        service.registry = service.host.recover_current_registry(now)?;
                        service.recovery_required = None;
                        service.successful_requests =
                            service.successful_requests.saturating_add(/*rhs*/ 1);
                        if replayed {
                            service.terminal_replays =
                                service.terminal_replays.saturating_add(/*rhs*/ 1);
                        }
                        Ok(receipt)
                    }
                    Err(error) => {
                        service.rejected_requests =
                            service.rejected_requests.saturating_add(/*rhs*/ 1);
                        match service.host.pending_dataset_revocations() {
                            Ok(pending) if !pending.is_empty() => {
                                service.recovery_required = pending.into_iter().next()
                            }
                            Err(recovery_error) => {
                                service.recovery_required = Some(request.operation_id);
                                return Err(recovery_error.into());
                            }
                            Ok(_)
                                if matches!(
                                    &error,
                                    ArtifactOwnerHostError::Indeterminate
                                        | ArtifactOwnerHostError::Storage(
                                            crate::ArtifactStorageError::Indeterminate
                                        )
                                ) =>
                            {
                                service.recovery_required = Some(request.operation_id);
                            }
                            Ok(_)
                                if !matches!(&error, ArtifactOwnerHostError::IdentityConflict) =>
                            {
                                // A matching terminal operation can fail its final actual
                                // file read after ACK creation. Keep the service fenced.
                                match service
                                    .host
                                    .dataset_revocation_checkpoint_exists(&request.operation_id)
                                {
                                    Ok(true) => {
                                        service.recovery_required = Some(request.operation_id)
                                    }
                                    Ok(false) => {}
                                    Err(recovery_error) => {
                                        service.recovery_required = Some(request.operation_id);
                                        return Err(recovery_error.into());
                                    }
                                }
                            }
                            Ok(_) => {}
                        }
                        Err(error.into())
                    }
                }
            })();
            service.release_settled_observation()?;
            result
        })
    }
}
