//! The service's exact-operation read path never invokes publication or resume.

use std::time::SystemTime;
use std::time::UNIX_EPOCH;

use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use super::LearningArtifactOwnerService;
use super::LearningArtifactOwnerServiceError;
use crate::ArtifactOwnerHostError;
use crate::LearningArtifactOwnerHost;
use crate::OriginalArtifactPublicationReadbackErrorV1;
use crate::OriginalArtifactPublicationReadbackV1;

impl LearningArtifactOwnerService {
    /// Observe exact original bytes and actual CURRENT without completing Pending.
    /// A current read never grants publication, selection or final-use authority.
    pub fn read_original_publication_current(
        &self,
        operation_id: &StableId,
        expected_intent_digest: Digest32,
    ) -> Result<OriginalArtifactPublicationReadbackV1, OriginalArtifactPublicationReadbackErrorV1>
    {
        self.require_original_withdrawal()?;
        let mut observed = LearningArtifactOwnerHost::read_original_publication_current(
            &self.host,
            operation_id,
            expected_intent_digest,
        )?;
        if observed.current().receipt().binding != self.storage_binding
            || Some(observed.checkpoint().withdrawal_scope_digest)
                != self.withdrawal_registry.scope_digest()
        {
            return Err(OriginalArtifactPublicationReadbackErrorV1::InvalidExpectation);
        }
        if self.host.requires_complete_provenance() {
            let provenance = self.host.current_provenance(
                observed.current().registry(),
                &self.withdrawal_registry,
                observed.observed_unix_millis(),
            )?;
            let current = observed.current_mut();
            current.restrict_eligibility(provenance.ineligible);
            current.bind_source_datasets(provenance.source_datasets);
            current.bind_provenance_currentness(
                self.withdrawal_registry.head_digest(),
                provenance.eligible_until,
            );
        }
        // This physical floor read is the last I/O. All final checks below
        // use the real later clock and retained authenticated owner state.
        self.require_original_withdrawal()?;
        let fresh = now_unix_millis()?;
        if fresh < self.last_now || fresh < observed.observed_unix_millis() {
            return Err(OriginalArtifactPublicationReadbackErrorV1::Clock);
        }
        self.host
            .revalidate_current_registry_view(observed.current(), fresh)?;
        observed.current().revalidate_at(fresh)?;
        if self.host.requires_complete_provenance() {
            observed
                .current()
                .revalidate_provenance_currentness(self.withdrawal_registry.head_digest(), fresh)?;
        }
        observed.finish_observation(fresh);
        Ok(observed)
    }

    // Default opening does not authorize the Linux physical read-view profile.
    // Preserve the existing uncertainty fence and the actual durable frontier.
    pub(super) fn require_original_withdrawal(&self) -> Result<(), ArtifactOwnerHostError> {
        self.require_durable_withdrawal_floor()
            .map_err(|error| match error {
                LearningArtifactOwnerServiceError::Host(error) => error,
                _ => ArtifactOwnerHostError::Indeterminate,
            })?;
        if self.original_withdrawal_frontier.is_none() {
            #[cfg(target_os = "linux")]
            return Err(ArtifactOwnerHostError::WithdrawalFloorConflict);
            #[cfg(not(target_os = "linux"))]
            return Err(ArtifactOwnerHostError::Indeterminate);
        }
        // Non-Linux activation is possible only through the explicit source
        // profile; all current default constructors still leave it disabled.
        Ok(())
    }
}

fn now_unix_millis() -> Result<u64, OriginalArtifactPublicationReadbackErrorV1> {
    let elapsed = SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .map_err(|_| OriginalArtifactPublicationReadbackErrorV1::Clock)?;
    u64::try_from(elapsed.as_millis())
        .map_err(|_| OriginalArtifactPublicationReadbackErrorV1::Clock)
}
