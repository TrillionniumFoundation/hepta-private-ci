//! Lifetime ownership of one Cognitive database and its legacy lease lock.
use std::fs::File;
use std::fs::OpenOptions;
use std::path::Path;
use std::path::PathBuf;
use std::sync::Arc;

use codex_hepta_contracts::Sha256Digest;

use super::ProductionWriterError;
use crate::CognitiveStore;

pub(super) struct DurableWriterLock {
    _database_file: File,
    _lease_file: File,
    _database_path: PathBuf,
    _lease_path: PathBuf,
    // Actual database identity, never the lock filename or a numeric scope.
    _database_identity: Option<PathBuf>,
    pub(super) hos2_uses: super::Hos2OwnerGate,
    pub(super) reauthorization_cursor: super::reconciliation_cursor::ReconciliationCursor,
}

impl DurableWriterLock {
    // Cursor-only test identities never grant a writer fence.
    #[cfg(test)]
    pub(super) fn identity_fixture() -> std::io::Result<Arc<Self>> {
        Ok(Arc::new(Self {
            _database_file: tempfile::tempfile()?,
            _lease_file: tempfile::tempfile()?,
            _database_path: PathBuf::from("cursor-database-identity-fixture"),
            _lease_path: PathBuf::from("cursor-lease-identity-fixture"),
            _database_identity: None,
            hos2_uses: super::Hos2OwnerGate::default(),
            reauthorization_cursor: super::reconciliation_cursor::ReconciliationCursor::default(),
        }))
    }

    pub(super) fn acquire(
        store: &CognitiveStore,
        lease_id: &str,
    ) -> Result<Arc<Self>, ProductionWriterError> {
        let database_path = store.path();
        let parent = database_path.parent().ok_or_else(|| {
            ProductionWriterError::Durability(
                "cognitive database path has no parent for writer lock".to_string(),
            )
        })?;
        let canonical_parent = crate::cognitive_path::canonical_path_without_redirection(parent)
            .map_err(|error| {
                ProductionWriterError::Durability(format!(
                    "cannot canonicalize writer-lock parent {}: {error}",
                    parent.display()
                ))
            })?
            .ok_or_else(|| {
                ProductionWriterError::Durability(
                    "writer-lock parent must be canonical".to_string(),
                )
            })?;
        // Preserve the database identity used by the owner worker. Only the
        // lock-key spelling is canonicalized for the original Windows protocol.
        let database_identity = database_path.to_path_buf();
        #[cfg(windows)]
        let canonical_database_path =
            canonical_parent.join(database_path.file_name().ok_or_else(|| {
                ProductionWriterError::Durability("writer-lock database name is missing".into())
            })?);
        #[cfg(windows)]
        let database_path = canonical_database_path.as_path();

        // Every production capability can mutate the same Cognitive facts.
        // Reserve the key for an empty lease ID (rejected by writer admission)
        // for the whole database, before appending the actual lease identity.
        let mut key = Vec::with_capacity(database_path.as_os_str().len() + lease_id.len() + 1);
        key.extend_from_slice(database_path.as_os_str().as_encoded_bytes());
        key.push(0);
        let database_key = Sha256Digest::for_bytes(&key);
        let database_lock_path = canonical_parent.join(format!(
            ".hepta-production-writer-{}.lock",
            database_key.as_str()
        ));
        let database_file = Self::open_and_lock(&database_lock_path)?;

        // Retain the original same-lease lock for compatibility with an owner
        // using the previous lock protocol. Keep both files after close so an
        // inode replacement cannot split ownership between file descriptions.
        key.extend_from_slice(lease_id.as_bytes());
        let lease_key = Sha256Digest::for_bytes(&key);
        let lease_lock_path = canonical_parent.join(format!(
            ".hepta-production-writer-{}.lock",
            lease_key.as_str()
        ));
        let lease_file = Self::open_and_lock(&lease_lock_path)?;
        Ok(Arc::new(Self {
            _database_file: database_file,
            _lease_file: lease_file,
            _database_path: database_lock_path,
            _lease_path: lease_lock_path,
            _database_identity: Some(database_identity),
            hos2_uses: super::Hos2OwnerGate::default(),
            reauthorization_cursor: super::reconciliation_cursor::ReconciliationCursor::default(),
        }))
    }

    #[cfg(feature = "sqlite-error-capture")]
    pub(super) fn covers_database(&self, path: &Path) -> bool {
        self._database_identity.as_deref() == Some(path)
    }

    fn open_and_lock(path: &Path) -> Result<File, ProductionWriterError> {
        let file = OpenOptions::new()
            .read(true)
            .write(true)
            .create(true)
            .truncate(false)
            .open(path)
            .map_err(|error| {
                ProductionWriterError::Durability(format!(
                    "cannot open writer lock {}: {error}",
                    path.display()
                ))
            })?;
        match file.try_lock() {
            Ok(()) => Ok(file),
            Err(std::fs::TryLockError::WouldBlock) => Err(ProductionWriterError::WriterBusy),
            Err(std::fs::TryLockError::Error(error)) => Err(ProductionWriterError::Durability(
                format!("cannot acquire writer lock {}: {error}", path.display()),
            )),
        }
    }
}

#[cfg(test)]
#[path = "production_writer_lock_tests.rs"]
mod tests;
