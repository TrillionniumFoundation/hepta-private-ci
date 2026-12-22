//! Native ridge candidates on the existing signed artifact-owner path.
//!
//! Publication is Candidate/DENY_ALL. The host still owns current capture Replay
//! permission, independent evaluation, selection and FinalUse. A head digest is
//! not a complete encoder/router/runtime/release bundle or a useful-work proof.

use std::fmt;
use std::fs::File;

use codex_hepta_learning_artifacts::ArtifactClosureError;
use codex_hepta_learning_artifacts::ArtifactKind;
use codex_hepta_learning_artifacts::ArtifactPublicationReceiptV1;
use codex_hepta_learning_artifacts::LearningArtifactOwnerService;
use codex_hepta_learning_artifacts::LearningArtifactOwnerServiceError;
use codex_hepta_learning_artifacts::LearningArtifactPublishRequestV1;
use codex_hepta_learning_artifacts::PinnedCandidateLoadError;
use codex_hepta_learning_artifacts::ValidatedArtifactManifestV2;
use codex_hepta_learning_artifacts::validate_artifact_manifest_v2;
use codex_hepta_neuron::CellExecutionError;
use codex_hepta_neuron::CellHeadPayloadErrorV1;
use codex_hepta_neuron::CellHeadRidgeLearnerV1;
use codex_hepta_neuron::CellUpdateRequestV1;
use codex_hepta_neuron::encode_cell_head_payload_v1;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

#[path = "cell_ridge_artifact_owner.rs"]
mod owner;
#[path = "cell_ridge_readout_artifact_v3.rs"]
mod readout_v3;
#[path = "cell_ridge_readout_artifact_v4.rs"]
mod readout_v4;
pub use readout_v4::CellRidgeReadoutArtifactOutcomeV4;
pub use readout_v4::CellRidgeReadoutArtifactPinV4;
pub use readout_v4::CellRidgeReadoutArtifactV4;
pub use readout_v4::CellRidgeReadoutProvenanceV4;
pub use readout_v4::LoadedCellRidgeReadoutArtifactV4;
pub use readout_v4::load_cell_ridge_readout_artifact_v4;
pub use readout_v4::publish_cell_ridge_readout_artifact_v4;

#[path = "cell_ridge_artifact_v2.rs"]
mod sources;
pub use readout_v3::CellRidgeReadoutArtifactOutcomeV3;
pub use readout_v3::CellRidgeReadoutArtifactPinV3;
pub use readout_v3::CellRidgeReadoutArtifactV3;
pub use readout_v3::CellRidgeReadoutProvenanceV3;
pub use readout_v3::LoadedCellRidgeReadoutArtifactV3;
pub use readout_v3::load_cell_ridge_readout_artifact_v3;
pub use readout_v3::publish_cell_ridge_readout_artifact_v3;

pub use owner::LoadedCellRidgeArtifactV1;
pub use sources::CellRidgeArtifactPinV2;
pub use sources::CellRidgeArtifactV2;
pub use sources::CellRidgeRowSourcesV1;
pub use sources::LoadedCellRidgeArtifactV2;
pub use sources::load_cell_ridge_artifact_v2;
pub use sources::publish_cell_ridge_artifact_v2;

/// Independently retained expected metadata for cold readback. These fields are
/// claims until checked against the actual signed current registry and payload.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellRidgeArtifactPinV1 {
    pub update: CellUpdateRequestV1,
    pub definition_digest: Digest32,
    pub normalization_digest: Digest32,
    pub encoder_digest: Digest32,
    pub parent_artifact_id: StableId,
    pub parent_head_digest: Digest32,
    pub parent_manifest: ValidatedArtifactManifestV2,
    pub head_digest: Digest32,
}

impl CellRidgeArtifactPinV1 {
    /// The ridge prior retains every declared parent dataset dependency. The
    /// numeric snapshot is an additional input, not a replacement for lineage.
    /// The existing V2 source-count bound still applies at publication.
    pub fn source_dataset_digests(&self) -> Vec<Digest32> {
        let mut sources = self.parent_manifest.manifest.source_dataset_digests.clone();
        sources.push(self.update.dataset_digest);
        sources.sort_unstable();
        sources.dedup();
        sources
    }

    pub fn compatibility_digest(&self) -> Digest32 {
        let r = &self.update;
        let mut parameters = Vec::new();
        parameters.extend_from_slice(&(r.trainable_parameters.len() as u64).to_be_bytes());
        for parameter in &r.trainable_parameters {
            parameters.extend_from_slice(&(parameter.as_str().len() as u64).to_be_bytes());
            parameters.extend_from_slice(parameter.as_str().as_bytes());
        }
        let sources = self.source_dataset_digests();
        let mut source_bytes = (sources.len() as u64).to_be_bytes().to_vec();
        for source in sources {
            source_bytes.extend_from_slice(source.as_array());
        }
        Digest32::of_parts(&[
            b"hepta.cell-ridge.artifact-binding.v1",
            &(r.proposal_id.as_str().len() as u64).to_be_bytes(),
            r.proposal_id.as_str().as_bytes(),
            r.scope.digest().as_array(),
            &(self.parent_artifact_id.as_str().len() as u64).to_be_bytes(),
            self.parent_artifact_id.as_str().as_bytes(),
            self.parent_head_digest.as_array(),
            self.parent_manifest.manifest_digest.as_array(),
            self.head_digest.as_array(),
            self.definition_digest.as_array(),
            self.normalization_digest.as_array(),
            self.encoder_digest.as_array(),
            r.base_bundle_digest.as_array(),
            r.source_frontier.as_array(),
            r.dataset_digest.as_array(),
            r.credit_profile_digest.as_array(),
            r.trainable_mask_digest.as_array(),
            &r.from_generation.get().to_be_bytes(),
            &r.candidate_generation.get().to_be_bytes(),
            &r.dataset_bytes.to_be_bytes(),
            &r.budget.maximum_dataset_bytes.to_be_bytes(),
            &r.budget.maximum_steps.to_be_bytes(),
            &r.budget.maximum_elapsed_micros.to_be_bytes(),
            &r.budget.maximum_working_bytes.to_be_bytes(),
            &parameters,
            &source_bytes,
        ])
    }

    pub fn schema_profile_digest(&self) -> Digest32 {
        Digest32::of_bytes(b"hepta.neuron.cell-head.v1")
    }

    pub fn lineage_digests(&self) -> Vec<Digest32> {
        let mut values = vec![
            self.definition_digest,
            self.parent_head_digest,
            self.parent_manifest.manifest_digest,
            self.head_digest,
            self.update.base_bundle_digest,
            self.update.source_frontier,
            self.compatibility_digest(),
        ];
        values.sort_unstable();
        values.dedup();
        values
    }
}

pub struct CellRidgeArtifactV1 {
    pin: CellRidgeArtifactPinV1,
    payload: Vec<u8>,
}

impl CellRidgeArtifactV1 {
    /// A complete canonical V2 parent is required; a legacy head hash alone is
    /// insufficient. Publication checks this metadata commitment against the
    /// actual owner registry before inheriting its declared source dependencies.
    pub fn from_learner(
        learner: &CellHeadRidgeLearnerV1<'_>,
        update: &CellUpdateRequestV1,
        parent_manifest: ValidatedArtifactManifestV2,
    ) -> Result<Self, CellRidgeArtifactErrorV1> {
        let candidate = learner
            .readback(update)
            .map_err(CellRidgeArtifactErrorV1::Update)?
            .ok_or(CellRidgeArtifactErrorV1::Binding("no completed candidate"))?;
        let input = learner.input_binding();
        let parent = &parent_manifest.manifest;
        if validate_artifact_manifest_v2(parent.clone(), parent.created_at)
            .map_err(CellRidgeArtifactErrorV1::Manifest)?
            != parent_manifest
            || parent.kind != ArtifactKind::Parameters
            || parent.generation != update.from_generation
            || parent.bytes_digest != learner.prior_head().head_digest()
            || parent.encoded_size_bytes
                != encode_cell_head_payload_v1(learner.prior_head()).len() as u64
        {
            return Err(CellRidgeArtifactErrorV1::Binding(
                "parent manifest identity",
            ));
        }
        Ok(Self {
            pin: CellRidgeArtifactPinV1 {
                update: update.clone(),
                definition_digest: input.definition_digest,
                normalization_digest: input.normalization_digest,
                encoder_digest: candidate.head.encoder_digest(),
                parent_artifact_id: parent.artifact_id.clone(),
                parent_head_digest: learner.prior_head().head_digest(),
                parent_manifest,
                head_digest: candidate.head.head_digest(),
            },
            payload: encode_cell_head_payload_v1(&candidate.head),
        })
    }
    pub fn pin(&self) -> &CellRidgeArtifactPinV1 {
        &self.pin
    }
    pub fn payload(&self) -> &[u8] {
        &self.payload
    }
}

#[derive(Debug)]
pub enum CellRidgeArtifactErrorV1 {
    Binding(&'static str),
    Update(CellExecutionError),
    Payload(CellHeadPayloadErrorV1),
    Manifest(ArtifactClosureError),
    Owner(LearningArtifactOwnerServiceError),
    Pin(PinnedCandidateLoadError),
}
impl fmt::Display for CellRidgeArtifactErrorV1 {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(f, "{self:?}")
    }
}
impl std::error::Error for CellRidgeArtifactErrorV1 {}

/// Caller revalidates capture/feature permission separately. The signed owner
/// authenticates its writer/head and actual withdrawal admission; this helper
/// never creates a signer, substitutes a receipt, or installs live weights.
pub fn publish_cell_ridge_artifact_v1(
    artifact: &CellRidgeArtifactV1,
    owner: &mut LearningArtifactOwnerService,
    request: LearningArtifactPublishRequestV1,
) -> Result<ArtifactPublicationReceiptV1, CellRidgeArtifactErrorV1> {
    owner::publish(
        &artifact.pin,
        &artifact.payload,
        &owner::ExpectedManifestBinding::v1(&artifact.pin),
        owner,
        request,
    )
}

/// Decode actual owner-published bytes after restart using retained expected
/// metadata and the original publication request. An old acknowledgement alone
/// is insufficient: the current registry must still admit the exact artifact.
/// Both manifest windows and all declared parent/source dependencies are checked.
pub fn load_cell_ridge_artifact_v1(
    pin: &CellRidgeArtifactPinV1,
    owner: &LearningArtifactOwnerService,
    request: &LearningArtifactPublishRequestV1,
    snapshot: File,
    payload: File,
    now: u64,
) -> Result<LoadedCellRidgeArtifactV1, CellRidgeArtifactErrorV1> {
    owner::load(
        pin,
        &owner::ExpectedManifestBinding::v1(pin),
        owner,
        request,
        snapshot,
        payload,
        now,
    )
}

#[cfg(test)]
#[path = "cell_ridge_artifact_tests.rs"]
mod tests;
