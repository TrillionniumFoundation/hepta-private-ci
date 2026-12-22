//! Fixed-g1 g4 readout artifacts with an exact published g3 predecessor.
//! This adapter neither authorizes Replay sources nor installs a runtime model.
use std::fs::File;
use codex_hepta_learning_artifacts::ArtifactKind;
use codex_hepta_learning_artifacts::ArtifactPublicationReceiptV1;
use codex_hepta_learning_artifacts::LearningArtifactOwnerService;
use codex_hepta_learning_artifacts::LearningArtifactPublishRequestV1;
use codex_hepta_learning_artifacts::ProvenanceModeV1;
use codex_hepta_learning_artifacts::ValidatedArtifactManifestV2;
use codex_hepta_learning_artifacts::validate_artifact_manifest_v2;
use codex_hepta_neuron::CellHeadV1;
use codex_hepta_neuron::FixedAnchorReadoutG4FitV1;
use codex_hepta_neuron::decode_cell_head_payload_v1;
use codex_hepta_neuron::encode_cell_head_payload_v1;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use super::CellRidgeArtifactErrorV1 as Error;
use super::CellRidgeReadoutArtifactPinV3;
use super::CellRidgeRowSourcesV1;

#[path = "cell_ridge_readout_artifact_owner_v4.rs"]
mod owner;
pub use owner::LoadedCellRidgeReadoutArtifactV4;

/// Historical claims only. The host must read all three actual source scopes.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellRidgeReadoutProvenanceV4 {
    pub native_namespace_digest: Digest32,
    pub predecessor_active_binding_digest: Digest32,
    pub target_digest: Digest32,
    pub original_member_index_digest: Digest32,
    pub inherited_g3_training_closure: Digest32,
    pub training_closure_frontier: Digest32,
    pub normalization_digest: Digest32,
    pub captured_checkpoint_digest: Digest32,
    pub captured_sequence: u64,
    pub captured_epoch: u64,
    pub rows: CellRidgeRowSourcesV1,
}
impl CellRidgeReadoutProvenanceV4 {
    pub fn digest(&self) -> Result<Digest32, Error> {
        let values = [
            self.native_namespace_digest, self.predecessor_active_binding_digest,
            self.target_digest, self.original_member_index_digest,
            self.inherited_g3_training_closure, self.training_closure_frontier,
            self.normalization_digest, self.captured_checkpoint_digest, self.rows.digest(),
        ];
        if self.captured_epoch == 0 || self.captured_sequence == 0
            || values.iter().copied().any(Digest32::is_zero)
            || self.rows.row_manifest_digest() != self.training_closure_frontier
        { return Err(Error::Binding("g4 readout provenance")); }
        let mut bytes = self.captured_epoch.to_be_bytes().to_vec();
        bytes.extend_from_slice(&self.captured_sequence.to_be_bytes());
        for value in values { bytes.extend_from_slice(value.as_array()); }
        Ok(Digest32::of_parts(&[b"hepta.ridge-readout.triple-source-provenance.v4", &bytes]))
    }
}

/// Untrusted expected metadata; the original V3 descriptor keeps its own bytes
/// and interpretation. Loading must match actual owners and every ancestor.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellRidgeReadoutArtifactPinV4 {
    pub operation_id: StableId,
    pub predecessor_pin: CellRidgeReadoutArtifactPinV3,
    pub predecessor_manifest: ValidatedArtifactManifestV2,
    pub predecessor_head: CellHeadV1,
    pub head_digest: Digest32,
    pub numerical_contract_digest: Digest32,
    pub numerical_snapshot_digest: Digest32,
    pub numerical_snapshot_bytes: u64,
    pub regularization_q24: u64,
    pub provenance: CellRidgeReadoutProvenanceV4,
}
impl CellRidgeReadoutArtifactPinV4 {
    pub fn source_dataset_digests(&self) -> Result<Vec<Digest32>, Error> {
        let mut sources = self.predecessor_pin.source_dataset_digests()?;
        sources.extend_from_slice(&self.predecessor_manifest.manifest.source_dataset_digests);
        sources.extend_from_slice(self.provenance.rows.source_dataset_digests());
        sources.push(self.numerical_snapshot_digest);
        sources.sort_unstable(); sources.dedup();
        if sources.is_empty() || sources.len() > 64 || sources.iter().copied().any(Digest32::is_zero) {
            return Err(Error::Binding("g4 readout source union"));
        }
        Ok(sources)
    }
    pub fn compatibility_digest(&self) -> Result<Digest32, Error> {
        let mut sources = Vec::new();
        for digest in self.source_dataset_digests()? { sources.extend_from_slice(digest.as_array()); }
        Ok(Digest32::of_parts(&[
            b"hepta.ridge-readout.fixed-anchor-artifact.v4", self.operation_id.as_str().as_bytes(),
            self.predecessor_pin.compatibility_digest()?.as_array(),
            self.predecessor_manifest.manifest_digest.as_array(), self.predecessor_head.head_digest().as_array(),
            self.head_digest.as_array(), self.numerical_contract_digest.as_array(),
            self.numerical_snapshot_digest.as_array(), &self.numerical_snapshot_bytes.to_be_bytes(),
            &self.regularization_q24.to_be_bytes(), self.provenance.digest()?.as_array(), &sources,
        ]))
    }
    pub fn schema_profile_digest(&self) -> Digest32 { self.predecessor_pin.schema_profile_digest() }
    pub fn lineage_digests(&self) -> Result<Vec<Digest32>, Error> {
        let mut lineage = self.predecessor_pin.lineage_digests()?;
        lineage.extend([
            self.predecessor_manifest.manifest_digest, self.predecessor_head.head_digest(),
            self.head_digest, self.numerical_contract_digest, self.numerical_snapshot_digest,
            self.provenance.native_namespace_digest, self.provenance.predecessor_active_binding_digest,
            self.provenance.training_closure_frontier, self.provenance.inherited_g3_training_closure,
            self.provenance.original_member_index_digest, self.provenance.captured_checkpoint_digest,
            self.provenance.digest()?, self.compatibility_digest()?,
        ]);
        lineage.sort_unstable(); lineage.dedup(); Ok(lineage)
    }
    pub(super) fn validate(&self, candidate: &CellHeadV1, now: u64) -> Result<(), Error> {
        let prior = &self.predecessor_pin;
        let p = &self.predecessor_head;
        // Preserve the exact original g1/g2/g3 validation, including its current
        // time windows and g3 auxiliary coefficients. No V3 reinterpretation.
        prior.validate(p, now)?;
        let validated = &self.predecessor_manifest;
        let m = &validated.manifest;
        let bytes = encode_cell_head_payload_v1(p);
        if validate_artifact_manifest_v2(m.clone(), now).map_err(Error::Manifest)? != *validated
            || decode_cell_head_payload_v1(&bytes, m.bytes_digest).map_err(Error::Payload)? != *p
            || m.artifact_id != prior.operation_id || m.kind != ArtifactKind::Parameters
            || m.generation.get() != 3 || m.bytes_digest != prior.head_digest
            || m.encoded_size_bytes != bytes.len() as u64
            || m.provenance_mode != ProvenanceModeV1::DatasetDerived
            || m.predecessor_ids != [prior.predecessor_manifest.manifest.artifact_id.clone()]
            || m.rollback_predecessor.as_ref() != Some(&prior.predecessor_manifest.manifest.artifact_id)
            || m.compatibility_digest != prior.compatibility_digest()?
            || m.source_dataset_digests != prior.source_dataset_digests()?
            || m.lineage_digests != prior.lineage_digests()?
            || m.normalization_digest != prior.provenance.normalization_digest
            || m.schema_profile_digest != prior.schema_profile_digest()
            || m.objective_class_digest != prior.predecessor_manifest.manifest.objective_class_digest
            || self.provenance.inherited_g3_training_closure != prior.provenance.training_closure_frontier
            || self.provenance.normalization_digest != prior.provenance.normalization_digest
        { return Err(Error::Binding("g4 actual g3 descriptor")); }
        if [&prior.anchor_manifest, &prior.predecessor_manifest, validated].iter()
            .any(|ancestor| ancestor.manifest.artifact_id == self.operation_id)
            || candidate.generation().get() != 4 || candidate.head_digest() != self.head_digest
            || candidate.cell_id() != p.cell_id() || candidate.encoder_digest() != p.encoder_digest()
            || candidate.input_width() != p.input_width() || candidate.action_width() != p.action_width()
            || candidate.abstain_threshold_q24() != p.abstain_threshold_q24()
            || self.numerical_contract_digest != prior.numerical_contract_digest
            || self.regularization_q24 != prior.regularization_q24 || self.numerical_snapshot_bytes == 0
            || self.provenance.rows.numerical_snapshot_digest() != self.numerical_snapshot_digest
        { return Err(Error::Binding("g4 fixed-anchor/deployment roles")); }
        let action_weights = p.action_width().checked_mul(p.input_width()).ok_or(Error::Binding("g4 dimensions"))?;
        if candidate.weights_q24()[action_weights..] != p.weights_q24()[action_weights..]
            || candidate.bias_q24()[p.action_width()..] != p.bias_q24()[p.action_width()..]
        { return Err(Error::Binding("g4 non-action coefficients changed")); }
        self.provenance.digest()?; self.source_dataset_digests()?; Ok(())
    }
}

pub struct CellRidgeReadoutArtifactV4 { pin: CellRidgeReadoutArtifactPinV4, payload: Vec<u8> }
pub enum CellRidgeReadoutArtifactOutcomeV4 { NoParameterChange, Candidate(CellRidgeReadoutArtifactV4) }
impl CellRidgeReadoutArtifactV4 {
    #[allow(clippy::too_many_arguments, reason = "fixed anchor, actual g3 and source provenance remain separate")]
    pub fn from_fit(
        operation_id: StableId, fit: &FixedAnchorReadoutG4FitV1,
        predecessor_pin: CellRidgeReadoutArtifactPinV3, predecessor_manifest: ValidatedArtifactManifestV2,
        predecessor_head: CellHeadV1, provenance: CellRidgeReadoutProvenanceV4, now: u64,
    ) -> Result<CellRidgeReadoutArtifactOutcomeV4, Error> {
        if fit.anchor_head_digest() != predecessor_pin.anchor_head.head_digest()
            || fit.deployed_head_digest() != predecessor_head.head_digest()
        { return Err(Error::Binding("g4 fit parent identity")); }
        let head = fit.head();
        let pin = CellRidgeReadoutArtifactPinV4 {
            operation_id, predecessor_pin, predecessor_manifest, predecessor_head,
            head_digest: head.head_digest(), numerical_contract_digest: fit.training_fit().contract_digest,
            numerical_snapshot_digest: fit.numeric_snapshot_digest(), numerical_snapshot_bytes: fit.numeric_snapshot_bytes(),
            regularization_q24: fit.regularization_q24(), provenance,
        };
        pin.validate(head, now)?;
        let action_weights = head.input_width() * head.action_width();
        let changed = head.weights_q24()[..action_weights] != pin.predecessor_head.weights_q24()[..action_weights]
            || head.bias_q24()[..head.action_width()] != pin.predecessor_head.bias_q24()[..head.action_width()];
        if changed != fit.has_action_change() { return Err(Error::Binding("g4 fit change identity")); }
        if !changed { return Ok(CellRidgeReadoutArtifactOutcomeV4::NoParameterChange); }
        Ok(CellRidgeReadoutArtifactOutcomeV4::Candidate(Self { pin, payload: encode_cell_head_payload_v1(head) }))
    }
    pub fn pin(&self) -> &CellRidgeReadoutArtifactPinV4 { &self.pin }
    pub fn payload(&self) -> &[u8] { &self.payload }
    pub fn acknowledged_receipt(&self, owner: &LearningArtifactOwnerService, request: &LearningArtifactPublishRequestV1)
        -> Result<Option<ArtifactPublicationReceiptV1>, Error>
    { owner::acknowledged_receipt(&self.pin, &self.payload, owner, request) }
}
pub fn publish_cell_ridge_readout_artifact_v4(
    artifact: &CellRidgeReadoutArtifactV4, owner: &mut LearningArtifactOwnerService, request: LearningArtifactPublishRequestV1,
) -> Result<ArtifactPublicationReceiptV1, Error> { owner::publish(artifact, owner, request) }
pub fn load_cell_ridge_readout_artifact_v4(
    pin: &CellRidgeReadoutArtifactPinV4, owner: &LearningArtifactOwnerService, request: &LearningArtifactPublishRequestV1,
    snapshot: File, payload: File, now: u64,
) -> Result<LoadedCellRidgeReadoutArtifactV4, Error> { owner::load(pin, owner, request, snapshot, payload, now) }
