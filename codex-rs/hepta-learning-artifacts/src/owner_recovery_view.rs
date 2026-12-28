//! The existing exact checkpoint-chain reader, shared without a writer capability.
//! Writer entry points keep their original scan behavior; original read-only
//! consumers pass the original bounded directory-entry budget.
use super::ArtifactOwnerHostError;
use super::ArtifactOwnerPublicationCheckpointV1;
use super::ArtifactOwnerRecoveryV1;
use super::MAX_SMALL_RECORD_BYTES;
use super::decode_checkpoint;
use super::ordered_phases;
use super::phase_code;
use super::read_small_record;
use crate::ArtifactPublicationPhaseV1;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use std::collections::BTreeSet;
use std::fs;
use std::path::Path;
use std::path::PathBuf;

pub(super) fn checkpoint_path(
    root: &Path,
    operation_id: &StableId,
    phase: ArtifactPublicationPhaseV1,
) -> PathBuf {
    let operation_digest = Digest32::of_bytes(operation_id.as_str().as_bytes());
    root.join("transactions").join(format!(
        "{}-{}.checkpoint",
        operation_digest,
        phase_code(phase)
    ))
}

pub(super) fn read_publication_checkpoints(
    root: &Path,
    operation_id: &StableId,
) -> Result<Vec<ArtifactOwnerPublicationCheckpointV1>, ArtifactOwnerHostError> {
    let mut checkpoints = Vec::new();
    let mut missing_seen = false;
    let mut invariant: Option<(Digest32, Digest32, Digest32, Digest32, Digest32)> = None;
    for phase in ordered_phases() {
        let path = checkpoint_path(root, operation_id, phase);
        if phase == ArtifactPublicationPhaseV1::PayloadDurable
            && checkpoints.last().is_some_and(
                |checkpoint: &ArtifactOwnerPublicationCheckpointV1| checkpoint.revocation.is_some(),
            )
        {
            // Revocation has no payload phase. A physical record at this phase
            // is a conflict, not an ignored publication checkpoint.
            match fs::symlink_metadata(&path) {
                Err(error) if error.kind() == std::io::ErrorKind::NotFound => continue,
                Ok(_) => return Err(ArtifactOwnerHostError::CheckpointMismatch),
                Err(error) => return Err(error.into()),
            }
        }
        match fs::symlink_metadata(&path) {
            Err(error) if error.kind() == std::io::ErrorKind::NotFound => {
                missing_seen = true;
                continue;
            }
            Err(error) => return Err(error.into()),
            Ok(metadata) if metadata.file_type().is_symlink() || !metadata.is_file() => {
                return Err(ArtifactOwnerHostError::PathBoundary);
            }
            Ok(_) => {}
        }
        if missing_seen {
            return Err(ArtifactOwnerHostError::CheckpointGap);
        }
        let bytes = read_small_record(&path, MAX_SMALL_RECORD_BYTES)?;
        let checkpoint = decode_checkpoint(&bytes)?;
        if checkpoint.operation_id != *operation_id || checkpoint.phase != phase {
            return Err(ArtifactOwnerHostError::CheckpointMismatch);
        }
        let key = (
            checkpoint.intent_digest,
            checkpoint.admission_digest,
            checkpoint.withdrawal_scope_digest,
            checkpoint.withdrawal_head_digest,
            checkpoint.expected_registry_predecessor_head,
        );
        if invariant.is_some_and(|value| value != key) {
            return Err(ArtifactOwnerHostError::CheckpointMismatch);
        }
        invariant = Some(key);
        checkpoints.push(checkpoint);
    }
    Ok(checkpoints)
}

pub(super) fn recover_publication(
    root: &Path,
    operation_id: &StableId,
) -> Result<Option<ArtifactOwnerRecoveryV1>, ArtifactOwnerHostError> {
    let latest = read_publication_checkpoints(root, operation_id)?.pop();
    Ok(latest.map(|checkpoint| ArtifactOwnerRecoveryV1 {
        requires_exact_snapshot: checkpoint.phase != ArtifactPublicationPhaseV1::Acknowledged,
        checkpoint,
        authority: AuthorityPosture::DENY_ALL,
    }))
}

pub(super) fn recovery_required_operations(
    root: &Path,
    maximum_entries: usize,
) -> Result<Vec<ArtifactOwnerPublicationCheckpointV1>, ArtifactOwnerHostError> {
    let mut operation_ids = BTreeSet::new();
    for (index, entry) in fs::read_dir(root.join("transactions"))?
        .take(maximum_entries.saturating_add(/*rhs*/ 1))
        .enumerate()
    {
        if index >= maximum_entries {
            return Err(ArtifactOwnerHostError::Capacity);
        }
        let entry = entry?;
        let path = entry.path();
        let metadata = fs::symlink_metadata(&path)?;
        if metadata.file_type().is_symlink() || !metadata.is_file() {
            return Err(ArtifactOwnerHostError::CheckpointMismatch);
        }
        if path.extension().and_then(|value| value.to_str()) != Some("checkpoint") {
            continue;
        }
        let checkpoint = decode_checkpoint(&read_small_record(&path, MAX_SMALL_RECORD_BYTES)?)?;
        if path != checkpoint_path(root, &checkpoint.operation_id, checkpoint.phase) {
            return Err(ArtifactOwnerHostError::CheckpointMismatch);
        }
        operation_ids.insert(checkpoint.operation_id);
    }
    // Startup and explicit recovery must agree on the latest valid phase.
    let mut pending = Vec::new();
    for operation_id in operation_ids {
        let recovery = recover_publication(root, &operation_id)?
            .ok_or(ArtifactOwnerHostError::CheckpointMissing)?;
        if recovery.checkpoint.phase != ArtifactPublicationPhaseV1::Acknowledged {
            pending.push(recovery.checkpoint);
        }
    }
    Ok(pending)
}
