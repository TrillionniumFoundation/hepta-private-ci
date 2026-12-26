//! Reconstruct publication facts from the original completed journal and ACK.
//! This does not republish, refit, or grant use of the recovered model.
use super::*;
use crate::CellHeadDualPublicationPreviewV1;
use codex_hepta_contracts::AuthorityClock;
use codex_hepta_learning_artifacts::LearningArtifactOwnerService;
use codex_hepta_learning_artifacts::LearningArtifactPublishRequestV1;
use codex_hepta_learning_artifacts::PinnedCandidateSpec;
use codex_hepta_learning_artifacts::load_pinned_candidate;
use codex_hepta_neuron::CellHeadDualIdentityEncoderV1;
use std::fs::File;

impl PublishedCellHeadDualArtifactV1 {
    /// The preview is obtained by fresh original Current/Memory/ModelUpdate
    /// inspection of the recorded completion. The ACK is read from the actual
    /// cold Artifact owner; a caller-supplied receipt cannot enter here.
    pub fn recover_recorded(
        preview: &CellHeadDualPublicationPreviewV1,
        owner: &LearningArtifactOwnerService,
        operation: &LearningArtifactPublishRequestV1,
        clock: &dyn AuthorityClock,
    ) -> Result<Self, Error> {
        preview.candidate.require_request(operation)?;
        let receipt = owner
            .acknowledged_publication_receipt(operation)?
            .ok_or(Error::Binding("original dual publication ACK absent"))?;
        let recovered = Self {
            candidate: preview.candidate.clone(),
            manifest: operation.admission.validated_manifest.clone(),
            receipt,
            storage_binding: operation.signed_current_head.binding,
            trust_digest: owner.trust_digest(),
            source: preview.source.clone(),
        };
        let now = clock.now_unix_ms()? / 1000;
        let current = owner.current_registry_view(now)?;
        recovered.require_current(owner, &current, now)?;
        Ok(recovered)
    }

    pub(crate) fn load_current_model(
        &self,
        owner: &LearningArtifactOwnerService,
        snapshot: File,
        payload: File,
        clock: &dyn AuthorityClock,
    ) -> Result<FrozenCellHeadDualActionV1<CellHeadDualIdentityEncoderV1>, Error> {
        let now = clock.now_unix_ms()? / 1000;
        let current = owner.current_registry_view(now)?;
        self.require_current(owner, &current, now)?;
        let loaded = load_pinned_candidate(
            snapshot,
            payload,
            PinnedCandidateSpec {
                registry_receipt: current.receipt(),
                manifest: super::lineage::projection(&self.manifest),
            },
        )?;
        if loaded.bytes() != self.candidate.payload {
            return Err(Error::Binding("cold original dual payload differs"));
        }
        let model = FrozenCellHeadDualActionV1::from_signed_identity_bytes(
            loaded.bytes(),
            self.candidate.binding.spec.clone(),
        )?;
        if model.binding() != &self.candidate.binding {
            return Err(Error::Binding("cold original dual feature interpretation"));
        }
        let now = clock.now_unix_ms()? / 1000;
        self.require_current(owner, &current, now)?;
        Ok(model)
    }
}
