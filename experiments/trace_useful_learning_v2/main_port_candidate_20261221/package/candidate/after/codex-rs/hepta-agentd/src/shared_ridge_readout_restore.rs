//! Bounded restart claims for a published readout-only g3 artifact.
//! A private child of descendant_sources retains both original source scopes.
//! Decoding never creates grants, a fitted candidate, or an installed pointer.
use std::fs::File;
use std::io::Read;
use std::io::Seek;

use codex_hepta_intelligence::CellRidgeReadoutArtifactPinV3;
use codex_hepta_learning_artifacts::LearningArtifactOwnerService;
use codex_hepta_learning_artifacts::LearningArtifactPublishRequestV1;
use codex_hepta_learning_ledger::LedgerWriter;
use codex_hepta_types::Digest32;

use super::super::FixedAnchorRidgeStateV1;
use super::super::codec as fixed_codec;
use super::SharedRidgeSourceBatchV2;
use crate::AgentdSharedReplayHostV1;
use crate::DescendantRidgeReplayHostV2;
use crate::LoadedSharedRidgeReadoutCandidateV3;
use crate::RidgeReadoutPublicationErrorV3;
use crate::SharedRidgeReadoutCandidateV3;
use crate::SharedRidgeRestoreErrorV1 as Error;
use crate::read_shared_ridge_restore_v1;
use crate::shared_ridge_restore::MAX_SHARED_RIDGE_RESTORE_BYTES_V1;
use crate::shared_ridge_restore::PublicationMetadataV1;

#[path = "shared_ridge_readout_restore_codec.rs"]
mod codec;

/// Independently retained expected bytes, not a current owner or rollback proof.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct SharedRidgeReadoutRestoreIdentityV3 {
    pub bytes_digest: Digest32,
    pub byte_count: u64,
}

/// Complete retained claims. Source rows and matrices stay untrusted bytes until
/// actual owners reconstruct them and compare the entire canonical old state.
pub struct SharedRidgeReadoutRestoreRecordV3 {
    pub pin: CellRidgeReadoutArtifactPinV3,
    publication: PublicationMetadataV1,
    original_state: Vec<u8>,
    new_batches: Vec<SharedRidgeSourceBatchV2>,
}

/// Caller-opened originals. No filesystem path, owner configuration or trust
/// root is accepted from either restore envelope.
pub struct RidgeReadoutRestoreFilesV3 {
    pub predecessor_restore: File,
    pub predecessor_snapshot: File,
    pub predecessor_payload: File,
    pub candidate_restore: File,
    pub candidate_snapshot: File,
    pub candidate_payload: File,
}

pub struct RestoredSharedRidgeReadoutV3 {
    pub host: DescendantRidgeReplayHostV2,
    pub candidate: LoadedSharedRidgeReadoutCandidateV3,
}

impl RestoredSharedRidgeReadoutV3 {
    pub(crate) fn into_parts(
        self,
    ) -> (
        DescendantRidgeReplayHostV2,
        LoadedSharedRidgeReadoutCandidateV3,
    ) {
        (self.host, self.candidate)
    }
}

impl SharedRidgeReadoutRestoreRecordV3 {
    /// Preserve the historical request clock and signatures exactly. Current
    /// load time is a separate argument and is never obtained from this record.
    pub fn publication_request(
        &self,
        payload: &mut File,
    ) -> Result<LearningArtifactPublishRequestV1, Error> {
        let metadata = payload.metadata()?;
        if !metadata.is_file()
            || metadata.len() != self.publication.payload_bytes
            || metadata.len() > 64 * 1024 * 1024
        {
            return Err(Error::Bounds);
        }
        payload.rewind()?;
        let mut bytes = Vec::with_capacity(metadata.len() as usize);
        (&mut *payload)
            .take(64 * 1024 * 1024 + 1)
            .read_to_end(&mut bytes)?;
        if bytes.len() as u64 != self.publication.payload_bytes
            || Digest32::of_bytes(&bytes) != self.publication.payload_digest
        {
            return Err(Error::Invalid("readout payload identity"));
        }
        payload.rewind()?;
        Ok(LearningArtifactPublishRequestV1 {
            operation_id: self.publication.operation_id.clone(),
            admission: self.publication.admission.clone(),
            payload: bytes,
            signed_current_head: self.publication.signed_current_head.clone(),
            expected_registry_predecessor_head: self.publication.expected_registry_predecessor_head,
            now: self.publication.now,
        })
    }
}

/// Historical claims only; writing these does not refresh their permissions.
/// The canonical old state contains original batches, exact members and i128
/// moments. The original signed new-scope relations are retained without signing.
pub fn encode_shared_ridge_readout_restore_v3(
    candidate: &SharedRidgeReadoutCandidateV3,
    request: &LearningArtifactPublishRequestV1,
) -> Result<Vec<u8>, RidgeReadoutPublicationErrorV3> {
    let inner = candidate
        .fitted
        .prepared
        .inner
        .as_ref()
        .ok_or(Error::Invalid("closed readout prepared input"))?;
    if request.payload.as_slice() != candidate.payload()
        || request.operation_id != candidate.pin().operation_id
        || candidate.fitted.prepared.summary() != &candidate.fitted.binding.input
    {
        return Err(Error::Invalid("readout candidate/request identity").into());
    }
    let original_state = fixed_codec::encode(&inner.original)?;
    let publication = PublicationMetadataV1 {
        operation_id: request.operation_id.clone(),
        admission: request.admission.clone(),
        signed_current_head: request.signed_current_head.clone(),
        expected_registry_predecessor_head: request.expected_registry_predecessor_head,
        now: request.now,
        payload_digest: Digest32::of_bytes(&request.payload),
        payload_bytes: request.payload.len() as u64,
    };
    Ok(codec::encode_claims(
        candidate.pin(),
        &publication,
        &original_state,
        &inner.batches,
    )?)
}

pub fn decode_shared_ridge_readout_restore_v3(
    bytes: &[u8],
) -> Result<SharedRidgeReadoutRestoreRecordV3, Error> {
    codec::decode(bytes)
}

pub fn read_shared_ridge_readout_restore_v3(
    mut file: File,
    expected: &SharedRidgeReadoutRestoreIdentityV3,
) -> Result<SharedRidgeReadoutRestoreRecordV3, Error> {
    let metadata = file.metadata()?;
    if !metadata.is_file()
        || expected.bytes_digest.is_zero()
        || expected.byte_count == 0
        || expected.byte_count > MAX_SHARED_RIDGE_RESTORE_BYTES_V1 as u64
        || metadata.len() != expected.byte_count
    {
        return Err(Error::Bounds);
    }
    file.rewind()?;
    let mut bytes = Vec::with_capacity(expected.byte_count as usize);
    file.take(MAX_SHARED_RIDGE_RESTORE_BYTES_V1 as u64 + 1)
        .read_to_end(&mut bytes)?;
    if bytes.len() as u64 != expected.byte_count
        || Digest32::of_bytes(&bytes) != expected.bytes_digest
    {
        return Err(Error::Invalid("readout restore expected identity"));
    }
    decode_shared_ridge_readout_restore_v3(&bytes)
}

/// Write and sync an empty staged regular file before publication. The caller
/// owns create_new, rename, directory sync and retention of the returned pin.
/// This write is not atomic with artifact publication and creates no authority.
pub fn write_shared_ridge_readout_restore_v3(
    file: File,
    candidate: &SharedRidgeReadoutCandidateV3,
    request: &LearningArtifactPublishRequestV1,
) -> Result<SharedRidgeReadoutRestoreIdentityV3, RidgeReadoutPublicationErrorV3> {
    let bytes = encode_shared_ridge_readout_restore_v3(candidate, request)?;
    fixed_codec::write_staged(file, &bytes)?;
    Ok(SharedRidgeReadoutRestoreIdentityV3 {
        bytes_digest: Digest32::of_bytes(&bytes),
        byte_count: bytes.len() as u64,
    })
}

impl AgentdSharedReplayHostV1 {
    /// Reconstruct from original durable owner files. This reads the original
    /// g2 publication, rebuilds all old rows, then requires explicit new-scope
    /// grants for the same members and cold-loads the original g3 publication.
    /// There is no solver, signer, publisher or installation operation here.
    pub async fn load_readout_from_restore_v3(
        &self,
        files: RidgeReadoutRestoreFilesV3,
        expected: &SharedRidgeReadoutRestoreIdentityV3,
        ledger: &LedgerWriter,
        owner: &LearningArtifactOwnerService,
        now: u64,
    ) -> Result<RestoredSharedRidgeReadoutV3, RidgeReadoutPublicationErrorV3> {
        let RidgeReadoutRestoreFilesV3 {
            predecessor_restore,
            predecessor_snapshot,
            mut predecessor_payload,
            candidate_restore,
            candidate_snapshot,
            mut candidate_payload,
        } = files;
        let record = read_shared_ridge_readout_restore_v3(candidate_restore, expected)?;
        let predecessor_record = read_shared_ridge_restore_v1(predecessor_restore)?;
        let predecessor_request =
            predecessor_record.publication_request(&mut predecessor_payload)?;
        let request = record.publication_request(&mut candidate_payload)?;
        let mut parent = self
            .read_current_published_ridge_parent(
                &predecessor_record.pin,
                ledger,
                owner,
                &predecessor_request,
                predecessor_snapshot,
                predecessor_payload,
                now,
            )
            .await?;
        let original_batches = fixed_codec::decode_batches(&record.original_state)?;
        let original = self
            .collect_fixed_anchor_state(&mut parent, ledger, owner, &original_batches, now)
            .await?;
        if fixed_codec::encode(&original)? != record.original_state {
            return Err(Error::Invalid("readout original canonical state reconstruction").into());
        }
        let state = FixedAnchorRidgeStateV1 {
            inner: Some(original),
        };
        let descendant = self
            .ridge_descendant_target_v2(&mut parent, ledger, owner, now)
            .await?;
        let prepared = descendant
            .prepare_descendant_ridge_sources_v2(
                state,
                &mut parent,
                ledger,
                owner,
                &record.new_batches,
                now,
            )
            .await?;
        let candidate = descendant
            .load_descendant_readout_artifact_v3(
                prepared,
                parent,
                &record.pin,
                ledger,
                owner,
                &request,
                candidate_snapshot,
                candidate_payload,
                now,
            )
            .await?;
        Ok(RestoredSharedRidgeReadoutV3 {
            host: descendant,
            candidate,
        })
    }
}
