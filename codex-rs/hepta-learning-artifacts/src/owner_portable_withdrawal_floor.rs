//! Original non-Unix complete-profile withdrawal floor.
//!
//! Unix retains the current per-record directory. Neither profile authenticates
//! a frontier or detects whole-store rollback.
use super::ArtifactOwnerHostError;
use super::read_small_record;
use super::sync_owner_directory;
use crate::DatasetWithdrawalRegistry;
use crate::MAX_DURABLE_ARTIFACT_RECORDS;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use std::io::ErrorKind;
use std::io::Write;
use std::path::Path;
use std::path::PathBuf;

pub(crate) struct PortableWithdrawalFloorV1 {
    writer: PathBuf,
    registry_id: Digest32,
    scope: Digest32,
    binding: Digest32,
}

impl PortableWithdrawalFloorV1 {
    pub(crate) fn new(
        root: &Path,
        registry_id: &StableId,
        scope: Digest32,
        binding: Digest32,
    ) -> Self {
        Self {
            writer: root.join("writer"),
            registry_id: Digest32::of_bytes(registry_id.as_str().as_bytes()),
            scope,
            binding,
        }
    }

    fn record(&self, count: usize, head: Digest32) -> String {
        format!(
            "HEPTA-WITHDRAWAL-FLOOR-V1\n{}\n{}\n{}\n{count}\n{head}\n",
            self.registry_id, self.scope, self.binding,
        )
    }

    pub(crate) fn validate(
        &self,
        registry: &DatasetWithdrawalRegistry,
    ) -> Result<(), ArtifactOwnerHostError> {
        let snapshot = registry.snapshot();
        let scope = snapshot
            .scope()
            .ok_or(ArtifactOwnerHostError::WithdrawalFloorConflict)?;
        let records = snapshot.records();
        if scope.digest() != self.scope
            || self.binding.is_zero()
            || records.len() > MAX_DURABLE_ARTIFACT_RECORDS
        {
            return Err(ArtifactOwnerHostError::WithdrawalFloorConflict);
        }
        let metadata = std::fs::symlink_metadata(&self.writer)?;
        if metadata.file_type().is_symlink() || !metadata.is_dir() {
            return Err(ArtifactOwnerHostError::PathBoundary);
        }
        let path = self.writer.join("withdrawal-floor-v1");
        match read_small_record(&path, /*limit*/ 512) {
            Ok(prior) => {
                let count = std::str::from_utf8(&prior)
                    .ok()
                    .and_then(|text| text.lines().nth(4))
                    .and_then(|count| count.parse::<usize>().ok())
                    .ok_or(ArtifactOwnerHostError::WithdrawalFloorConflict)?;
                let prefix = if count == 0 {
                    DatasetWithdrawalRegistry::new_scoped(scope.clone()).head_digest()
                } else {
                    records
                        .get(count - 1)
                        .ok_or(ArtifactOwnerHostError::WithdrawalFloorConflict)?
                        .chain_digest
                };
                if prior != self.record(count, prefix).as_bytes() {
                    return Err(ArtifactOwnerHostError::WithdrawalFloorConflict);
                }
            }
            Err(ArtifactOwnerHostError::Io(ErrorKind::NotFound)) => {}
            Err(error) => return Err(error),
        }
        Ok(())
    }

    pub(crate) fn require_complete(
        &self,
        registry: &DatasetWithdrawalRegistry,
    ) -> Result<(), ArtifactOwnerHostError> {
        self.validate(registry)?;
        let bytes =
            read_small_record(&self.writer.join("withdrawal-floor-v1"), /*limit*/ 512)?;
        if bytes
            != self
                .record(registry.snapshot().records().len(), registry.head_digest())
                .as_bytes()
        {
            return Err(ArtifactOwnerHostError::WithdrawalFloorConflict);
        }
        Ok(())
    }

    pub(crate) fn persist(
        &self,
        registry: &DatasetWithdrawalRegistry,
    ) -> Result<(), ArtifactOwnerHostError> {
        self.validate(registry)?;
        let path = self.writer.join("withdrawal-floor-v1");
        let bytes = self.record(registry.snapshot().records().len(), registry.head_digest());
        let mut staged = tempfile::NamedTempFile::new_in(&self.writer)?;
        staged.write_all(bytes.as_bytes())?;
        staged
            .as_file()
            .sync_all()
            .map_err(|_| ArtifactOwnerHostError::Indeterminate)?;
        let staged = staged.into_temp_path();
        #[cfg(windows)]
        codex_utils_path::replace_synced_file(&staged, &path)
            .map_err(|_| ArtifactOwnerHostError::Indeterminate)?;
        #[cfg(not(windows))]
        std::fs::rename(&staged, &path).map_err(|_| ArtifactOwnerHostError::Indeterminate)?;
        sync_owner_directory(&self.writer)
    }
}
