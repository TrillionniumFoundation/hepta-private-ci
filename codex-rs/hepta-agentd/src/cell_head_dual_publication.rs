//! Independent signed dual publication through original source and Artifact owners.
//! Completed data never grants publication, inference, ParentUse or adoption.
use codex_hepta_contracts::AuthorityTrustError;
use codex_hepta_learning_artifacts::ArtifactClosureError;
use codex_hepta_learning_artifacts::ArtifactKind;
use codex_hepta_learning_artifacts::ArtifactPublicationReceiptV1;
use codex_hepta_learning_artifacts::LearningArtifactManifestV2;
use codex_hepta_learning_artifacts::LearningArtifactOwnerServiceError;
use codex_hepta_learning_artifacts::ProvenanceModeV1;
use codex_hepta_learning_artifacts::ValidatedArtifactManifestV2;
use codex_hepta_neuron::CellHeadArtifactV1;
use codex_hepta_neuron::CellHeadDualActionErrorV1;
use codex_hepta_neuron::CellHeadDualActionPortV1;
use codex_hepta_neuron::CellHeadDualCompletedEntryV1;
use codex_hepta_neuron::CellHeadDualFeatureBindingV1;
use codex_hepta_neuron::CellHeadDualUpdateRequestV1;
use codex_hepta_neuron::CellHeadTrainingErrorV1;
use codex_hepta_neuron::FrozenCellHeadDualActionV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::CellHeadPublicationPinsV1;
#[path = "cell_head_dual_publication_lineage.rs"]
mod lineage;
#[path = "cell_head_dual_publication_read.rs"]
mod read;
#[path = "cell_head_dual_publication_write.rs"]
mod write;

pub const CELL_HEAD_DUAL_PUBLICATION_PROFILE_V1: &str =
    "hepta.cell-head.strict-dual-source.signed-identity-publication.v1";

#[derive(Debug, thiserror::Error)]
pub enum CellHeadDualPublicationErrorV1 {
    #[error("pinned dual artifact: {0}")]
    Pinned(#[from] codex_hepta_learning_artifacts::PinnedCandidateLoadError),
    #[error("next-use journal I/O: {0}")]
    JournalIo(#[from] std::io::Error),
    #[error("independent next-use witness: {0}")]
    Witness(#[from] codex_hepta_neuron::WitnessStoreError),
    #[error("dual publication binding: {0}")]
    Binding(&'static str),
    #[error("original strict source: {0}")]
    Source(#[from] CellHeadTrainingErrorV1),
    #[error("dual head: {0}")]
    Head(#[from] CellHeadDualActionErrorV1),
    #[error("Artifact manifest: {0}")]
    Manifest(#[from] ArtifactClosureError),
    #[error("Artifact owner: {0}")]
    Owner(#[from] LearningArtifactOwnerServiceError),
    #[error("authority clock: {0}")]
    Clock(#[from] AuthorityTrustError),
    #[error("original publication purpose: {0}")]
    Authority(String),
    #[error("original Current owner: {0}")]
    Current(#[from] crate::HostCurrentCutMemoryErrorV1),
    #[error("publication refused; original acknowledgement lookup retained: {cause}")]
    PublicationRefused {
        cause: Box<CellHeadDualPublicationErrorV1>,
        historical_readback:
            Result<Option<ArtifactPublicationReceiptV1>, LearningArtifactOwnerServiceError>,
    },
    #[error("actual publication acknowledged; current postchecks refuse use")]
    AcknowledgedUnavailable {
        receipt: Box<ArtifactPublicationReceiptV1>,
        source_postcheck: Result<(), Box<CellHeadDualPublicationErrorV1>>,
        artifact_postcheck: Result<(), Box<CellHeadDualPublicationErrorV1>>,
    },
}
pub(crate) type Error = CellHeadDualPublicationErrorV1;

/// Historical completed candidate. A separately observed private source preview
/// and original publication-purpose token are still required before writing.
#[derive(Clone)]
pub struct CompletedCellHeadDualPublicationV1 {
    pub(crate) pins: CellHeadPublicationPinsV1,
    pub(crate) artifact: CellHeadArtifactV1,
    pub(crate) payload: Vec<u8>,
    pub(crate) binding: CellHeadDualFeatureBindingV1,
    pub(crate) parent_binding: CellHeadDualFeatureBindingV1,
    pub(crate) request: CellHeadDualUpdateRequestV1,
    pub(crate) producer_id: StableId,
    pub(crate) use_digest: Digest32,
    pub(crate) source_root: Digest32,
    lineage: lineage::Lineage,
}
impl CompletedCellHeadDualPublicationV1 {
    /// Initial seed only. A non-genesis parent requires a separately checked
    /// inherited-source route; a fresh C-only fit cannot erase sources A/B.
    pub fn from_completed(
        entry: &CellHeadDualCompletedEntryV1<'_>,
        pins: CellHeadPublicationPinsV1,
    ) -> Result<Self, Error> {
        let usage = entry.usage();
        let inputs = usage.inputs();
        if inputs.parent.head().generation().get() != 1
            || inputs.request.from_generation().get() != 1
            || inputs.request.candidate_generation().get() != 2
            || pins.artifact_id == pins.predecessor_artifact_id
            || [
                pins.objective_class_digest,
                pins.training_code_digest,
                pins.runtime_tuple_digest,
                pins.device_profile_digest,
            ]
            .into_iter()
            .any(Digest32::is_zero)
        {
            return Err(Error::Binding(
                "explicit genesis dual seed and original host pins",
            ));
        }
        let artifact = entry
            .outcome()
            .artifact
            .as_ref()
            .ok_or(Error::Binding("strict completed entry has no candidate"))?
            .clone();
        let payload = artifact
            .to_bytes()
            .map_err(|_| Error::Binding("dual candidate encoding"))?;
        let mut spec = inputs.binding.spec.clone();
        spec.artifact_digest = Digest32::of_bytes(&payload);
        let model = FrozenCellHeadDualActionV1::from_signed_identity_bytes(&payload, spec)?;
        let binding = model.binding().clone();
        let mut lineage = lineage::Lineage::bind(
            &pins,
            &inputs.parent,
            &inputs.binding,
            inputs.request.dataset_digest(),
        )?;
        lineage.digests.extend([
            inputs.binding.spec.artifact_digest,
            inputs.parent.head().head_digest(),
            inputs.binding.binding_digest,
            usage.digest(),
            inputs
                .request
                .digest()
                .map_err(CellHeadTrainingErrorV1::Learner)?,
            inputs.request.source_frontier(),
            inputs.request.action_mask().digest(),
            inputs.request.credit_profile_digest(),
        ]);
        lineage.digests.sort_unstable();
        lineage.digests.dedup();
        Ok(Self {
            pins,
            artifact,
            payload,
            binding,
            parent_binding: inputs.binding.clone(),
            request: inputs.request.clone(),
            producer_id: usage.owners().training_owner_id.clone(),
            use_digest: usage.digest(),
            source_root: Digest32::ZERO,
            lineage,
        })
    }
    pub fn binding(&self) -> &CellHeadDualFeatureBindingV1 {
        &self.binding
    }
    pub fn payload(&self) -> &[u8] {
        &self.payload
    }
    pub fn training_request(&self) -> &CellHeadDualUpdateRequestV1 {
        &self.request
    }

    pub(crate) fn require_completed(
        &self,
        entry: &CellHeadDualCompletedEntryV1<'_>,
    ) -> Result<(), Error> {
        let usage = entry.usage();
        if usage.digest() != self.use_digest
            || usage.inputs().request != self.request
            || usage.inputs().binding != self.parent_binding
            || usage.owners().training_owner_id != self.producer_id
            || entry.outcome().artifact.as_ref() != Some(&self.artifact)
        {
            return Err(Error::Binding("exact original dual completed candidate"));
        }
        Ok(())
    }
    pub(crate) fn completion_identity(&self) -> Result<Digest32, Error> {
        let bytes = serde_json::to_vec(&(
            CELL_HEAD_DUAL_PUBLICATION_PROFILE_V1,
            self.use_digest.into_array(),
            self.request
                .digest()
                .map_err(CellHeadTrainingErrorV1::Learner)?
                .into_array(),
            self.parent_binding.binding_digest.into_array(),
            self.binding.binding_digest.into_array(),
            self.binding.spec.artifact_digest.into_array(),
            self.pins.artifact_id.as_str(),
            self.pins.predecessor_artifact_id.as_str(),
            [
                self.pins.objective_class_digest.into_array(),
                self.pins.training_code_digest.into_array(),
                self.pins.runtime_tuple_digest.into_array(),
                self.pins.device_profile_digest.into_array(),
            ],
            self.pins
                .predecessor_closure
                .iter()
                .map(|p| p.manifest_digest.into_array())
                .collect::<Vec<_>>(),
        ))
        .map_err(|_| Error::Binding("dual completion identity encoding"))?;
        Ok(Digest32::of_bytes(&bytes))
    }
    /// Descriptive data for the real Artifact issuer, available only after the
    /// original Current/Memory/strict preview has sealed the full source root.
    pub(crate) fn manifest(
        &self,
        created_at: u64,
        expires_at: u64,
    ) -> Result<LearningArtifactManifestV2, Error> {
        if self.source_root.is_zero() {
            return Err(Error::Binding("missing original source preview"));
        }
        let mut lineage_digests = self.lineage.digests.clone();
        lineage_digests.extend([
            self.source_root,
            Digest32::of_bytes(CELL_HEAD_DUAL_PUBLICATION_PROFILE_V1.as_bytes()),
        ]);
        lineage_digests.sort_unstable();
        lineage_digests.dedup();
        Ok(LearningArtifactManifestV2 {
            artifact_id: self.pins.artifact_id.clone(),
            kind: ArtifactKind::Policy,
            generation: self.artifact.head().generation(),
            provenance_mode: ProvenanceModeV1::DatasetDerived,
            source_dataset_digests: self.lineage.datasets.clone(),
            lineage_digests,
            predecessor_ids: vec![self.pins.predecessor_artifact_id.clone()],
            rollback_predecessor: None,
            bytes_digest: self.binding.spec.artifact_digest,
            encoded_size_bytes: self.payload.len() as u64,
            training_code_digest: self.pins.training_code_digest,
            runtime_tuple_digest: self.pins.runtime_tuple_digest,
            device_profile_digest: self.pins.device_profile_digest,
            objective_class_digest: self.pins.objective_class_digest,
            compatibility_digest: self.binding.binding_digest,
            schema_profile_digest: Digest32::of_bytes(
                CELL_HEAD_DUAL_PUBLICATION_PROFILE_V1.as_bytes(),
            ),
            normalization_digest: self.binding.spec.source_profile_digest,
            producer_id: self.producer_id.clone(),
            created_at,
            expires_at,
        })
    }
}

/// Actual ACK and historical source identity, still no detached use authority.
pub struct PublishedCellHeadDualArtifactV1 {
    pub(crate) candidate: CompletedCellHeadDualPublicationV1,
    pub(crate) manifest: ValidatedArtifactManifestV2,
    pub(crate) receipt: ArtifactPublicationReceiptV1,
    pub(crate) storage_binding: Digest32,
    pub(crate) trust_digest: Digest32,
    pub(crate) source: crate::cognitive_current_cut_host::DualPublicationSourceIdentity,
}
impl PublishedCellHeadDualArtifactV1 {
    pub fn receipt(&self) -> &ArtifactPublicationReceiptV1 {
        &self.receipt
    }
    pub fn binding(&self) -> &CellHeadDualFeatureBindingV1 {
        &self.candidate.binding
    }
}
