//! Cold recovery under a current independently issued ParentUse.
//! Strict journal and actual ACK are historical proofs; the live typed source
//! entry supplies only the fresh derived-parent right. No Replay is recreated.

use super::*;
use crate::CellHeadParentUseEntryV1;

impl CompletedCellHeadPublicationV1 {
    /// Read the actual original strict completion under a current ParentUse.
    /// A descriptive route or origin cannot construct this live entry.
    pub fn read_completed_for_parent_use<W: AnchorWitnessStore>(
        journal: &mut CellHeadSourceSetTrainingJournalV1<W>,
        request: &CellUpdateRequestV1,
        pins: CellHeadPublicationPinsV1,
        source: &CellHeadParentUseEntryV1<'_>,
    ) -> Result<Self, Error> {
        source.check_current()?;
        journal.with_completed_readback(request, |usage, completion| {
            let completed = Self::from_completion(pins, request, usage, completion)?;
            source.require_completed(
                completed.binding.spec.artifact_digest,
                completed.binding.binding_digest,
                completed.use_digest,
            )?;
            Ok(completed)
        })?
    }

    /// Recover from the owner's durable ACK without resending a publication.
    /// Both fresh CURRENT reads must equal the explicit independently selected
    /// head; actual ACK, complete ancestors and exact original bytes remain
    /// authenticated by the original Artifact owner.
    pub fn read_current_publication_for_parent_use(
        self,
        source: &CellHeadParentUseEntryV1<'_>,
        owner: &LearningArtifactOwnerService,
        original: &LearningArtifactPublishRequestV1,
        expected_current_head: Digest32,
        clock: &dyn AuthorityClock,
    ) -> Result<PublishedCellHeadArtifactV1, Error> {
        source.require_completed(
            self.binding.spec.artifact_digest,
            self.binding.binding_digest,
            self.use_digest,
        )?;
        if expected_current_head != source.current_head() {
            return Err(Error::Binding(
                "ParentUse recovery selected CURRENT differs",
            ));
        }
        let published =
            self.read_acknowledged_checked(owner, original, expected_current_head, clock, || {
                source.check_current().map_err(Into::into)
            })?;
        source.require_recovered_publication(&parent_use::identity(&published)?)?;
        Ok(published)
    }
}

impl PublishedCellHeadArtifactV1 {
    /// Load exact published bytes under the same new derived-purpose borrow.
    /// The old source grant is not reissued and historical grants remain data.
    pub fn load_shadow_for_parent_use(
        self,
        source: &CellHeadParentUseEntryV1<'_>,
        owner: &LearningArtifactOwnerService,
        snapshot: File,
        payload: File,
        clock: &dyn AuthorityClock,
    ) -> Result<CellHeadPublishedShadowV1, Error> {
        source.require_recovered_publication(&parent_use::identity(&self)?)?;
        self.load_shadow_checked(
            owner,
            snapshot,
            payload,
            clock,
            Some(source.current_head()),
            || source.check_current().map_err(Into::into),
        )
    }
}
