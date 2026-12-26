//! Original phase-chain validation and actual ACK durability reconciliation.
//! Pending and terminal records never become acknowledgements by being readable.

use super::*;

pub(super) fn checkpoint_entries(
    root: &Path,
) -> Result<Vec<ArtifactOwnerPublicationCheckpointV1>, ArtifactOwnerHostError> {
    // Count every directory entry before interpreting it, including unknown
    // names and modern auxiliary records. Preserve the original bounded scan.
    let entries = fs::read_dir(root.join("transactions"))?
        .take(MAX_HEAD_RECORDS * 5 + 1)
        .collect::<Result<Vec<_>, _>>()?;
    if entries.len() > MAX_HEAD_RECORDS * 5 {
        return Err(ArtifactOwnerHostError::Capacity);
    }
    let mut checkpoints = Vec::new();
    for entry in entries {
        let path = entry.path();
        let metadata = fs::symlink_metadata(&path)?;
        if metadata.file_type().is_symlink() || !metadata.is_file() {
            return Err(ArtifactOwnerHostError::CheckpointMismatch);
        }
        let extension = path.extension().and_then(|value| value.to_str());
        if matches!(
            extension,
            Some(
                "pft-contract-v1" | "retired" | "current-closed" | "current-withdrawn" | "retiring"
            )
        ) {
            // These current producers have their own complete validation. This
            // inventory recognizes their canonical namespace, never their authority.
            let stem = path
                .file_stem()
                .and_then(|value| value.to_str())
                .ok_or(ArtifactOwnerHostError::CheckpointMismatch)?;
            if parse_digest(stem)?.to_string() != stem {
                return Err(ArtifactOwnerHostError::CheckpointMismatch);
            }
            continue;
        }
        if extension != Some("checkpoint") {
            return Err(ArtifactOwnerHostError::CheckpointMismatch);
        }
        let checkpoint = decode_checkpoint(&read_small_record(&path, MAX_SMALL_RECORD_BYTES)?)?;
        if path != checkpoint_path(root, &checkpoint.operation_id, checkpoint.phase) {
            return Err(ArtifactOwnerHostError::CheckpointMismatch);
        }
        checkpoints.push(checkpoint);
    }
    Ok(checkpoints)
}

pub(super) fn checkpoint_operations(
    root: &Path,
) -> Result<BTreeSet<StableId>, ArtifactOwnerHostError> {
    let operations: BTreeSet<_> = checkpoint_entries(root)?
        .into_iter()
        .map(|checkpoint| checkpoint.operation_id)
        .collect();
    if operations.len() > MAX_HEAD_RECORDS {
        return Err(ArtifactOwnerHostError::Capacity);
    }
    Ok(operations)
}

pub(super) fn checkpoint_path(
    root: &Path,
    operation: &StableId,
    phase: ArtifactPublicationPhaseV1,
) -> PathBuf {
    let digest = Digest32::of_bytes(operation.as_str().as_bytes());
    root.join("transactions")
        .join(format!("{}-{}.checkpoint", digest, phase_code(phase)))
}

pub(super) fn sync_acknowledgement(
    root: &Path,
    checkpoint: &ArtifactOwnerPublicationCheckpointV1,
) -> Result<(), ArtifactOwnerHostError> {
    if checkpoint.phase != ArtifactPublicationPhaseV1::Acknowledged {
        return Err(ArtifactOwnerHostError::CheckpointMismatch);
    }
    let path = checkpoint_path(root, &checkpoint.operation_id, checkpoint.phase);
    if path.canonicalize()? != path {
        return Err(ArtifactOwnerHostError::PathBoundary);
    }
    let (file, bytes) = open_small_record(&path, MAX_SMALL_RECORD_BYTES)?;
    if bytes != encode_checkpoint(checkpoint) {
        return Err(ArtifactOwnerHostError::CheckpointMismatch);
    }
    sync_recovered_owner_file(&file, &path)?;
    sync_owner_directory(path.parent().ok_or(ArtifactOwnerHostError::PathBoundary)?)?;
    verify_owner_file(&file, &path)?;
    Ok(())
}

impl ArtifactOwnerStoreReader<'_> {
    pub(super) fn recover_publication(
        &self,
        operation_id: &StableId,
    ) -> Result<Option<ArtifactOwnerRecoveryV1>, ArtifactOwnerHostError> {
        let mut latest: Option<ArtifactOwnerPublicationCheckpointV1> = None;
        let mut missing_seen = false;
        let mut invariant: Option<(Digest32, Digest32, Digest32, Digest32, Digest32)> = None;
        for phase in ordered_phases() {
            let path = self.checkpoint_path(operation_id, phase);
            let bytes = match read_small_record(&path, MAX_SMALL_RECORD_BYTES) {
                Ok(bytes) => bytes,
                Err(ArtifactOwnerHostError::Io(std::io::ErrorKind::NotFound)) => {
                    // Only the explicit denial domain omits a payload phase.
                    if phase == ArtifactPublicationPhaseV1::PayloadDurable
                        && latest
                            .as_ref()
                            .is_some_and(|prior| prior.revocation.is_some())
                    {
                        continue;
                    }
                    missing_seen = true;
                    continue;
                }
                Err(error) => return Err(error),
            };
            if missing_seen {
                return Err(ArtifactOwnerHostError::CheckpointGap);
            }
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
            revocation::validate_transition(&checkpoint, latest.as_ref())?;
            latest = Some(checkpoint);
        }
        if let Some(checkpoint) = latest.as_ref()
            && checkpoint.revocation.is_some()
        {
            revocation::validate_durable_binding(self, checkpoint)?;
        }
        Ok(latest.map(|checkpoint| ArtifactOwnerRecoveryV1 {
            requires_exact_snapshot: checkpoint.phase != ArtifactPublicationPhaseV1::Acknowledged,
            checkpoint,
            authority: AuthorityPosture::DENY_ALL,
        }))
    }

    pub(super) fn checkpoint_path(
        &self,
        operation: &StableId,
        phase: ArtifactPublicationPhaseV1,
    ) -> PathBuf {
        checkpoint_path(self.root, operation, phase)
    }
}

impl LearningArtifactOwnerHost {
    pub(crate) fn reconcile_acknowledged_publication(
        &self,
        checkpoint: &ArtifactOwnerPublicationCheckpointV1,
    ) -> Result<(), ArtifactOwnerHostError> {
        let recovered = self
            .recover_publication(&checkpoint.operation_id)?
            .ok_or(ArtifactOwnerHostError::CheckpointMissing)?;
        if &recovered.checkpoint != checkpoint {
            return Err(ArtifactOwnerHostError::CheckpointMismatch);
        }
        #[cfg(test)]
        if self
            .acknowledgement_sync_fault
            .swap(/*val*/ false, std::sync::atomic::Ordering::Relaxed)
        {
            return Err(ArtifactOwnerHostError::Indeterminate);
        }
        sync_acknowledgement(&self.root, checkpoint)
    }

    pub(crate) fn reconcile_readable_acknowledgements(&self) -> Result<(), ArtifactOwnerHostError> {
        for operation in checkpoint_operations(&self.root)? {
            // Keep the current complete-provenance recovery path when enabled.
            let recovered = self
                .recover_publication(&operation)?
                .ok_or(ArtifactOwnerHostError::CheckpointMissing)?;
            if recovered.checkpoint.phase == ArtifactPublicationPhaseV1::Acknowledged {
                self.reconcile_acknowledged_publication(&recovered.checkpoint)?;
            }
        }
        for checkpoint in revocation_records::latest(&self.root)? {
            if checkpoint.phase == revocation_records::Phase::Acknowledged {
                revocation_records::validate_durable_binding(&self.store_reader(), &checkpoint)?;
                revocation_records::sync_acknowledgement(&self.root, &checkpoint)?;
            }
        }
        Ok(())
    }
}
