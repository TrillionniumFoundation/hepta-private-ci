//! Pins for an ordinary dense action-head artifact. These are content assertions,
//! not training permission, an authenticated training receipt, or model selection.

use codex_hepta_learning_artifacts::ArtifactKind;
use codex_hepta_learning_artifacts::ArtifactManifest;
use codex_hepta_learning_artifacts::LearningArtifactManifestV2;
use codex_hepta_learning_artifacts::ProvenanceModeV1;
use codex_hepta_learning_artifacts::ValidatedArtifactManifestV2;
use codex_hepta_memory::SharedExperiencePurposeV1;
use codex_hepta_memory::SharedExperienceUseV1;
use codex_hepta_neuron::CELL_HEAD_ARTIFACT_PROFILE_V1;
use codex_hepta_neuron::CellActionHeadSpecV1;
use codex_hepta_neuron::CellHeadArtifactV1;
use codex_hepta_types::Digest32;

use super::DenseCellHeadLoadErrorV1 as E;

/// Exact caller pins for one already published, action-only dense update.
/// This first profile requires parent and candidate to name the same exact
/// current Replay use; it does not aggregate permissions from multiple sources.
/// The caller obtains the parent and history from their original owners. This
/// loader authenticates registered bytes and that current use; the public
/// `training_use_digest` is a commitment, never proof of an authorized fit.
#[derive(Clone, Debug)]
pub struct DenseCellHeadLoadSpecV1 {
    pub manifest: LearningArtifactManifestV2,
    pub parent_manifest: LearningArtifactManifestV2,
    pub parent: CellHeadArtifactV1,
    pub action: CellActionHeadSpecV1,
    pub update_dataset_digest: Digest32,
    pub training_use_digest: Digest32,
}

/// The original canonical codec and deterministic bounded integer evaluator.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct DenseCellHeadProfileV1 {
    pub schema: Digest32,
    pub runtime: Digest32,
    pub device: Digest32,
    pub normalization: Digest32,
}

impl DenseCellHeadProfileV1 {
    pub fn native_scalar() -> Self {
        let digest = |value: &str| Digest32::of_bytes(value.as_bytes());
        Self {
            schema: digest(CELL_HEAD_ARTIFACT_PROFILE_V1),
            runtime: digest("hepta.cell-head.affine-q24.i128-checked.toward-zero.v1"),
            device: digest("hepta.cell-head.native-scalar.checked-integer.v1"),
            normalization: digest("hepta.cell-head.q24-units.no-renormalization.v1"),
        }
    }

    /// Commit every owner-issued Replay scope and revision without copying the
    /// Memory text. Current permission still requires reading the original owner.
    pub fn source_use_digest(source: &SharedExperienceUseV1) -> Result<Digest32, E> {
        let SharedExperiencePurposeV1::Replay {
            parameter_scope,
            artifact_consumer,
        } = source.purpose()
        else {
            return Err(E::Binding("Replay purpose"));
        };
        let support = source.source_support_digest();
        let mut bytes = b"hepta.cell-head.replay-use.v1\0".to_vec();
        for part in [
            source.owner_id().as_str(),
            source.policy_id().as_str(),
            support.as_str(),
            source.consumer().agent_id().as_str(),
            source.consumer().workspace_sha256().as_str(),
            parameter_scope.as_str(),
            artifact_consumer.as_str(),
        ] {
            bytes.extend_from_slice(&(part.len() as u64).to_be_bytes());
            bytes.extend_from_slice(part.as_bytes());
        }
        bytes.extend_from_slice(&source.policy_revision().to_be_bytes());
        bytes.extend_from_slice(&source.expires_at_unix_seconds().to_be_bytes());
        Ok(Digest32::of_bytes(&bytes))
    }
}

impl DenseCellHeadLoadSpecV1 {
    /// Static feature coordinates and ordered action interpretation, independent
    /// of the update generation. Equal hashes do not align different encoders.
    pub fn compatibility_digest(&self) -> Result<Digest32, E> {
        let head = self.parent.head();
        if self.action.artifact_digest.is_zero()
            || self.action.source_profile_digest.is_zero()
            || !(5..=256).contains(&self.action.source_input_width)
            || self.action.candidate_ids.len() != head.action_width()
            || self
                .action
                .candidate_ids
                .iter()
                .enumerate()
                .any(|(i, id)| self.action.candidate_ids[..i].contains(id))
        {
            return Err(E::Binding("action interpretation"));
        }
        let mut bytes = b"hepta.cell-head.registered-action-abi.v1\0".to_vec();
        for digest in [self.action.source_profile_digest, head.encoder_digest()] {
            bytes.extend_from_slice(digest.as_array());
        }
        for width in [
            self.action.source_input_width,
            head.input_width(),
            head.action_width(),
        ] {
            bytes.extend_from_slice(&(width as u64).to_be_bytes());
        }
        for id in &self.action.candidate_ids {
            bytes.extend_from_slice(&(id.as_str().len() as u64).to_be_bytes());
            bytes.extend_from_slice(id.as_str().as_bytes());
        }
        Ok(Digest32::of_bytes(&bytes))
    }

    pub(super) fn check_manifest(
        &self,
        parent: &ValidatedArtifactManifestV2,
        candidate: &ValidatedArtifactManifestV2,
        source: &SharedExperienceUseV1,
    ) -> Result<(), E> {
        let p = &parent.manifest;
        let c = &candidate.manifest;
        let head = self.parent.head();
        let parent_bytes = self.parent.to_bytes()?;
        let parent_digest = Digest32::of_bytes(&parent_bytes);
        let profile = DenseCellHeadProfileV1::native_scalar();
        let compatibility = self.compatibility_digest()?;
        if p.kind != ArtifactKind::Parameters
            || c.kind != ArtifactKind::Parameters
            || p.bytes_digest != parent_digest
            || p.encoded_size_bytes != parent_bytes.len() as u64
            || p.generation != head.generation()
            || head.generation().next().ok() != Some(c.generation)
            || c.bytes_digest != self.action.artifact_digest
            || c.predecessor_ids != [p.artifact_id.clone()]
            || c.rollback_predecessor.as_ref() != Some(&p.artifact_id)
            || c.objective_class_digest != p.objective_class_digest
            || c.provenance_mode != ProvenanceModeV1::DatasetDerived
            || self.update_dataset_digest.is_zero()
            || self.training_use_digest.is_zero()
        {
            return Err(E::Binding("parent or candidate manifest"));
        }
        for value in [p, c] {
            if value.schema_profile_digest != profile.schema
                || value.runtime_tuple_digest != profile.runtime
                || value.device_profile_digest != profile.device
                || value.normalization_digest != profile.normalization
                || value.compatibility_digest != compatibility
            {
                return Err(E::Binding("dense evaluator profile"));
            }
        }
        let mut datasets = p.source_dataset_digests.clone();
        datasets.push(self.update_dataset_digest);
        datasets.sort_unstable();
        datasets.dedup();
        if c.source_dataset_digests != datasets {
            return Err(E::Binding("inherited dataset lineage"));
        }
        let source_use = DenseCellHeadProfileV1::source_use_digest(source)?;
        if [
            head.head_digest(),
            head.encoder_digest(),
            self.action.source_profile_digest,
            source_use,
        ]
        .iter()
        .any(|digest| !p.lineage_digests.contains(digest))
        {
            return Err(E::Binding("parent Replay lineage"));
        }
        if [
            parent.manifest_digest,
            parent_digest,
            head.head_digest(),
            head.encoder_digest(),
            self.action.source_profile_digest,
            self.training_use_digest,
            source_use,
        ]
        .iter()
        .any(|digest| !c.lineage_digests.contains(digest))
        {
            return Err(E::Binding("parent or source lineage"));
        }
        Ok(())
    }

    pub(super) fn check_head(&self, artifact: &CellHeadArtifactV1) -> Result<(), E> {
        let parent = self.parent.head();
        let head = artifact.head();
        if head.cell_id() != parent.cell_id()
            || head.generation() != self.manifest.generation
            || head.encoder_digest() != parent.encoder_digest()
            || head.input_width() != parent.input_width()
            || head.action_width() != parent.action_width()
            || !self.manifest.lineage_digests.contains(&head.head_digest())
        {
            return Err(E::Binding("dense head identity"));
        }
        let frozen = head.action_width();
        let offset = frozen * head.input_width();
        if head.weights_q24()[offset..] != parent.weights_q24()[offset..]
            || head.bias_q24()[frozen..] != parent.bias_q24()[frozen..]
            || head.abstain_threshold_q24() != parent.abstain_threshold_q24()
            || (head.weights_q24()[..offset] == parent.weights_q24()[..offset]
                && head.bias_q24()[..frozen] == parent.bias_q24()[..frozen])
        {
            return Err(E::Binding("action-only parameter change"));
        }
        Ok(())
    }
}

pub(super) fn registry_pin(manifest: &ValidatedArtifactManifestV2) -> Result<ArtifactManifest, E> {
    let value = &manifest.manifest;
    if value.predecessor_ids.len() > 1 {
        return Err(E::Binding("single-parent compatibility registry"));
    }
    Ok(ArtifactManifest {
        artifact_id: value.artifact_id.clone(),
        kind: value.kind,
        generation: value.generation,
        predecessor_id: value.predecessor_ids.first().cloned(),
        content_digest: value.bytes_digest,
        objective_digest: value.objective_class_digest,
        support_digest: manifest.manifest_digest,
        producer_id: value.producer_id.clone(),
        compatibility_digest: value.compatibility_digest,
        encoded_size_bytes: value.encoded_size_bytes,
    })
}
