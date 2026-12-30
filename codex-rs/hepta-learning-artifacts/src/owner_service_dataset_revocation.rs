//! Preview and publish dataset revocation through the original owner fence.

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
        if self.draining || self.host.has_durable_drain(self.storage_binding)? {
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
        if self.original_preparation_fenced.load(Ordering::Acquire)
            || self.original_preparation_active
        {
            return Err(ArtifactOwnerHostError::Indeterminate.into());
        }
        self.host.require_no_pending_dataset_revocation()?;
        Ok(self.host.prepare_published_dataset_revocation(
            self.registry.snapshot().head_digest,
            request,
            now,
        )?)
    }

    /// Persist an authenticated dataset Revoke successor under the original
    /// writer and observation fences. The request identifies an exact notice in
    /// the installed withdrawal frontier; this receipt does not acknowledge a
    /// source outbox or erase model data. An acknowledged retry recovers actual
    /// CURRENT and never restores the operation's historical registry in memory.
    pub fn publish_dataset_revocation(
        &mut self,
        request: DatasetRevocationRequest,
        head: SignedCurrentArtifactHeadV1,
        now: u64,
    ) -> Result<DatasetRevocationPublicationReceiptV1, LearningArtifactOwnerServiceError> {
        self.require_settled_withdrawals()?;
        if self.draining || self.host.has_durable_drain(self.storage_binding)? {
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
        let operation_id = request.operation_id.clone();
        let fenced_retry = self.recovery_required.as_ref() == Some(&operation_id);
        let result = match self.host.publish_dataset_revocation(
            &request,
            &head,
            &self.withdrawal_registry,
            now,
        ) {
            Ok((receipt, replayed)) => {
                // Keep both the service and its observation lock fenced if the
                // final actual-CURRENT recovery fails after durable ACK.
                self.recovery_required = Some(operation_id);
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
                // Recovery reads may themselves fail. Establish the fence
                // before either read so no error path releases observation.
                self.recovery_required = Some(operation_id.clone());
                let pending = self.host.pending_dataset_revocations()?;
                if pending.len() > 1 {
                    return Err(LearningArtifactOwnerServiceError::RecoveryConflict);
                }
                let uncertain = matches!(
                    &error,
                    ArtifactOwnerHostError::Indeterminate
                        | ArtifactOwnerHostError::Storage(
                            crate::ArtifactStorageError::Indeterminate
                        )
                );
                if let Some(pending_operation) = pending.first() {
                    self.recovery_required = Some(pending_operation.clone());
                } else if let ArtifactOwnerHostError::DatasetRevocationRecoveryRequired(blocked) =
                    &error
                {
                    // This can name an unfinished ordinary checkpoint. Do not
                    // disguise it as a dataset or ordinary receipt.
                    self.recovery_required = Some(blocked.clone());
                } else if !uncertain
                    && !fenced_retry
                    && (matches!(&error, ArtifactOwnerHostError::IdentityConflict)
                        || !self
                            .host
                            .dataset_revocation_checkpoint_exists(&operation_id)?)
                {
                    // A deterministic rejection before a checkpoint, or a
                    // conflicting request for an already-settled identity,
                    // creates no recovery work. A matching ACK whose final
                    // file checks fail stays fenced for an exact retry.
                    self.recovery_required = None;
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
