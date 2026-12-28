//! Read-only recovery of an existing publication from its actual durable ACK.
//! No decoded receipt or prior in-memory Published capability is accepted.

use super::*;

impl CompletedCellHeadPublicationV1 {
    /// Restore an original publication without publishing again. The embedding
    /// must reopen the real Artifact owner with its independently retained head
    /// floor, then enter the original current Memory source. The separate exact
    /// expected_current_head is a host-selected pin, not inferred from an old
    /// ACK. A newer CURRENT refuses a stale pin; this API does not pick a model. A request decoded
    /// from retained bytes is only a lookup key: the actual owner's checkpoint,
    /// signed head and payload authenticate its ACK.
    ///
    /// This checks the current source, exact original candidate manifest,
    /// current owner trust/storage, every ancestor and withdrawals using fresh
    /// clock observations. The returned object still grants no selection,
    /// adoption, evaluation or FinalUse. load_shadow and each later parent use
    /// must reenter those same original live boundaries.
    pub fn read_current_publication<W: AnchorWitnessStore>(
        self,
        source: &mut CellHeadPublicationSourceV1<'_, '_, W>,
        owner: &LearningArtifactOwnerService,
        original: &LearningArtifactPublishRequestV1,
        expected_current_head: Digest32,
        clock: &dyn AuthorityClock,
    ) -> Result<PublishedCellHeadArtifactV1, Error> {
        self.require_source(source)?;
        self.read_acknowledged_checked(owner, original, expected_current_head, clock, || {
            source.replay.check_current().map_err(Into::into)
        })
    }

    pub(super) fn read_acknowledged_checked(
        self,
        owner: &LearningArtifactOwnerService,
        original: &LearningArtifactPublishRequestV1,
        expected_current_head: Digest32,
        clock: &dyn AuthorityClock,
        check_source: impl Fn() -> Result<(), Error>,
    ) -> Result<PublishedCellHeadArtifactV1, Error> {
        check_source()?;
        if expected_current_head.is_zero() {
            return Err(Error::Binding(
                "missing independently selected current head",
            ));
        }
        let manifest = &original.admission.validated_manifest;
        let value = &manifest.manifest;
        if validate_artifact_manifest_v2(value.clone(), value.created_at)? != *manifest
            || value != &self.manifest(value.created_at, value.expires_at)
            || original.payload != self.payload
        {
            return Err(Error::Binding("original publication manifest or payload"));
        }
        let receipt = owner
            .acknowledged_publication_receipt(original)?
            .ok_or(Error::Binding(
                "original publication has no durable acknowledgement",
            ))?;
        let published = PublishedCellHeadArtifactV1 {
            candidate: self,
            manifest: manifest.clone(),
            receipt,
            storage_binding: original.signed_current_head.binding,
            trust_digest: owner.trust_digest(),
        };
        let now = clock.now_unix_ms()? / 1000;
        let current = owner.current_registry_view(now)?;
        published.require_current(owner, &current, now)?;
        if current.receipt().head_digest != expected_current_head {
            return Err(Error::Binding("publication recovery CURRENT pin differs"));
        }
        if !current
            .registry()
            .records()
            .iter()
            .any(|record| record.chain_digest == published.receipt.registry_head_digest)
        {
            return Err(Error::Binding(
                "acknowledged publication absent from current lineage",
            ));
        }
        check_source()?;
        // Read-only construction returns no callback result. Failure here
        // discards only a proposed handle, never a newly executed publication.
        let now = clock.now_unix_ms()? / 1000;
        let current = owner.current_registry_view(now)?;
        published.require_current(owner, &current, now)?;
        if current.receipt().head_digest != expected_current_head {
            return Err(Error::Binding("publication recovery CURRENT pin differs"));
        }
        check_source()?;
        Ok(published)
    }
}
