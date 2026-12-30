//! Durable admission stop under the existing artifact owner writer fence.

use std::io::ErrorKind;
use std::path::Path;

use codex_hepta_types::Digest32;

use super::ArtifactOwnerHostError;
use super::LearningArtifactOwnerHost;
use super::read_small_record;
#[cfg(unix)]
use super::sync_owner_directory;
#[cfg(unix)]
use super::write_create_only_or_exact;
use crate::storage::resolve_beneath_trusted_root;

const DRAIN_RECORD: &str = "writer/DRAIN.v1";
const MAX_DRAIN_RECORD_BYTES: usize = 4096;

#[cfg(test)]
#[path = "owner_drain_control_tests.rs"]
mod tests;

impl LearningArtifactOwnerHost {
    fn durable_drain_record(&self, storage_binding: Digest32) -> String {
        let registry = &self.verifier.trust.registry_id;
        let scope = self.verifier.trust.withdrawal_scope_digest;
        format!("HEPTA-ARTIFACT-DRAIN-V1\n{registry}\n{scope}\n{storage_binding}\n")
    }

    pub(crate) fn has_durable_drain(
        &self,
        storage_binding: Digest32,
    ) -> Result<bool, ArtifactOwnerHostError> {
        let path = resolve_beneath_trusted_root(&self.root, Path::new(DRAIN_RECORD))?;
        match read_small_record(&path, MAX_DRAIN_RECORD_BYTES) {
            Ok(record) if record == self.durable_drain_record(storage_binding).as_bytes() => {
                Ok(true)
            }
            Ok(_) => Err(ArtifactOwnerHostError::IdentityConflict),
            Err(ArtifactOwnerHostError::Io(ErrorKind::NotFound)) => Ok(false),
            Err(error) => Err(error),
        }
    }

    pub(crate) fn persist_durable_drain(
        &self,
        storage_binding: Digest32,
    ) -> Result<(), ArtifactOwnerHostError> {
        #[cfg(not(unix))]
        {
            let _ = storage_binding;
            Err(ArtifactOwnerHostError::Io(ErrorKind::Unsupported))
        }
        #[cfg(unix)]
        {
            let path = resolve_beneath_trusted_root(&self.root, Path::new(DRAIN_RECORD))?;
            let record = self.durable_drain_record(storage_binding);
            if record.len() > MAX_DRAIN_RECORD_BYTES {
                return Err(ArtifactOwnerHostError::Capacity);
            }
            write_create_only_or_exact(&path, record.as_bytes())?;
            sync_owner_directory(&self.root)
        }
    }
}
