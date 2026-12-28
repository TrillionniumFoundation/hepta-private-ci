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
                    .unwrap_or_else(|| request.operation_id.clone()),
            ));
        }
        if now < self.last_now {
            return Err(LearningArtifactOwnerServiceError::NonMonotonicTime);
        }
        if let Some(operation) = &self.recovery_required {
            return Err(LearningArtifactOwnerServiceError::RecoveryRequired(
                operation.clone(),
            ));
        }
        // A preview grants no authority, but must read one stable physical
        // owner snapshot under the same observation fence as publication.
        let _observation_guard = self.host.acquire_current_observation_exclusive()?;
        Ok(self.host.prepare_published_dataset_revocation(
            self.registry.snapshot().head_digest,
            request,
            now,
        )?)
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
                    .unwrap_or_else(|| request.operation_id.clone()),
            ));
        }
        if now < self.last_now {
            return Err(LearningArtifactOwnerServiceError::NonMonotonicTime);
        }
        self.last_now = now;
        if let Some(operation) = &self.recovery_required
            && operation != &request.operation_id
        {
            return Err(LearningArtifactOwnerServiceError::RecoveryRequired(
                operation.clone(),
            ));
        }
        if head.binding != self.storage_binding {
            return Err(LearningArtifactOwnerServiceError::RequestMismatch);
        }
        self.ensure_observation_guard()?;
        let result = match self.host.publish_dataset_revocation(
            &request,
            &head,
            &self.withdrawal_registry,
            now,
        ) {
            Ok((receipt, replayed)) => {
                // Preserve uncertainty until the actual CURRENT snapshot is read.
                self.recovery_required = Some(request.operation_id);
                self.registry = self.host.recover_current_registry(now)?;
                self.recovery_required = None;
                self.successful_requests = self.successful_requests.saturating_add(/*rhs*/ 1);
                if replayed {
                    self.terminal_replays = self.terminal_replays.saturating_add(/*rhs*/ 1);
                }
                Ok(receipt)
            }
            Err(error) => {
                self.rejected_requests = self.rejected_requests.saturating_add(/*rhs*/ 1);
                match self.host.pending_dataset_revocations() {
                    Ok(pending) if pending.len() > 1 => {
                        self.recovery_required = Some(request.operation_id);
                        return Err(LearningArtifactOwnerServiceError::RecoveryConflict);
                    }
                    Ok(pending) if !pending.is_empty() => {
                        self.recovery_required = pending.into_iter().next()
                    }
                    Err(recovery_error) => {
                        self.recovery_required = Some(request.operation_id);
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
                        self.recovery_required = Some(request.operation_id);
                    }
                    Ok(_) if !matches!(&error, ArtifactOwnerHostError::IdentityConflict) => {
                        // A matching terminal operation can fail its final actual
                        // file read after ACK creation. Keep the service fenced.
                        match self
                            .host
                            .dataset_revocation_checkpoint_exists(&request.operation_id)
                        {
                            Ok(true) => self.recovery_required = Some(request.operation_id),
                            Ok(false) => {}
                            Err(recovery_error) => {
                                self.recovery_required = Some(request.operation_id);
                                return Err(recovery_error.into());
                            }
                        }
                    }
                    Ok(_) => {}
                }
                Err(error.into())
            }
        };
        if self.recovery_required.is_none() {
            self.observation_guard = None;
        }
        result
    }
}

#[cfg(test)]
#[path = "owner_dataset_revocation_service_tests.rs"]
mod tests;
