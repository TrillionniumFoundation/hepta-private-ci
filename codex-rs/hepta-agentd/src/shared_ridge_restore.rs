//! Versioned, bounded restart claims for the existing ridge owner path.
//!
//! A record preserves identity; it is never a Replay grant, a current registry
//! view, or a usable model. Callers supply already-authorized file handles and
//! independently configured owners. No path or trust configuration is decoded.

use std::fs::File;
use std::io::Read;
use std::io::Seek;
use std::io::SeekFrom;
use std::io::Write;

use codex_hepta_learning_artifacts::LearningArtifactOwnerService;
use codex_hepta_learning_artifacts::LearningArtifactPublishRequestV1;
use codex_hepta_learning_artifacts::SignedCurrentArtifactHeadV1;
use codex_hepta_learning_artifacts::WithdrawalBoundArtifactAdmissionV3;
use codex_hepta_learning_artifacts::validate_artifact_manifest_v2;
use codex_hepta_learning_ledger::LedgerWriter;
use codex_hepta_learning_ledger::verify_dataset_snapshot_receipt_v3;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::AgentdSharedReplayHostV1;
use crate::LoadedSharedRidgeModelV1;
use crate::SharedRidgeCellErrorV1;
use crate::SharedRidgeRestorePinV1;
use crate::decision_replay_binding_payload_v1;
use crate::shared_ridge_restore_codec::MAX_ITEMS;
use crate::shared_ridge_restore_codec::Reader;
use crate::shared_ridge_restore_codec::Wire;
use crate::shared_ridge_restore_codec::append;

/// V1 envelope, V2 artifact pin. Unknown versions are rejected, not migrated.
const HEADER: &[u8] = b"hepta.shared-ridge.restore\0\x01\x02";
pub const MAX_SHARED_RIDGE_RESTORE_BYTES_V1: usize = 32 * 1024 * 1024;
const MAX_PAYLOAD_BYTES: u64 = 64 * 1024 * 1024;

#[derive(Debug, thiserror::Error)]
pub enum SharedRidgeRestoreErrorV1 {
    #[error("restore I/O: {0}")]
    Io(#[from] std::io::Error),
    #[error("restore size or count exceeds the V1 bound")]
    Bounds,
    #[error("invalid restore claims: {0}")]
    Invalid(&'static str),
}

/// Untrusted expected metadata, with exact historical publication identity.
/// Successful decoding does not make the restored model currently usable.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct SharedRidgeRestoreRecordV1 {
    pub pin: SharedRidgeRestorePinV1,
    publication: PublicationMetadataV1,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub(super) struct PublicationMetadataV1 {
    pub(super) operation_id: StableId,
    pub(super) admission: WithdrawalBoundArtifactAdmissionV3,
    pub(super) signed_current_head: SignedCurrentArtifactHeadV1,
    pub(super) expected_registry_predecessor_head: Digest32,
    pub(super) now: u64,
    pub(super) payload_digest: Digest32,
    pub(super) payload_bytes: u64,
}

impl SharedRidgeRestoreRecordV1 {
    /// Restore the original request without submitting it. The historical
    /// request clock is preserved; the host supplies a separate current clock
    /// when loading. The same caller-opened file is rewound for owner readback.
    pub fn publication_request(
        &self,
        payload: &mut File,
    ) -> Result<LearningArtifactPublishRequestV1, SharedRidgeRestoreErrorV1> {
        let bytes = read_bounded_file(payload, self.publication.payload_bytes)?;
        if bytes.len() as u64 != self.publication.payload_bytes
            || Digest32::of_bytes(&bytes) != self.publication.payload_digest
        {
            return Err(SharedRidgeRestoreErrorV1::Invalid("payload identity"));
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

/// Encode complete claims, including all original request identity fields.
/// Payload bytes remain in the original owner file, outside this envelope.
pub fn encode_shared_ridge_restore_v1(
    pin: &SharedRidgeRestorePinV1,
    request: &LearningArtifactPublishRequestV1,
) -> Result<Vec<u8>, SharedRidgeRestoreErrorV1> {
    if request.payload.len() as u64 > MAX_PAYLOAD_BYTES {
        return Err(SharedRidgeRestoreErrorV1::Bounds);
    }
    let publication = PublicationMetadataV1 {
        operation_id: request.operation_id.clone(),
        admission: request.admission.clone(),
        signed_current_head: request.signed_current_head.clone(),
        expected_registry_predecessor_head: request.expected_registry_predecessor_head,
        now: request.now,
        payload_digest: Digest32::of_bytes(&request.payload),
        payload_bytes: request.payload.len() as u64,
    };
    encode_claims(pin, &publication)
}

pub fn decode_shared_ridge_restore_v1(
    bytes: &[u8],
) -> Result<SharedRidgeRestoreRecordV1, SharedRidgeRestoreErrorV1> {
    if bytes.len() > MAX_SHARED_RIDGE_RESTORE_BYTES_V1 {
        return Err(SharedRidgeRestoreErrorV1::Bounds);
    }
    let mut input = Reader::new(bytes);
    if input.take(HEADER.len())? != HEADER {
        return Err(SharedRidgeRestoreErrorV1::Invalid("schema version"));
    }
    let record = SharedRidgeRestoreRecordV1 {
        pin: Wire::get(&mut input)?,
        publication: Wire::get(&mut input)?,
    };
    if input.remaining() != 0 {
        return Err(SharedRidgeRestoreErrorV1::Invalid("trailing bytes"));
    }
    // Constructor-normalized row sources and identifiers must also have exactly
    // canonical bytes. This is structural validation, not signature validation.
    if encode_claims(&record.pin, &record.publication)? != bytes {
        return Err(SharedRidgeRestoreErrorV1::Invalid("noncanonical encoding"));
    }
    Ok(record)
}

/// Read a bounded regular file from offset zero; never open a decoded path.
pub fn read_shared_ridge_restore_v1(
    mut file: File,
) -> Result<SharedRidgeRestoreRecordV1, SharedRidgeRestoreErrorV1> {
    let bytes = read_bounded_file(&mut file, MAX_SHARED_RIDGE_RESTORE_BYTES_V1 as u64)?;
    decode_shared_ridge_restore_v1(&bytes)
}

/// Persist to a caller-owned, empty staged regular file and sync its bytes.
/// The host owns exclusive staging, atomic rename and directory durability.
pub fn write_shared_ridge_restore_v1(
    mut file: File,
    pin: &SharedRidgeRestorePinV1,
    request: &LearningArtifactPublishRequestV1,
) -> Result<(), SharedRidgeRestoreErrorV1> {
    let metadata = file.metadata()?;
    if !metadata.is_file() || metadata.len() != 0 {
        return Err(SharedRidgeRestoreErrorV1::Invalid(
            "empty staged file required",
        ));
    }
    let bytes = encode_shared_ridge_restore_v1(pin, request)?;
    file.seek(SeekFrom::Start(0))?;
    file.write_all(&bytes)?;
    file.sync_all()?;
    Ok(())
}

impl AgentdSharedReplayHostV1 {
    /// Read untrusted restart claims, restore exact historical request identity,
    /// then re-run the existing Memory/Ledger/artifact checks with host time.
    /// This path neither fits nor publishes. The envelope supplies no owner,
    /// current grant, trust roots, file path or authority configuration.
    #[allow(
        clippy::too_many_arguments,
        reason = "retain independent owners and caller-opened file handles"
    )]
    pub async fn load_ridge_from_restore_v1(
        &self,
        restore: File,
        ledger: &LedgerWriter,
        owner: &LearningArtifactOwnerService,
        snapshot: File,
        mut payload: File,
        now: u64,
    ) -> Result<LoadedSharedRidgeModelV1, SharedRidgeCellErrorV1> {
        let record = read_shared_ridge_restore_v1(restore)?;
        let request = record.publication_request(&mut payload)?;
        self.load_ridge(&record.pin, ledger, owner, &request, snapshot, payload, now)
            .await
    }
}

fn encode_claims(
    pin: &SharedRidgeRestorePinV1,
    publication: &PublicationMetadataV1,
) -> Result<Vec<u8>, SharedRidgeRestoreErrorV1> {
    validate_shape(pin, publication)?;
    let mut output = Vec::new();
    append(&mut output, HEADER)?;
    pin.put(&mut output)?;
    publication.put(&mut output)?;
    Ok(output)
}

fn read_bounded_file(file: &mut File, maximum: u64) -> Result<Vec<u8>, SharedRidgeRestoreErrorV1> {
    let metadata = file.metadata()?;
    if !metadata.is_file() || metadata.len() > maximum {
        return Err(SharedRidgeRestoreErrorV1::Bounds);
    }
    file.rewind()?;
    let capacity =
        usize::try_from(metadata.len()).map_err(|_| SharedRidgeRestoreErrorV1::Bounds)?;
    let mut bytes = Vec::with_capacity(capacity);
    file.take(maximum + 1).read_to_end(&mut bytes)?;
    if bytes.len() as u64 > maximum {
        return Err(SharedRidgeRestoreErrorV1::Bounds);
    }
    Ok(bytes)
}

fn validate_shape(
    pin: &SharedRidgeRestorePinV1,
    publication: &PublicationMetadataV1,
) -> Result<(), SharedRidgeRestoreErrorV1> {
    let invalid = SharedRidgeRestoreErrorV1::Invalid;
    if pin.relations.is_empty()
        || pin.relations.len() > MAX_ITEMS
        || pin.dataset.snapshot.source_record_digests.is_empty()
        || pin.dataset.snapshot.source_record_digests.len() > MAX_ITEMS
        || pin.artifact.numerical.update.trainable_parameters.len() > 1024
        || pin.definition.candidates.len() > 256
        || pin.definition.native.inhibition.len() > MAX_ITEMS
    {
        return Err(SharedRidgeRestoreErrorV1::Bounds);
    }
    pin.definition
        .semantic_digest()
        .map_err(|_| invalid("Cell definition"))?;
    // Validate the receipt at its declared authentication boundary only.
    // Real current validity and membership are always checked by the Ledger.
    verify_dataset_snapshot_receipt_v3(&pin.dataset, pin.dataset.producer.authenticated_at)
        .map_err(|_| invalid("dataset receipt"))?;
    for relation in &pin.relations {
        decision_replay_binding_payload_v1(&relation.binding)
            .map_err(|_| invalid("Decision relation shape"))?;
    }
    for validated in [
        &pin.artifact.numerical.parent_manifest,
        &publication.admission.validated_manifest,
    ] {
        let manifest = &validated.manifest;
        if manifest.source_dataset_digests.len() > 64
            || manifest.lineage_digests.len() > 1024
            || manifest.predecessor_ids.len() > 64
        {
            return Err(SharedRidgeRestoreErrorV1::Bounds);
        }
        if validate_artifact_manifest_v2(manifest.clone(), manifest.created_at)
            .map_err(|_| invalid("manifest"))?
            != *validated
        {
            return Err(invalid("manifest identity"));
        }
    }
    let manifest = &publication.admission.validated_manifest.manifest;
    if publication.payload_bytes == 0
        || publication.payload_bytes > MAX_PAYLOAD_BYTES
        || publication.payload_bytes != manifest.encoded_size_bytes
        || publication.payload_digest != manifest.bytes_digest
    {
        return Err(invalid("payload descriptor"));
    }
    Ok(())
}
