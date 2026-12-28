//! Serialized restoration of one previously committed manifest preimage.

use super::*;
use crate::ManifestProvenanceRestorePlanV1;
use crate::ManifestProvenanceRestoreReceiptV1;

impl LearningArtifactOwnerService {
    /// Prepare a bounded restoration for a live V2/V3 commitment whose sidecar
    /// is missing. `original` is the retained canonical V2 commitment body, not
    /// a digest, a proposed dataset list or the storage envelope. No files change.
    /// `now` comes from the trusted host clock. The plan grants no authority.
    pub fn prepare_restore_manifest_provenance_v1(
        &mut self,
        expected_current: &SignedCurrentArtifactHeadV1,
        artifact_id: &StableId,
        original: &[u8],
        now: u64,
    ) -> Result<ManifestProvenanceRestorePlanV1, LearningArtifactOwnerServiceError> {
        self.check_manifest_provenance_restore_request(expected_current, now)?;
        let _observation_guard = self.host.acquire_current_observation_exclusive()?;
        Ok(self.host.prepare_restore_manifest_provenance_v1(
            expected_current,
            artifact_id,
            original,
            now,
        )?)
    }

    /// Revalidate and create only the exact missing sidecar. Exact existing bytes
    /// are an idempotent retry; corrupt or partial files stay explicit failures.
    /// CURRENT, registry events, withdrawal frontiers and grants never change.
    /// Other missing registrations still prevent global dataset-Revoke preparation.
    pub fn restore_manifest_provenance_v1(
        &mut self,
        plan: &ManifestProvenanceRestorePlanV1,
        now: u64,
    ) -> Result<ManifestProvenanceRestoreReceiptV1, LearningArtifactOwnerServiceError> {
        if now < plan.prepared_at {
            return Err(LearningArtifactOwnerServiceError::NonMonotonicTime);
        }
        self.check_manifest_provenance_restore_request(&plan.expected_current, now)?;
        let _observation_guard = self.host.acquire_current_observation_exclusive()?;
        Ok(self.host.restore_manifest_provenance_v1(plan, now)?)
    }

    fn check_manifest_provenance_restore_request(
        &mut self,
        expected_current: &SignedCurrentArtifactHeadV1,
        now: u64,
    ) -> Result<(), LearningArtifactOwnerServiceError> {
        self.require_settled_withdrawals()?;
        if self.original_preparation_fenced.load(Ordering::Acquire) {
            return Err(ArtifactOwnerHostError::Indeterminate.into());
        }
        if self.draining || self.host.has_durable_drain(self.storage_binding)? {
            self.draining = true;
            return Err(LearningArtifactOwnerServiceError::ShuttingDown);
        }
        if now < self.last_now {
            return Err(LearningArtifactOwnerServiceError::NonMonotonicTime);
        }
        self.last_now = now;
        if let Some(operation) = &self.recovery_required {
            return Err(LearningArtifactOwnerServiceError::RecoveryRequired(
                operation.clone(),
            ));
        }
        // Active preparation normally retains its operation above. An
        // inconsistent process-local continuation is also a closed boundary.
        if self.original_preparation_active {
            return Err(ArtifactOwnerHostError::Indeterminate.into());
        }
        if expected_current.binding != self.storage_binding
            || expected_current.witness.head_digest != self.registry.snapshot().head_digest
        {
            return Err(LearningArtifactOwnerServiceError::RequestMismatch);
        }
        Ok(())
    }
}

#[cfg(test)]
#[path = "owner_service_provenance_restore_tests.rs"]
mod tests;
