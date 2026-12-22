//! A registered g2 owner keeps the real C3/C4 training path. No mutable slot is
//! exposed, and no publication is silently converted to runtime adoption.
use super::RidgeReadoutErrorV1;
use super::fit::RidgeReadoutFitBudgetV1;
use super::fit::RidgeReadoutFittedCandidateV1;
use super::publication::SharedRidgeReadoutBuildOutcomeV3;
use super::publication::SharedRidgeReadoutCandidateV3;
use super::registration_types::RegisteredRidgeReadoutErrorV1 as Error;
use super::registration_types::RegisteredRidgeReadoutOwnerV1;
use super::registration_types::RegisteredRidgeReadoutVersionV1;
use crate::DescendantRidgeReplayHostV2;
use crate::PreparedDescendantRidgeInputV2;
use codex_hepta_learning_artifacts::ArtifactPublicationReceiptV1;
use codex_hepta_learning_artifacts::LearningArtifactOwnerService;
use codex_hepta_learning_artifacts::LearningArtifactPublishRequestV1;
use codex_hepta_types::StableId;

impl RegisteredRidgeReadoutOwnerV1<'_> {
    pub(super) fn require_training_g2(
        &mut self,
        expected: &RegisteredRidgeReadoutVersionV1,
        owner: &LearningArtifactOwnerService,
        now: u64,
    ) -> Result<(), Error> {
        self.require_version(expected)?;
        self.require_native_scope(owner, now)?;
        if self.g3.is_some() || self.slot.journal.state.adoption.is_some() {
            return Err(Error::RetiredG2);
        }
        if self.slot.journal.state.pending.is_some() {
            return Err(RidgeReadoutErrorV1::Pending.into());
        }
        Ok(())
    }

    /// Capture the current prefix after real current-model CAS. Existing C3
    /// consumes/retains the entire prepared input, including NoActionChange.
    /// Error or cancellation after its first awaited check closes the slot.
    #[allow(
        clippy::too_many_arguments,
        reason = "real C3 source closure, budget and model CAS"
    )]
    pub async fn fit_descendant_readout_v1(
        &mut self,
        expected: &RegisteredRidgeReadoutVersionV1,
        proposal_id: StableId,
        descendant: &DescendantRidgeReplayHostV2,
        prepared: PreparedDescendantRidgeInputV2,
        owner: &LearningArtifactOwnerService,
        budget: RidgeReadoutFitBudgetV1,
        now: u64,
    ) -> Result<RidgeReadoutFittedCandidateV1, Error> {
        self.require_training_g2(expected, owner, now)?;
        let _permit = super::detached::acquire_numeric_permit(self.identity.namespace_digest)?;
        let current = self.slot.version()?;
        let fitted = self
            .slot
            .fit_descendant_readout_v1(
                &current,
                proposal_id,
                descendant,
                prepared,
                self.ledger,
                owner,
                budget,
                now,
            )
            .await?;
        self.require_native_scope(owner, now)?;
        Ok(fitted)
    }

    /// A new inference tail is allowed; the original fitted prefix and epoch
    /// must still be valid. NoParameterChange returns the full original input.
    pub async fn build_descendant_readout_artifact_v3(
        &mut self,
        expected: &RegisteredRidgeReadoutVersionV1,
        fitted: RidgeReadoutFittedCandidateV1,
        descendant: &DescendantRidgeReplayHostV2,
        owner: &LearningArtifactOwnerService,
        now: u64,
    ) -> Result<SharedRidgeReadoutBuildOutcomeV3, Error> {
        self.require_training_g2(expected, owner, now)?;
        let current = self.slot.version()?;
        let result = self
            .slot
            .build_descendant_readout_artifact_v3(
                &current,
                fitted,
                descendant,
                self.ledger,
                owner,
                now,
            )
            .await?;
        self.require_native_scope(owner, now)?;
        Ok(result)
    }

    /// The artifact owner publishes; the registered owner remains g2 until a
    /// separate, verified AdoptG3 commits. Original publication ACK is retained.
    pub async fn publish_descendant_readout_artifact_v3(
        &mut self,
        expected: &RegisteredRidgeReadoutVersionV1,
        candidate: &mut SharedRidgeReadoutCandidateV3,
        descendant: &DescendantRidgeReplayHostV2,
        owner: &mut LearningArtifactOwnerService,
        request: LearningArtifactPublishRequestV1,
    ) -> Result<ArtifactPublicationReceiptV1, Error> {
        let now = request.now;
        self.require_training_g2(expected, owner, now)?;
        let current = self.slot.version()?;
        let receipt = self
            .slot
            .publish_descendant_readout_artifact_v3(
                &current,
                candidate,
                descendant,
                self.ledger,
                owner,
                request,
            )
            .await?;
        self.require_native_scope(owner, now)
            .map_err(|source| Error::PublishedUnavailable {
                receipt: Box::new(receipt.clone()),
                source: Box::new(source),
            })?;
        Ok(receipt)
    }
}
