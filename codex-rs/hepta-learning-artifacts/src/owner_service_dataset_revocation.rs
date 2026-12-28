//! Preview dataset revocation from exact persisted manifest provenance.

use super::*;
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
        Ok(self.host.prepare_published_dataset_revocation(
            self.registry.snapshot().head_digest,
            request,
            now,
        )?)
    }
}
