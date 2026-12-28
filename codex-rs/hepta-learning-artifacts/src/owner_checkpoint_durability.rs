//! Original observation and acknowledgement durability under the retained writer.
use super::*;

#[cfg(any(target_os = "linux", target_os = "macos"))]
pub(super) fn bounded_entries(
    path: &Path,
    maximum: usize,
) -> Result<Vec<fs::DirEntry>, ArtifactOwnerHostError> {
    let mut result = Vec::new();
    for entry in fs::read_dir(path)? {
        if result.len() >= maximum {
            return Err(ArtifactOwnerHostError::Capacity);
        }
        result.push(entry?);
    }
    Ok(result)
}

#[cfg(any(target_os = "linux", target_os = "macos"))]
pub(super) fn read_checkpoint_entries(
    root: &Path,
) -> Result<Vec<ArtifactOwnerPublicationCheckpointV1>, ArtifactOwnerHostError> {
    let mut result = Vec::new();
    for entry in bounded_entries(&root.join("transactions"), MAX_HEAD_RECORDS * 5)? {
        if entry.path().extension().and_then(|ext| ext.to_str()) != Some("checkpoint") {
            return Err(ArtifactOwnerHostError::CheckpointMismatch);
        }
        let checkpoint =
            decode_checkpoint(&read_small_record(&entry.path(), MAX_SMALL_RECORD_BYTES)?)?;
        let digest = Digest32::of_bytes(checkpoint.operation_id.as_str().as_bytes());
        let expected = root.join("transactions").join(format!(
            "{}-{}.checkpoint",
            digest,
            phase_code(checkpoint.phase)
        ));
        if entry.path() != expected {
            return Err(ArtifactOwnerHostError::CheckpointMismatch);
        }
        result.push(checkpoint);
    }
    Ok(result)
}

impl LearningArtifactOwnerHost {
    pub(crate) fn acquire_current_observation_exclusive(
        &self,
    ) -> Result<File, ArtifactOwnerHostError> {
        owner_observation::acquire_exclusive(&self.root, &self.observation_fence)
    }

    pub(crate) fn reconcile_acknowledged_publication(
        &self,
        checkpoint: &ArtifactOwnerPublicationCheckpointV1,
    ) -> Result<(), ArtifactOwnerHostError> {
        if checkpoint.phase != ArtifactPublicationPhaseV1::Acknowledged {
            return Err(ArtifactOwnerHostError::CheckpointMismatch);
        }
        // A retained receipt is not a writer continuation. Recover the actual
        // complete chain (including provenance when required), then reopen the
        // ACK without create or write access. Missing records must stay missing.
        let recovered = self
            .recover_publication(&checkpoint.operation_id)?
            .ok_or(ArtifactOwnerHostError::CheckpointMissing)?;
        if &recovered.checkpoint != checkpoint {
            return Err(ArtifactOwnerHostError::CheckpointMismatch);
        }
        let path = self.checkpoint_path(&checkpoint.operation_id, checkpoint.phase);
        if path.canonicalize()? != path {
            return Err(ArtifactOwnerHostError::PathBoundary);
        }
        let (file, bytes) = open_small_record(&path, MAX_SMALL_RECORD_BYTES)?;
        if bytes != encode_checkpoint(checkpoint) {
            return Err(ArtifactOwnerHostError::CheckpointMismatch);
        }
        #[cfg(test)]
        if self
            .acknowledgement_sync_fault
            .swap(/*val*/ false, std::sync::atomic::Ordering::Relaxed)
        {
            return Err(ArtifactOwnerHostError::Indeterminate);
        }
        sync_recovered_owner_file(&file, &path)?;
        sync_owner_directory(path.parent().ok_or(ArtifactOwnerHostError::PathBoundary)?)?;
        verify_owner_file(&file, &path)
    }

    pub(crate) fn reconcile_readable_acknowledgements(&self) -> Result<(), ArtifactOwnerHostError> {
        // Preserve the current writer's unbounded scan and treatment of unrelated
        // regular files. The explicit original reader keeps its bounded profile.
        for entry in fs::read_dir(self.root.join("transactions"))? {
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
            if path != self.checkpoint_path(&checkpoint.operation_id, checkpoint.phase) {
                return Err(ArtifactOwnerHostError::CheckpointMismatch);
            }
            if checkpoint.phase == ArtifactPublicationPhaseV1::Acknowledged {
                self.reconcile_acknowledged_publication(&checkpoint)?;
            }
        }
        Ok(())
    }

    pub(super) fn persist_publication_checkpoint(
        &self,
        checkpoint: &ArtifactOwnerPublicationCheckpointV1,
    ) -> Result<(), ArtifactOwnerHostError> {
        let bytes = encode_checkpoint(checkpoint);
        #[cfg(test)]
        if checkpoint.phase == ArtifactPublicationPhaseV1::WitnessDurable
            && self
                .witness_checkpoint_obstruction
                .swap(/*val*/ false, std::sync::atomic::Ordering::Relaxed)
        {
            // Place the real filesystem obstruction only at the checkpoint
            // write, after witness publication and exact CURRENT readback.
            fs::create_dir(self.checkpoint_path(&checkpoint.operation_id, checkpoint.phase))?;
        }
        #[cfg(test)]
        if checkpoint.revocation.is_some() {
            let mut fault = self
                .revocation_checkpoint_sync_fault
                .lock()
                .map_err(|_| ArtifactOwnerHostError::InternalInvariant)?;
            if fault.as_ref() == Some(&checkpoint.phase) {
                *fault = None;
                return write_create_only_or_exact_with_sync(
                    &self.checkpoint_path(&checkpoint.operation_id, checkpoint.phase),
                    &bytes,
                    |_| {
                        Err(std::io::Error::other(
                            "injected revocation checkpoint sync failure",
                        ))
                    },
                );
            }
        }
        #[cfg(test)]
        if checkpoint.phase == ArtifactPublicationPhaseV1::Acknowledged
            && self
                .acknowledgement_sync_fault
                .swap(/*val*/ false, std::sync::atomic::Ordering::Relaxed)
        {
            return write_create_only_or_exact_with_sync(
                &self.checkpoint_path(&checkpoint.operation_id, checkpoint.phase),
                &bytes,
                |_| {
                    Err(std::io::Error::other(
                        "injected acknowledgement sync failure",
                    ))
                },
            );
        }
        write_create_only_or_exact(
            &self.checkpoint_path(&checkpoint.operation_id, checkpoint.phase),
            &bytes,
        )
    }
}

#[cfg(test)]
fn write_create_only_or_exact_with_sync(
    path: &Path,
    bytes: &[u8],
    sync: impl FnOnce(&File) -> std::io::Result<()>,
) -> Result<(), ArtifactOwnerHostError> {
    let mut options = OpenOptions::new();
    options
        .read(/*read*/ true)
        .write(/*write*/ true)
        .create_new(/*create_new*/ true);
    #[cfg(unix)]
    options.mode(/*mode*/ 0o600);
    match options.open(path) {
        Ok(mut file) => {
            file.write_all(bytes)
                .and_then(|()| sync(&file))
                .map_err(|_| ArtifactOwnerHostError::Indeterminate)?;
        }
        Err(error) if error.kind() == std::io::ErrorKind::AlreadyExists => {
            let (file, existing) = open_small_record(path, MAX_SMALL_RECORD_BYTES)?;
            if existing != bytes {
                return Err(ArtifactOwnerHostError::IdentityConflict);
            }
            sync(&file).map_err(|_| ArtifactOwnerHostError::Indeterminate)?;
        }
        Err(error) => return Err(error.into()),
    }
    let parent = path.parent().ok_or(ArtifactOwnerHostError::PathBoundary)?;
    sync_owner_directory(parent)
}

#[cfg(test)]
#[path = "owner_acknowledgement_readback_tests.rs"]
mod tests;
