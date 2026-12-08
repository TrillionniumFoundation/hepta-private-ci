//! Durable admission closure over the current publication and PFT owner.
//!
//! Local control files constrain a separately authenticated frontier. A restored
//! whole-root backup still requires the operator's independent rollback floors.

use super::*;

impl LearningArtifactOwnerService {
    pub(crate) fn durable_backup_root(
        &self,
    ) -> Result<&std::path::Path, LearningArtifactOwnerServiceError> {
        if !self.durable_lifecycle {
            return Err(LearningArtifactOwnerServiceError::InvalidConfiguration);
        }
        self.require_durable_controls()?;
        Ok(&self.root)
    }

    pub(crate) fn durable_backup_identity(&self) -> Digest32 {
        let mut bytes = b"hepta.learning-artifacts.backup-owner.v2".to_vec();
        for value in [
            self.root.as_os_str().as_encoded_bytes(),
            self.trust.registry_id.as_str().as_bytes(),
            self.trust.withdrawal_scope_digest.as_array(),
            self.storage_binding.as_array(),
        ] {
            bytes.extend_from_slice(&(value.len() as u64).to_be_bytes());
            bytes.extend_from_slice(value);
        }
        Digest32::of_bytes(&bytes)
    }

    pub(super) fn require_directory_durability() -> Result<(), LearningArtifactOwnerServiceError> {
        if crate::directory_durability_profile_v1()
            != crate::DirectoryDurabilityProfileV1::UnixDirectorySync
        {
            return Err(LearningArtifactOwnerServiceError::DurableLifecycleUnsupported);
        }
        Ok(())
    }

    pub(super) fn require_durable_controls(&self) -> Result<(), LearningArtifactOwnerServiceError> {
        if self.withdrawal_persistence_uncertain || self.drain_persistence_uncertain {
            return Err(LearningArtifactOwnerServiceError::DurableControlUncertain);
        }
        Ok(())
    }

    /// Close this process's admission without asserting persistence.
    pub fn begin_drain(&mut self) {
        self.begin_shutdown();
    }

    /// Persist the scoped stop while retaining the writer fence. Any uncertain
    /// write leaves admission and current-view reads closed until exact repair.
    /// There is no online resume or removal of the stop marker.
    pub fn begin_drain_durable(&mut self) -> Result<(), LearningArtifactOwnerServiceError> {
        self.draining = true;
        self.drain_persistence_uncertain = true;
        Self::require_directory_durability()?;
        self.durable_lifecycle = true;
        self.withdrawal_persistence_uncertain = true;
        self.durable_withdrawals
            .persist(&self.withdrawal_registry)
            .map_err(LearningArtifactOwnerServiceError::ControlIo)?;
        self.withdrawal_persistence_uncertain = false;
        self.durable_drain
            .persist()
            .map_err(LearningArtifactOwnerServiceError::ControlIo)?;
        self.drain_durable = true;
        self.drain_persistence_uncertain = false;
        Ok(())
    }

    #[must_use]
    pub fn durable_drain_requested(&self) -> bool {
        self.drain_durable && !self.drain_persistence_uncertain
    }

    #[must_use]
    pub fn withdrawal_frontier_is_durable(&self) -> bool {
        self.durable_lifecycle && !self.withdrawal_persistence_uncertain
    }

    /// Pending publication and uncertain control writes must close before the
    /// embedding host may declare a durable stop complete or release its owner.
    #[must_use]
    pub fn is_drained(&self) -> bool {
        self.draining
            && !self.drain_persistence_uncertain
            && !self.withdrawal_persistence_uncertain
            && self.recovery_required.is_none()
    }

    pub(super) fn require_exact_pending(
        &self,
        operation: &StableId,
    ) -> Result<(), LearningArtifactOwnerServiceError> {
        if self.recovery_required.as_ref() != Some(operation)
            || self.host.recover_publication(operation)?.is_none()
        {
            return Err(LearningArtifactOwnerServiceError::RecoveryNotRequired);
        }
        Ok(())
    }

    /// Reconcile only the already fenced operation, including while draining.
    /// Missing checkpoints never fall through to new publication. All current
    /// request, writer, withdrawal, immutable-byte and monotonic-time checks in
    /// the ordinary owner still apply; terminal receipts remain read-only.
    pub fn recover_pending_publication(
        &mut self,
        request: LearningArtifactPublishRequestV1,
    ) -> Result<ArtifactPublicationReceiptV1, LearningArtifactOwnerServiceError> {
        self.publish_payload(request, PublicationPayloadV1::Ordinary, true)
    }

    /// Exact recovery retains the current PFT contract and complete shard path.
    pub fn recover_pending_pft_publication<'a>(
        &mut self,
        request: LearningArtifactPublishRequestV1,
        verified: &'a VerifiedPftParameterShardsV1,
        payloads: &'a [PftParameterShardPayloadV1<'a>],
    ) -> Result<ArtifactPublicationReceiptV1, LearningArtifactOwnerServiceError> {
        self.publish_payload(
            request,
            PublicationPayloadV1::PftShards { verified, payloads },
            true,
        )
    }
}
