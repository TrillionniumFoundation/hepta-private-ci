//! One bounded, mutually exclusive namespace for all operation dispositions.

use super::*;

const TERMINAL_EXTENSIONS: [&str; 3] = ["retired", "current-closed", "current-withdrawn"];

impl LearningArtifactOwnerHost {
    /// Reconcile every retained terminal record under the lifetime writer
    /// fence before deciding which publications still need recovery. Shared
    /// by service reopen and dataset revocation: terminal history is not an
    /// ACK, and a visible file alone is not a durability acknowledgement.
    pub(crate) fn reconcile_publication_dispositions(
        &mut self,
        pending: Vec<ArtifactOwnerPublicationCheckpointV1>,
        withdrawals: &DatasetWithdrawalRegistry,
        storage_binding: Digest32,
        now: u64,
    ) -> Result<Vec<ArtifactOwnerPublicationCheckpointV1>, ArtifactOwnerHostError> {
        let pending =
            self.reconcile_retired_operations(pending, withdrawals, storage_binding, now)?;
        let pending =
            self.reconcile_current_closures(pending, withdrawals, storage_binding, now)?;
        self.reconcile_withdrawn_current_closures(pending, withdrawals, storage_binding, now)
    }

    pub(crate) fn validate_terminal_inventory(&self) -> Result<usize, ArtifactOwnerHostError> {
        let mut operations = std::collections::BTreeSet::new();
        for entry in fs::read_dir(self.root.join("transactions"))? {
            let entry = entry?;
            let path = entry.path();
            let Some(extension) = path.extension().and_then(|value| value.to_str()) else {
                continue;
            };
            if !TERMINAL_EXTENSIONS.contains(&extension) {
                continue;
            }
            let stem = path
                .file_stem()
                .and_then(|value| value.to_str())
                .ok_or(ArtifactOwnerHostError::CurrentClosureMismatch)?;
            let operation_digest = parse_digest(stem)?;
            if operation_digest.to_string() != stem || !operations.insert(operation_digest) {
                return Err(ArtifactOwnerHostError::CurrentClosureMismatch);
            }
            if operations.len() > MAX_HEAD_RECORDS {
                return Err(ArtifactOwnerHostError::Capacity);
            }
        }
        Ok(operations.len())
    }

    pub(crate) fn require_terminal_record_capacity(&self) -> Result<(), ArtifactOwnerHostError> {
        if self.validate_terminal_inventory()? >= MAX_HEAD_RECORDS {
            return Err(ArtifactOwnerHostError::Capacity);
        }
        Ok(())
    }

    pub(crate) fn require_exclusive_terminal(
        &self,
        operation: &StableId,
        own_extension: &str,
    ) -> Result<(), ArtifactOwnerHostError> {
        if !TERMINAL_EXTENSIONS.contains(&own_extension) {
            return Err(ArtifactOwnerHostError::InternalInvariant);
        }
        let digest = Digest32::of_bytes(operation.as_str().as_bytes());
        for extension in TERMINAL_EXTENSIONS {
            if extension == own_extension {
                continue;
            }
            let path = self
                .root
                .join("transactions")
                .join(format!("{digest}.{extension}"));
            match fs::symlink_metadata(path) {
                Ok(_) => return Err(ArtifactOwnerHostError::CurrentClosureMismatch),
                Err(error) if error.kind() == std::io::ErrorKind::NotFound => {}
                Err(error) => return Err(error.into()),
            }
        }
        Ok(())
    }
}
