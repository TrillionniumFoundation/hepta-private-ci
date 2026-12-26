//! Fixed-anchor g3 readout artifacts on the existing artifact owner.
//!
//! This interface carries no CellDefinition, CellUpdateRequest or installation
//! authority. The host revalidates the live g2 slot and both Replay closures.

use std::fs::File;

use codex_hepta_learning_artifacts::ArtifactKind;
use codex_hepta_learning_artifacts::ArtifactPublicationReceiptV1;
use codex_hepta_learning_artifacts::LearningArtifactOwnerService;
use codex_hepta_learning_artifacts::LearningArtifactPublishRequestV1;
use codex_hepta_learning_artifacts::ValidatedArtifactManifestV2;
use codex_hepta_learning_artifacts::validate_artifact_manifest_v2;
use codex_hepta_neuron::CellHeadV1;
use codex_hepta_neuron::FixedAnchorReadoutFitV1;
use codex_hepta_neuron::decode_cell_head_payload_v1;
use codex_hepta_neuron::encode_cell_head_payload_v1;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use super::CellRidgeArtifactErrorV1 as Error;
use super::CellRidgeRowSourcesV1;

#[path = "cell_ridge_readout_artifact_owner_v3.rs"]
mod owner;
pub use owner::LoadedCellRidgeReadoutArtifactV3;

/// Untrusted retained claims, reconstructed by the dual-scope host at use.
/// Capture is a verified historical prefix, not the current publication CAS.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellRidgeReadoutProvenanceV3 {
    pub target_digest: Digest32,
    pub original_member_index_digest: Digest32,
    pub training_closure_frontier: Digest32,
    pub running_g2_source_frontier: Digest32,
    pub normalization_digest: Digest32,
    pub captured_checkpoint_digest: Digest32,
    pub captured_sequence: u64,
    pub captured_epoch: u64,
    pub rows: CellRidgeRowSourcesV1,
}

impl CellRidgeReadoutProvenanceV3 {
    pub fn digest(&self) -> Result<Digest32, Error> {
        let values = [
            self.target_digest,
            self.original_member_index_digest,
            self.training_closure_frontier,
            self.running_g2_source_frontier,
            self.normalization_digest,
            self.captured_checkpoint_digest,
            self.rows.digest(),
        ];
        if self.captured_epoch == 0
            || self.captured_sequence == 0
            || values.iter().copied().any(Digest32::is_zero)
            || self.rows.row_manifest_digest() != self.training_closure_frontier
        {
            return Err(Error::Binding("readout provenance"));
        }
        let mut bytes = self.captured_epoch.to_be_bytes().to_vec();
        bytes.extend_from_slice(&self.captured_sequence.to_be_bytes());
        for value in values {
            bytes.extend_from_slice(value.as_array());
        }
        Ok(Digest32::of_parts(&[
            b"hepta.ridge-readout.dual-source-provenance.v3",
            &bytes,
        ]))
    }
}

/// Expected metadata only. Embedded g1/g2 heads are bounded canonical claims;
/// actual current owner manifests, time windows and withdrawal state must match.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellRidgeReadoutArtifactPinV3 {
    pub operation_id: StableId,
    pub anchor_manifest: ValidatedArtifactManifestV2,
    pub predecessor_manifest: ValidatedArtifactManifestV2,
    pub anchor_head: CellHeadV1,
    pub predecessor_head: CellHeadV1,
    pub head_digest: Digest32,
    pub numerical_contract_digest: Digest32,
    pub numerical_snapshot_digest: Digest32,
    pub numerical_snapshot_bytes: u64,
    pub regularization_q24: u64,
    pub provenance: CellRidgeReadoutProvenanceV3,
}

impl CellRidgeReadoutArtifactPinV3 {
    pub fn source_dataset_digests(&self) -> Result<Vec<Digest32>, Error> {
        let mut sources = self.anchor_manifest.manifest.source_dataset_digests.clone();
        sources.extend_from_slice(&self.predecessor_manifest.manifest.source_dataset_digests);
        sources.extend_from_slice(self.provenance.rows.source_dataset_digests());
        sources.push(self.numerical_snapshot_digest);
        sources.sort_unstable();
        sources.dedup();
        if sources.is_empty()
            || sources.len() > 64
            || sources.iter().copied().any(Digest32::is_zero)
        {
            return Err(Error::Binding("readout source union"));
        }
        Ok(sources)
    }

    pub fn compatibility_digest(&self) -> Result<Digest32, Error> {
        let mut sources = Vec::new();
        for digest in self.source_dataset_digests()? {
            sources.extend_from_slice(digest.as_array());
        }
        Ok(Digest32::of_parts(&[
            b"hepta.ridge-readout.fixed-anchor-artifact.v3",
            self.operation_id.as_str().as_bytes(),
            self.anchor_manifest.manifest_digest.as_array(),
            self.predecessor_manifest.manifest_digest.as_array(),
            self.anchor_head.head_digest().as_array(),
            self.predecessor_head.head_digest().as_array(),
            self.head_digest.as_array(),
            self.numerical_contract_digest.as_array(),
            self.numerical_snapshot_digest.as_array(),
            &self.numerical_snapshot_bytes.to_be_bytes(),
            &self.regularization_q24.to_be_bytes(),
            self.provenance.digest()?.as_array(),
            &sources,
        ]))
    }

    pub fn schema_profile_digest(&self) -> Digest32 {
        Digest32::of_bytes(b"hepta.neuron.cell-head.v1")
    }

    pub fn lineage_digests(&self) -> Result<Vec<Digest32>, Error> {
        let mut lineage = vec![
            self.anchor_manifest.manifest_digest,
            self.predecessor_manifest.manifest_digest,
            self.anchor_head.head_digest(),
            self.predecessor_head.head_digest(),
            self.head_digest,
            self.numerical_contract_digest,
            self.numerical_snapshot_digest,
            self.provenance.training_closure_frontier,
            self.provenance.running_g2_source_frontier,
            self.provenance.original_member_index_digest,
            self.provenance.captured_checkpoint_digest,
            self.provenance.digest()?,
            self.compatibility_digest()?,
        ];
        lineage.sort_unstable();
        lineage.dedup();
        Ok(lineage)
    }

    pub(super) fn validate(&self, candidate: &CellHeadV1, now: u64) -> Result<(), Error> {
        let g1 = &self.anchor_manifest.manifest;
        let g2 = &self.predecessor_manifest.manifest;
        for (manifest, head, generation) in [
            (&self.anchor_manifest, &self.anchor_head, 1),
            (&self.predecessor_manifest, &self.predecessor_head, 2),
        ] {
            let m = &manifest.manifest;
            let encoded = encode_cell_head_payload_v1(head);
            let decoded =
                decode_cell_head_payload_v1(&encoded, m.bytes_digest).map_err(Error::Payload)?;
            if validate_artifact_manifest_v2(m.clone(), now).map_err(Error::Manifest)? != *manifest
                || m.kind != ArtifactKind::Parameters
                || m.generation.get() != generation
                || head.generation() != m.generation
                || head.head_digest() != m.bytes_digest
                || m.encoded_size_bytes != encoded.len() as u64
                || decoded != *head
                || m.normalization_digest != self.provenance.normalization_digest
            {
                return Err(Error::Binding("readout anchor/predecessor identity"));
            }
        }
        let a = &self.anchor_head;
        let p = &self.predecessor_head;
        if !g1.predecessor_ids.is_empty()
            || g2.predecessor_ids != [g1.artifact_id.clone()]
            || g2.rollback_predecessor.as_ref() != Some(&g1.artifact_id)
            || self.operation_id == g1.artifact_id
            || self.operation_id == g2.artifact_id
            || g1.artifact_id == g2.artifact_id
            || g1.objective_class_digest != g2.objective_class_digest
            || a.cell_id() != p.cell_id()
            || a.encoder_digest() != p.encoder_digest()
            || a.input_width() != p.input_width()
            || a.action_width() != p.action_width()
            || candidate.generation().get() != 3
            || candidate.head_digest() != self.head_digest
            || candidate.cell_id() != p.cell_id()
            || candidate.encoder_digest() != p.encoder_digest()
            || candidate.input_width() != p.input_width()
            || candidate.action_width() != p.action_width()
            || candidate.abstain_threshold_q24() != p.abstain_threshold_q24()
            || self.numerical_contract_digest.is_zero()
            || self.numerical_snapshot_bytes == 0
            || !(1..=(1_u64 << 40)).contains(&self.regularization_q24)
            || self.provenance.rows.numerical_snapshot_digest() != self.numerical_snapshot_digest
        {
            return Err(Error::Binding("readout fixed-anchor/deployment roles"));
        }
        let action_weights = p
            .action_width()
            .checked_mul(p.input_width())
            .ok_or(Error::Binding("readout dimensions"))?;
        if candidate.weights_q24()[action_weights..] != p.weights_q24()[action_weights..]
            || candidate.bias_q24()[p.action_width()..] != p.bias_q24()[p.action_width()..]
        {
            return Err(Error::Binding("readout non-action coefficients changed"));
        }
        self.provenance.digest()?;
        self.source_dataset_digests()?;
        Ok(())
    }
}

pub struct CellRidgeReadoutArtifactV3 {
    pin: CellRidgeReadoutArtifactPinV3,
    payload: Vec<u8>,
}

/// NoParameterChange creates no publication. The caller still owns its input
/// collection; unchanged parameters never authorize dropping new source rows.
pub enum CellRidgeReadoutArtifactOutcomeV3 {
    NoParameterChange,
    Candidate(CellRidgeReadoutArtifactV3),
}

impl CellRidgeReadoutArtifactV3 {
    #[allow(
        clippy::too_many_arguments,
        reason = "separate numerical anchor, actual predecessor and provenance"
    )]
    pub fn from_fit(
        operation_id: StableId,
        fit: &FixedAnchorReadoutFitV1,
        anchor_head: CellHeadV1,
        predecessor_head: CellHeadV1,
        anchor_manifest: ValidatedArtifactManifestV2,
        predecessor_manifest: ValidatedArtifactManifestV2,
        provenance: CellRidgeReadoutProvenanceV3,
        now: u64,
    ) -> Result<CellRidgeReadoutArtifactOutcomeV3, Error> {
        let head = fit.head();
        if fit.anchor_head_digest() != anchor_head.head_digest()
            || fit.deployed_head_digest() != predecessor_head.head_digest()
        {
            return Err(Error::Binding("readout fit parent identity"));
        }
        let pin = CellRidgeReadoutArtifactPinV3 {
            operation_id,
            anchor_manifest,
            predecessor_manifest,
            anchor_head,
            predecessor_head,
            head_digest: head.head_digest(),
            numerical_contract_digest: fit.training_fit().contract_digest,
            numerical_snapshot_digest: fit.numeric_snapshot_digest(),
            numerical_snapshot_bytes: fit.numeric_snapshot_bytes(),
            regularization_q24: fit.regularization_q24(),
            provenance,
        };
        pin.validate(head, now)?;
        let action_weights = head.input_width() * head.action_width();
        let changed = head.weights_q24()[..action_weights]
            != pin.predecessor_head.weights_q24()[..action_weights]
            || head.bias_q24()[..head.action_width()]
                != pin.predecessor_head.bias_q24()[..head.action_width()];
        if changed != fit.has_action_change() {
            return Err(Error::Binding("readout fit change identity"));
        }
        if !changed {
            return Ok(CellRidgeReadoutArtifactOutcomeV3::NoParameterChange);
        }
        Ok(CellRidgeReadoutArtifactOutcomeV3::Candidate(Self {
            pin,
            payload: encode_cell_head_payload_v1(head),
        }))
    }
    pub fn pin(&self) -> &CellRidgeReadoutArtifactPinV3 {
        &self.pin
    }
    pub fn payload(&self) -> &[u8] {
        &self.payload
    }
    pub fn acknowledged_receipt(
        &self,
        owner: &LearningArtifactOwnerService,
        request: &LearningArtifactPublishRequestV1,
    ) -> Result<Option<ArtifactPublicationReceiptV1>, Error> {
        owner::acknowledged_receipt(&self.pin, &self.payload, owner, request)
    }
}

/// Artifact publication only; the host rechecks both actual source closures.
pub fn publish_cell_ridge_readout_artifact_v3(
    artifact: &CellRidgeReadoutArtifactV3,
    owner: &mut LearningArtifactOwnerService,
    request: LearningArtifactPublishRequestV1,
) -> Result<ArtifactPublicationReceiptV1, Error> {
    owner::publish(artifact, owner, request)
}

/// Decode original owner-published bytes, without signing, fitting or publishing.
pub fn load_cell_ridge_readout_artifact_v3(
    pin: &CellRidgeReadoutArtifactPinV3,
    owner: &LearningArtifactOwnerService,
    request: &LearningArtifactPublishRequestV1,
    snapshot: File,
    payload: File,
    now: u64,
) -> Result<LoadedCellRidgeReadoutArtifactV3, Error> {
    owner::load(pin, owner, request, snapshot, payload, now)
}
