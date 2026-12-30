//! Immutable full V2 bodies under the existing owner root and publication fence.
//! The authenticated CURRENT registry binds each body through its support digest,
//! exact compatibility projection, publication event and original checkpoint.
//! An absent legacy body is an explicit refusal, never a reconstructed claim.
//! Trusted parent-directory stability remains the host's obligation.

use std::fs;
use std::fs::File;
use std::fs::OpenOptions;
use std::fs::TryLockError;
use std::io::Read;
use std::io::Write;
#[cfg(unix)]
use std::os::unix::fs::MetadataExt;
#[cfg(unix)]
use std::os::unix::fs::OpenOptionsExt;
use std::path::Path;
use std::path::PathBuf;

use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::ArtifactEvent;
use crate::ArtifactManifest;
use crate::ArtifactPublicationPhaseV1;
use crate::ArtifactPublicationTransactionSnapshotV1;
use crate::ArtifactPublicationTransactionV1;
use crate::ValidatedArtifactManifestV2;
use crate::VerifiedCurrentRegistryViewV1;
use crate::storage::resolve_beneath_trusted_root;

use super::ArtifactOwnerHostError;
use super::LearningArtifactOwnerHost;
use super::checkpoint_from_snapshot;
use super::manifest_codec;
use super::manifest_codec::MAX_MANIFEST_RECORD_BYTES;
use super::open_owner_file;
use super::sync_owner_directory;
use super::sync_recovered_owner_file;
use super::verify_owner_file;

pub(super) fn compatibility_manifest(validated: &ValidatedArtifactManifestV2) -> ArtifactManifest {
    let manifest = &validated.manifest;
    ArtifactManifest {
        artifact_id: manifest.artifact_id.clone(),
        kind: manifest.kind,
        generation: manifest.generation,
        predecessor_id: if manifest.predecessor_ids.len() == 1 {
            manifest.predecessor_ids.first().cloned()
        } else {
            None
        },
        content_digest: manifest.bytes_digest,
        objective_digest: manifest.objective_class_digest,
        support_digest: validated.manifest_digest,
        producer_id: manifest.producer_id.clone(),
        compatibility_digest: manifest.compatibility_digest,
        encoded_size_bytes: manifest.encoded_size_bytes,
    }
}

impl LearningArtifactOwnerHost {
    pub(super) fn retain_manifest_record(
        &self,
        transaction: &ArtifactPublicationTransactionV1,
    ) -> Result<(), ArtifactOwnerHostError> {
        let bytes = manifest_codec::encode(transaction)?;
        let digest = transaction
            .intent()
            .admission
            .validated_manifest
            .manifest_digest;
        let path = self.manifest_record_path(digest)?;
        let mut options = OpenOptions::new();
        options.read(true).write(true).create_new(true);
        #[cfg(unix)]
        options.mode(0o600);
        match options.open(&path) {
            Ok(mut file) => {
                verify_owner_file(&file, &path)?;
                file.write_all(&bytes)
                    .and_then(|()| file.sync_all())
                    .map_err(|_| ArtifactOwnerHostError::Indeterminate)?;
                verify_owner_file(&file, &path)?;
            }
            Err(error) if error.kind() == std::io::ErrorKind::AlreadyExists => {
                let (file, existing) = read_manifest_file(&path)?;
                if existing != bytes {
                    return Err(ArtifactOwnerHostError::IdentityConflict);
                }
                sync_recovered_owner_file(&file)?;
            }
            Err(error) => return Err(error.into()),
        }
        if self.manifest_record_path(digest)? != path {
            return Err(ArtifactOwnerHostError::PathBoundary);
        }
        sync_owner_directory(path.parent().ok_or(ArtifactOwnerHostError::PathBoundary)?)
    }

    /// Internal readback only. The caller must hold/revalidate this owner's
    /// opaque CURRENT view and apply current target withdrawal/DAG eligibility.
    /// The index comes from this same view's records; it is only a lookup hint.
    /// Exact Register identity, predecessor and original ACK remain mandatory.
    pub(crate) fn read_current_manifest_record(
        &self,
        current: &VerifiedCurrentRegistryViewV1,
        artifact_id: &StableId,
        registration_index: usize,
    ) -> Result<ArtifactPublicationTransactionSnapshotV1, ArtifactOwnerHostError> {
        if current.trust_digest() != self.verifier.trust_digest()
            || current.signed_head().withdrawal_scope_digest
                != self.verifier.trust.withdrawal_scope_digest
        {
            return Err(ArtifactOwnerHostError::CurrentHeadContext);
        }
        let projected = current
            .registry()
            .manifest(artifact_id)
            .ok_or(ArtifactOwnerHostError::ManifestRecordMissing)?;
        let path = self.manifest_record_path(projected.support_digest)?;
        let (_, bytes) = read_manifest_file(&path)?;
        let prepared = manifest_codec::decode(&bytes)?;
        if self.manifest_record_path(projected.support_digest)? != path
            || compatibility_manifest(&prepared.intent.admission.validated_manifest) != *projected
            || prepared.intent.admission.withdrawal_scope_digest
                != self.verifier.trust.withdrawal_scope_digest
        {
            return Err(ArtifactOwnerHostError::ManifestRecordMismatch);
        }
        let event_id = StableId::new(format!(
            "artifact-publication:{}",
            prepared.intent.intent_digest,
        ))
        .map_err(|_| ArtifactOwnerHostError::ManifestRecordMismatch)?;
        let record = current
            .registry()
            .records()
            .get(registration_index)
            .filter(|record| {
                matches!(&record.event, ArtifactEvent::Register { event_id: actual, manifest }
                if actual == &event_id && manifest == projected)
            })
            .ok_or(ArtifactOwnerHostError::ManifestRecordMismatch)?;
        if record.predecessor_chain_digest != prepared.intent.expected_registry_predecessor_head {
            return Err(ArtifactOwnerHostError::ManifestRecordMismatch);
        }
        let checkpoint = self
            .recover_publication(&prepared.intent.operation_id)?
            .ok_or(ArtifactOwnerHostError::CheckpointMissing)?
            .checkpoint;
        if checkpoint.phase != ArtifactPublicationPhaseV1::Acknowledged {
            return Err(ArtifactOwnerHostError::CheckpointMismatch);
        }
        let completed = ArtifactPublicationTransactionSnapshotV1 {
            intent: prepared.intent.clone(),
            phase: checkpoint.phase,
            registry_receipt: checkpoint.registry_receipt,
            witness_receipt: checkpoint.witness_receipt,
            acknowledged_at: checkpoint.acknowledged_at,
            state_digest: checkpoint.state_digest,
        };
        ArtifactPublicationTransactionV1::from_snapshot(completed.clone())?;
        if checkpoint_from_snapshot(&completed, checkpoint.original_writer_lease_digest)
            != checkpoint
        {
            return Err(ArtifactOwnerHostError::CheckpointMismatch);
        }
        let receipt = completed
            .registry_receipt
            .ok_or(ArtifactOwnerHostError::CheckpointMismatch)?;
        if receipt.head_digest != record.chain_digest
            || receipt.records as u64 != record.sequence.get()
            || receipt.binding != current.receipt().binding
        {
            return Err(ArtifactOwnerHostError::ManifestRecordMismatch);
        }
        Ok(prepared)
    }

    fn manifest_record_path(&self, digest: Digest32) -> Result<PathBuf, ArtifactOwnerHostError> {
        let relative = PathBuf::from("manifests").join(format!("{digest}.manifest-v2"));
        Ok(resolve_beneath_trusted_root(&self.root, relative)?)
    }
}

fn read_manifest_file(path: &Path) -> Result<(File, Vec<u8>), ArtifactOwnerHostError> {
    let mut file = match open_owner_file(path) {
        Err(ArtifactOwnerHostError::Io(std::io::ErrorKind::NotFound)) => {
            return Err(ArtifactOwnerHostError::ManifestRecordMissing);
        }
        result => result?,
    };
    match file.try_lock_shared() {
        Ok(()) => {}
        Err(TryLockError::WouldBlock) => return Err(ArtifactOwnerHostError::WriterFenceBusy),
        Err(TryLockError::Error(error)) => return Err(error.into()),
    }
    let before = file.metadata()?;
    if before.len() > MAX_MANIFEST_RECORD_BYTES as u64 {
        return Err(ArtifactOwnerHostError::Capacity);
    }
    let mut bytes = Vec::with_capacity(before.len() as usize);
    (&mut file)
        .take(MAX_MANIFEST_RECORD_BYTES as u64 + 1)
        .read_to_end(&mut bytes)?;
    let after = file.metadata()?;
    verify_owner_file(&file, path)?;
    if bytes.len() as u64 != before.len() || !unchanged_metadata(&before, &after) {
        return Err(ArtifactOwnerHostError::ManifestRecordMismatch);
    }
    if bytes.len() > MAX_MANIFEST_RECORD_BYTES {
        return Err(ArtifactOwnerHostError::Capacity);
    }
    file.unlock()?;
    Ok((file, bytes))
}

fn unchanged_metadata(before: &fs::Metadata, after: &fs::Metadata) -> bool {
    if before.len() != after.len() || before.modified().ok() != after.modified().ok() {
        return false;
    }
    #[cfg(unix)]
    if (
        before.dev(),
        before.ino(),
        before.mtime(),
        before.mtime_nsec(),
        before.ctime(),
        before.ctime_nsec(),
    ) != (
        after.dev(),
        after.ino(),
        after.mtime(),
        after.mtime_nsec(),
        after.ctime(),
        after.ctime_nsec(),
    ) {
        return false;
    }
    true
}
