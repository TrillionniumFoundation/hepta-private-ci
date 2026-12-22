//! Bounded nine-file restart claims; decoding creates no live runtime ability.
use std::fs::File;
use std::io::Read;
use std::io::Seek;
use codex_hepta_intelligence::CellRidgeReadoutArtifactPinV4;
use codex_hepta_learning_artifacts::LearningArtifactOwnerService;
use codex_hepta_learning_artifacts::LearningArtifactPublishRequestV1;
use codex_hepta_learning_ledger::LedgerWriter;
use codex_hepta_types::Digest32;
use super::super::super::codec as fixed_codec;
use super::cold_v4::LoadedSharedRidgeReadoutCandidateV4;
use crate::AgentdSharedReplayHostV1;
use crate::DescendantRidgeReplayHostV2;
use crate::FixedAnchorRidgeStateV1;
use crate::RidgeReadoutPublicationErrorV4;
use crate::RidgeReadoutRestoreFilesV3;
use crate::SharedRidgeReadoutCandidateV4;
use crate::SharedRidgeReadoutRestoreIdentityV3;
use crate::SharedRidgeRestoreErrorV1 as Error;
use crate::SharedRidgeSourceBatchV2;
use crate::shared_ridge_restore::MAX_SHARED_RIDGE_RESTORE_BYTES_V1;
use crate::shared_ridge_restore::PublicationMetadataV1;

#[path = "shared_ridge_readout_g4_restore_codec.rs"]
mod codec;

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct SharedRidgeReadoutRestoreIdentityV4 { pub bytes_digest: Digest32, pub byte_count: u64 }
pub struct SharedRidgeReadoutRestoreRecordV4 {
    pub pin: CellRidgeReadoutArtifactPinV4,
    ancestor: SharedRidgeReadoutRestoreIdentityV3,
    publication: PublicationMetadataV1,
    original_state: Vec<u8>,
    new_batches: Vec<SharedRidgeSourceBatchV2>,
}
/// Nine caller-opened originals; no trust configuration or path comes from a
/// sidecar. The six-file V3 envelope keeps its original decoder and meaning.
pub struct RidgeReadoutRestoreFilesV4 {
    pub ancestor_g3: RidgeReadoutRestoreFilesV3,
    pub candidate_restore: File,
    pub candidate_snapshot: File,
    pub candidate_payload: File,
}
pub struct RestoredSharedRidgeReadoutV4 {
    pub host: DescendantRidgeReplayHostV2,
    pub candidate: LoadedSharedRidgeReadoutCandidateV4,
}
impl SharedRidgeReadoutRestoreRecordV4 {
    pub fn publication_request(&self, payload: &mut File) -> Result<LearningArtifactPublishRequestV1, Error> {
        let metadata = payload.metadata()?;
        if !metadata.is_file() || metadata.len() != self.publication.payload_bytes || metadata.len() > 64 * 1024 * 1024 {
            return Err(Error::Bounds);
        }
        payload.rewind()?;
        let mut bytes = Vec::with_capacity(metadata.len() as usize);
        (&mut *payload).take(64 * 1024 * 1024 + 1).read_to_end(&mut bytes)?;
        if bytes.len() as u64 != self.publication.payload_bytes || Digest32::of_bytes(&bytes) != self.publication.payload_digest {
            return Err(Error::Invalid("g4 readout payload identity"));
        }
        payload.rewind()?;
        Ok(LearningArtifactPublishRequestV1 {
            operation_id: self.publication.operation_id.clone(), admission: self.publication.admission.clone(), payload: bytes,
            signed_current_head: self.publication.signed_current_head.clone(),
            expected_registry_predecessor_head: self.publication.expected_registry_predecessor_head, now: self.publication.now,
        })
    }
}

pub fn encode_shared_ridge_readout_restore_v4(
    candidate: &SharedRidgeReadoutCandidateV4, request: &LearningArtifactPublishRequestV1,
    ancestor: &SharedRidgeReadoutRestoreIdentityV3,
) -> Result<Vec<u8>, RidgeReadoutPublicationErrorV4> {
    if request.payload.as_slice() != candidate.payload() || request.operation_id != candidate.pin().operation_id {
        return Err(Error::Invalid("g4 candidate/request identity").into());
    }
    let (original_state, new_batches) = candidate.retained_g4_claims()?;
    let publication = PublicationMetadataV1 {
        operation_id: request.operation_id.clone(), admission: request.admission.clone(),
        signed_current_head: request.signed_current_head.clone(),
        expected_registry_predecessor_head: request.expected_registry_predecessor_head, now: request.now,
        payload_digest: Digest32::of_bytes(&request.payload), payload_bytes: request.payload.len() as u64,
    };
    Ok(codec::encode_claims(candidate.pin(), ancestor, &publication, &original_state, &new_batches)?)
}
pub fn decode_shared_ridge_readout_restore_v4(bytes: &[u8]) -> Result<SharedRidgeReadoutRestoreRecordV4, Error> { codec::decode(bytes) }
pub fn read_shared_ridge_readout_restore_v4(
    mut file: File, expected: &SharedRidgeReadoutRestoreIdentityV4,
) -> Result<SharedRidgeReadoutRestoreRecordV4, Error> {
    let metadata = file.metadata()?;
    if !metadata.is_file() || expected.bytes_digest.is_zero() || expected.byte_count == 0
        || expected.byte_count > MAX_SHARED_RIDGE_RESTORE_BYTES_V1 as u64 || metadata.len() != expected.byte_count
    { return Err(Error::Bounds); }
    file.rewind()?;
    let mut bytes = Vec::with_capacity(expected.byte_count as usize);
    file.take(MAX_SHARED_RIDGE_RESTORE_BYTES_V1 as u64 + 1).read_to_end(&mut bytes)?;
    if bytes.len() as u64 != expected.byte_count || Digest32::of_bytes(&bytes) != expected.bytes_digest {
        return Err(Error::Invalid("g4 restore expected identity"));
    }
    decode_shared_ridge_readout_restore_v4(&bytes)
}
/// Empty caller-staged regular file only. Caller owns create_new/rename/dir
/// sync and independently retains expected identity; no publication is implied.
pub fn write_shared_ridge_readout_restore_v4(
    file: File, candidate: &SharedRidgeReadoutCandidateV4, request: &LearningArtifactPublishRequestV1,
    ancestor: &SharedRidgeReadoutRestoreIdentityV3,
) -> Result<SharedRidgeReadoutRestoreIdentityV4, RidgeReadoutPublicationErrorV4> {
    let bytes = encode_shared_ridge_readout_restore_v4(candidate, request, ancestor)?;
    fixed_codec::write_staged(file, &bytes)?;
    Ok(SharedRidgeReadoutRestoreIdentityV4 { bytes_digest: Digest32::of_bytes(&bytes), byte_count: bytes.len() as u64 })
}
impl AgentdSharedReplayHostV1 {
    /// Read original signatures/payloads, reconstruct original rows and all
    /// three current source scopes. No runtime Version, PreparedRidgeG4InputV1, solver or signer is
    /// created here; current g4 candidate evidence is not runtime installation.
    pub async fn load_readout_from_restore_v4(
        &self, files: RidgeReadoutRestoreFilesV4, expected: &SharedRidgeReadoutRestoreIdentityV4,
        ledger: &LedgerWriter, owner: &LearningArtifactOwnerService, now: u64,
    ) -> Result<RestoredSharedRidgeReadoutV4, RidgeReadoutPublicationErrorV4> {
        let RidgeReadoutRestoreFilesV4 { ancestor_g3, candidate_restore, candidate_snapshot, mut candidate_payload } = files;
        let record = read_shared_ridge_readout_restore_v4(candidate_restore, expected)?;
        let request = record.publication_request(&mut candidate_payload)?;
        let restored = self.load_readout_from_restore_v3(ancestor_g3, &record.ancestor, ledger, owner, now).await?;
        let (host, mut ancestor) = restored.into_parts();
        if ancestor.pin != record.pin.predecessor_pin {
            return Err(Error::Invalid("g4 original V3 pin").into());
        }
        let original_batches = fixed_codec::decode_batches(&record.original_state)?;
        let parent = ancestor.parent.as_mut().ok_or(Error::Invalid("g4 original g2 closed"))?;
        let original = self.collect_fixed_anchor_state(parent, ledger, owner, &original_batches, now).await?;
        if fixed_codec::encode(&original)? != record.original_state {
            return Err(Error::Invalid("g4 original canonical state reconstruction").into());
        }
        let candidate = host.load_published_readout_g4(
            ancestor, FixedAnchorRidgeStateV1 { inner: Some(original) }, &record.new_batches,
            &record.pin, ledger, owner, &request, candidate_snapshot, candidate_payload, now,
        ).await?;
        Ok(RestoredSharedRidgeReadoutV4 { host, candidate })
    }
}
