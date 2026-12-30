//! A bounded direct-edit candidate path, separate from the BP handoff.
//!
//! The host retains the binding before dispatch. It supplies the replay
//! evidence independently after checking the edit and its protected set.
//! Hashes bind bytes, not semantic correctness. Publication still uses the
//! owner lease and withdrawal checks and does not select or activate a model.

use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;

use crate::ArtifactKind;
use crate::ArtifactPublicationReceiptV1;
use crate::LearningArtifactOwnerService;
use crate::LearningArtifactOwnerServiceError;
use crate::LearningArtifactPublishRequestV1;
use crate::ProvenanceModeV1;

const MAX_BYTES: usize = 64 * 1024 * 1024;

/// Host-approved, dataset-derived dense readout. Each row includes its bias.
/// The graph binds the class mapping and the order of all feature columns.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct HcsnDirectEditBindingV1 {
    pub operation_id: StableId,
    pub artifact_id: StableId,
    pub request_digest: Digest32,
    pub encoder_digest: Digest32,
    pub editor_digest: Digest32,
    pub runtime_tuple_digest: Digest32,
    pub base_parameters_digest: Digest32,
    pub dataset_digest: Digest32,
    pub protected_set_digest: Digest32,
    pub target_generation: Generation,
    pub rows: u32,
    pub columns_with_bias: u32,
    pub maximum_changed_rows: u32,
    pub protected_examples: u64,
}

/// Host-verified replay facts. The receipt covers the complete edit history,
/// rejected candidates, costs and the independently evaluated anchor outcomes.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct HcsnDirectEditReplayV1 {
    pub binding_digest: Digest32,
    pub candidate_digest: Digest32,
    pub receipt_digest: Digest32,
    pub changed_rows: u32,
    pub protected_examples: u64,
    pub regressions: u64,
}

/// A failed admission never reaches the artifact owner.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum HcsnDirectEditErrorV1 {
    InvalidBinding,
    WrongBase,
    WrongLayout,
    NonFinite,
    ChangeBudget,
    ReplayMismatch,
    ProtectionFailed,
    ManifestMismatch,
    MissingLineage,
}

impl std::fmt::Display for HcsnDirectEditErrorV1 {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        write!(f, "HCSN direct edit rejected: {self:?}")
    }
}

impl std::error::Error for HcsnDirectEditErrorV1 {}

impl HcsnDirectEditBindingV1 {
    fn inputs(&self) -> [Digest32; 7] {
        [
            self.request_digest,
            self.encoder_digest,
            self.editor_digest,
            self.runtime_tuple_digest,
            self.base_parameters_digest,
            self.dataset_digest,
            self.protected_set_digest,
        ]
    }

    /// Fixed-order, domain-separated binding. No optimizer counters or gradients.
    pub fn digest(&self) -> Digest32 {
        let mut bytes = b"hepta.hcsn.direct-edit.binding.v1\0".to_vec();
        for id in [&self.operation_id, &self.artifact_id] {
            bytes.extend_from_slice(Digest32::of_bytes(id.as_str().as_bytes()).as_array());
        }
        for digest in self.inputs() {
            bytes.extend_from_slice(digest.as_array());
        }
        for count in [
            self.target_generation.get(),
            u64::from(self.rows),
            u64::from(self.columns_with_bias),
            u64::from(self.maximum_changed_rows),
            self.protected_examples,
        ] {
            bytes.extend_from_slice(&count.to_be_bytes());
        }
        Digest32::of_bytes(&bytes)
    }

    /// Raw little-endian finite f64 rows, with the bias in the last column.
    pub fn layout_digest(&self) -> Digest32 {
        let mut bytes = b"hepta.hcsn.direct-edit.f64le.bias-last.v1\0".to_vec();
        bytes.extend_from_slice(&self.rows.to_be_bytes());
        bytes.extend_from_slice(&self.columns_with_bias.to_be_bytes());
        Digest32::of_bytes(&bytes)
    }
}

/// A candidate that can only be sent through the existing owner.
#[derive(Clone, Debug)]
pub struct PreparedHcsnDirectEditV1 {
    request: LearningArtifactPublishRequestV1,
}

impl PreparedHcsnDirectEditV1 {
    /// Delegate to normal publication, including retry and revocation checks.
    pub fn publish(
        self,
        owner: &mut LearningArtifactOwnerService,
    ) -> Result<ArtifactPublicationReceiptV1, LearningArtifactOwnerServiceError> {
        owner.publish(self.request)
    }
}

fn finite(bytes: &[u8]) -> bool {
    bytes.chunks_exact(8).all(|part| {
        let mut value = [0_u8; 8];
        value.copy_from_slice(part);
        f64::from_le_bytes(value).is_finite()
    })
}

/// Check actual parameter bytes against host-bound replay evidence. The caller
/// must provide the independently retained base and the admitted job binding.
pub fn prepare_hcsn_direct_edit_v1(
    expected: &HcsnDirectEditBindingV1,
    base: &[u8],
    receipt: &[u8],
    replay: &HcsnDirectEditReplayV1,
    request: LearningArtifactPublishRequestV1,
) -> Result<PreparedHcsnDirectEditV1, HcsnDirectEditErrorV1> {
    use HcsnDirectEditErrorV1 as Error;
    if expected.rows == 0
        || expected.columns_with_bias < 2
        || !(1..=expected.rows).contains(&expected.maximum_changed_rows)
        || expected.protected_examples == 0
        || expected.inputs().iter().any(|d| d.is_zero())
    {
        return Err(Error::InvalidBinding);
    }
    let length = u64::from(expected.rows)
        .checked_mul(u64::from(expected.columns_with_bias))
        .and_then(|n| n.checked_mul(8))
        .ok_or(Error::WrongLayout)?;
    if length > MAX_BYTES as u64
        || base.len() as u64 != length
        || base.len() != request.payload.len()
    {
        return Err(Error::WrongLayout);
    }
    if Digest32::of_bytes(base) != expected.base_parameters_digest {
        return Err(Error::WrongBase);
    }
    if !finite(base) || !finite(&request.payload) {
        return Err(Error::NonFinite);
    }
    let width = expected.columns_with_bias as usize * 8;
    let changed = base
        .chunks_exact(width)
        .zip(request.payload.chunks_exact(width))
        .filter(|(old, new)| old != new)
        .count();
    if changed == 0 || changed > expected.maximum_changed_rows as usize {
        return Err(Error::ChangeBudget);
    }
    let binding = expected.digest();
    let candidate = Digest32::of_bytes(&request.payload);
    if replay.binding_digest != binding
        || replay.candidate_digest != candidate
        || receipt.is_empty()
        || receipt.len() > 1024 * 1024
        || Digest32::of_bytes(receipt) != replay.receipt_digest
        || replay.changed_rows as usize != changed
    {
        return Err(Error::ReplayMismatch);
    }
    if replay.protected_examples != expected.protected_examples || replay.regressions != 0 {
        return Err(Error::ProtectionFailed);
    }
    let manifest = &request.admission.validated_manifest.manifest;
    if request.operation_id != expected.operation_id
        || manifest.artifact_id != expected.artifact_id
        || manifest.kind != ArtifactKind::Parameters
        || manifest.provenance_mode != ProvenanceModeV1::DatasetDerived
        || manifest.generation != expected.target_generation
        || manifest.bytes_digest != candidate
        || manifest.encoded_size_bytes != length
        || manifest.training_code_digest != expected.editor_digest
        || manifest.runtime_tuple_digest != expected.runtime_tuple_digest
        || manifest.schema_profile_digest != expected.layout_digest()
        || manifest.source_dataset_digests != vec![expected.dataset_digest]
    {
        return Err(Error::ManifestMismatch);
    }
    if [
        binding,
        expected.request_digest,
        expected.encoder_digest,
        expected.base_parameters_digest,
        expected.protected_set_digest,
        replay.receipt_digest,
    ]
    .iter()
    .any(|d| !manifest.lineage_digests.contains(d))
    {
        return Err(Error::MissingLineage);
    }
    Ok(PreparedHcsnDirectEditV1 { request })
}
