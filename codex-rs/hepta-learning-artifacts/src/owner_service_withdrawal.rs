//! Host-only preparation through the existing writer's complete V2 provenance.
//! The host authenticates the source notice before calling this method; only
//! the original signed publication and durable ACK commit the returned suffix.
use super::*;
use crate::DatasetRevocationRequest;
use crate::PreparedDatasetRevocation;

impl LearningArtifactOwnerService {
    /// Resolve exact dataset membership from authenticated CURRENT sidecars.
    /// Retain the resulting suffix with the original publication request for
    /// recovery. Re-preparing after revocation is not an exact retry.
    pub fn prepare_dataset_revocation_from_current(
        &self,
        request: &DatasetRevocationRequest,
        now: u64,
    ) -> Result<PreparedDatasetRevocation, LearningArtifactOwnerServiceError> {
        let current = self.current_registry_view(now)?;
        let targets = self
            .registry
            .records()
            .iter()
            .filter_map(|record| match &record.event {
                ArtifactEvent::Register { manifest, .. } => current
                    .has_complete_dataset_binding(manifest, request.dataset_digest)
                    .then(|| manifest.artifact_id.clone()),
                ArtifactEvent::Quarantine(_) | ArtifactEvent::Revoke(_) => None,
            })
            .collect();
        Ok(crate::dataset_revocation::prepare_targets(
            &self.registry,
            current.receipt().head_digest,
            request,
            targets,
            crate::publication_registry_suffix::MAX_PUBLICATION_STATE_CHANGES,
        )?)
    }
}

#[cfg(target_os = "linux")]
impl LearningArtifactOwnerService {
    /// Obtain a complete physical reader from this actual fenced owner.
    ///
    /// The already persisted private withdrawal floor must match before and
    /// after discovery. This is the delivery fence used by the Root withdrawal
    /// route; it does not install a public file or authenticate a new registry.
    /// Non-Root consumers retain the separate authenticated descriptor channel.
    pub fn current_delivery_reader(
        &self,
        now: u64,
    ) -> Result<crate::ArtifactOwnerCurrentReaderV1, LearningArtifactOwnerServiceError> {
        self.require_durable_withdrawal_floor()?;
        if now < self.last_now {
            return Err(LearningArtifactOwnerServiceError::NonMonotonicTime);
        }
        let reader = self
            .host
            .complete_delivery_reader(&self.withdrawal_registry, now)?;
        let view = reader.current_registry_view(now)?;
        self.revalidate_current_registry_view(&view, now)?;
        self.host.require_complete_delivery_writer(now)?;
        Ok(reader)
    }
}
