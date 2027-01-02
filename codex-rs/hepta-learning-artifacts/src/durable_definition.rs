//! File-backed publication owner for `CellDefinitionV2`.
//!
//! `CellDefinitionOwnerV1` already enforces generation monotonicity and
//! computes the registry chain.  This wrapper gives that owner a durable
//! reload boundary.  The file is a versioned, length-delimited snapshot and
//! is replaced with a synced temporary file on each appended publication.
//! Definitions are decoded and re-published during open, so the in-memory
//! chain is rebuilt rather than trusting persisted digests.

use std::fmt;
use std::fs;
use std::fs::File;
use std::io::Read;
use std::io::Write;
use std::path::Path;
use std::path::PathBuf;

use codex_hepta_types::CellDefinitionV2;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::CellDefinitionOwnerV1;
use crate::CellDefinitionPublicationReceiptV1;
use crate::CellDefinitionRegistrySnapshotV1;
use crate::DefinitionPublicationDispositionV1;
use crate::ProductionOwnerError;
use crate::snapshot_directory::sync_parent;

const MAGIC: &[u8] = b"HEPTA-CELL-DEFINITION-SNAPSHOT-V1\0";
const MAX_RECORDS: usize = 16_384;
const MAX_RECORD_BYTES: usize = 32 * 1024;
const MAX_FILE_BYTES: u64 = 128 * 1024 * 1024;

#[derive(Debug)]
pub enum DurableDefinitionOwnerError {
    Io(std::io::Error),
    /// A persistence step did not confirm a durable terminal result.
    Indeterminate(std::io::Error),
    /// This handle cannot publish after an unresolved persistence result.
    RecoveryRequired,
    InvalidSnapshot(&'static str),
    InvalidField(String),
    PredecessorMismatch {
        expected: Digest32,
        actual: Digest32,
    },
    Owner(ProductionOwnerError),
}

impl fmt::Display for DurableDefinitionOwnerError {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl std::error::Error for DurableDefinitionOwnerError {}

impl From<std::io::Error> for DurableDefinitionOwnerError {
    fn from(error: std::io::Error) -> Self {
        Self::Io(error)
    }
}

impl From<ProductionOwnerError> for DurableDefinitionOwnerError {
    fn from(error: ProductionOwnerError) -> Self {
        Self::Owner(error)
    }
}

/// Durable registry owner. A missing path is initialized; an existing path
/// is fully verified before this function returns. The caller must retain its
/// single-writer lease and a pre-existing, durable parent directory. Directory
/// open/sync errors are never treated as a successful durable publication.
#[derive(Debug)]
pub struct DurableCellDefinitionOwnerV1 {
    path: PathBuf,
    owner: CellDefinitionOwnerV1,
    recovery_required: bool,
}

impl DurableCellDefinitionOwnerV1 {
    pub fn open(path: impl AsRef<Path>) -> Result<Self, DurableDefinitionOwnerError> {
        let path = path.as_ref().to_path_buf();
        reject_symlink(&path)?;
        // Fail before initialization if this filesystem cannot synchronize its directory.
        sync_parent(&path)?;
        match fs::OpenOptions::new()
            .create_new(/*create_new*/ true)
            .write(/*write*/ true)
            .open(&path)
        {
            Ok(mut file) => {
                file.write_all(MAGIC)
                    .and_then(|()| file.write_all(&0_u32.to_be_bytes()))
                    .and_then(|()| file.sync_all())
                    .map_err(DurableDefinitionOwnerError::Indeterminate)?;
            }
            Err(error) if error.kind() == std::io::ErrorKind::AlreadyExists => {}
            Err(error) => return Err(error.into()),
        }
        let (file, bytes) = read_snapshot_file(&path, true)?;
        let owner = decode_snapshot(&bytes)?;
        file.sync_all()
            .map_err(DurableDefinitionOwnerError::Indeterminate)?;
        sync_parent(&path).map_err(DurableDefinitionOwnerError::Indeterminate)?;
        Ok(Self {
            path,
            owner,
            recovery_required: false,
        })
    }

    pub fn recovery_required(&self) -> bool {
        self.recovery_required
    }

    pub fn publish(
        &mut self,
        definition: CellDefinitionV2,
    ) -> Result<CellDefinitionPublicationReceiptV1, DurableDefinitionOwnerError> {
        self.publish_if_head(definition, self.owner.head_digest())
    }

    /// Publish only when both the in-memory and persisted registry heads still
    /// equal `expected_head_digest`.  This is the registry predecessor fence
    /// used by callers holding a single-writer lease.
    pub fn publish_if_head(
        &mut self,
        definition: CellDefinitionV2,
        expected_head_digest: Digest32,
    ) -> Result<CellDefinitionPublicationReceiptV1, DurableDefinitionOwnerError> {
        if self.recovery_required {
            return Err(DurableDefinitionOwnerError::RecoveryRequired);
        }
        let actual_memory_head = self.owner.head_digest();
        if actual_memory_head != expected_head_digest {
            return Err(DurableDefinitionOwnerError::PredecessorMismatch {
                expected: expected_head_digest,
                actual: actual_memory_head,
            });
        }
        // Replays must pass the same disk fence as new publications.
        verify_snapshot_head(&self.path, expected_head_digest)?;
        let mut candidate = self.owner.clone();
        let receipt = candidate.publish(definition)?;
        if receipt.disposition == DefinitionPublicationDispositionV1::Appended {
            let result = persist_snapshot_if_head(&self.path, &candidate, expected_head_digest);
            if matches!(&result, Err(DurableDefinitionOwnerError::Indeterminate(_))) {
                self.recovery_required = true;
            }
            result?;
            self.owner = candidate;
        } else {
            // Replays confirm the file and directory before acknowledging durability.
            let result = (|| -> Result<(), DurableDefinitionOwnerError> {
                let directory = open_parent_directory(&self.path)?;
                fs::OpenOptions::new()
                    .read(true)
                    .write(cfg!(windows))
                    .open(&self.path)?
                    .sync_all()
                    .map_err(DurableDefinitionOwnerError::Indeterminate)?;
                directory
                    .sync_all()
                    .map_err(DurableDefinitionOwnerError::Indeterminate)
            })();
            if matches!(&result, Err(DurableDefinitionOwnerError::Indeterminate(_))) {
                self.recovery_required = true;
            }
            result?;
        }
        Ok(receipt)
    }

    #[must_use]
    pub fn latest(&self, cell_id: &StableId) -> Option<&CellDefinitionV2> {
        self.owner.latest(cell_id)
    }

    #[must_use]
    pub fn head_digest(&self) -> Digest32 {
        self.owner.head_digest()
    }

    #[must_use]
    pub fn snapshot(&self) -> CellDefinitionRegistrySnapshotV1 {
        self.owner.snapshot()
    }

    #[must_use]
    pub fn path(&self) -> &Path {
        &self.path
    }
}

fn reject_symlink(path: &Path) -> Result<(), DurableDefinitionOwnerError> {
    match fs::symlink_metadata(path) {
        Ok(metadata) if metadata.file_type().is_symlink() => Err(
            DurableDefinitionOwnerError::InvalidSnapshot("symlink registry path"),
        ),
        Ok(metadata) if !metadata.is_file() => Err(DurableDefinitionOwnerError::InvalidSnapshot(
            "registry path is not a file",
        )),
        Ok(_) => Ok(()),
        Err(error) if error.kind() == std::io::ErrorKind::NotFound => Ok(()),
        Err(error) => Err(error.into()),
    }
}

fn read_snapshot(path: &Path) -> Result<Vec<u8>, DurableDefinitionOwnerError> {
    read_snapshot_file(path, false).map(|(_, bytes)| bytes)
}

fn read_snapshot_file(
    path: &Path,
    recover: bool,
) -> Result<(File, Vec<u8>), DurableDefinitionOwnerError> {
    reject_symlink(path)?;
    let mut file = fs::OpenOptions::new()
        .read(true)
        .write(recover)
        .open(path)?;
    let metadata = file.metadata()?;
    if !metadata.is_file() || metadata.len() > MAX_FILE_BYTES {
        return Err(DurableDefinitionOwnerError::InvalidSnapshot(
            "snapshot is not a bounded file",
        ));
    }
    let mut bytes = Vec::with_capacity(metadata.len() as usize);
    Read::by_ref(&mut file)
        .take(MAX_FILE_BYTES + 1)
        .read_to_end(&mut bytes)?;
    if bytes.len() as u64 > MAX_FILE_BYTES {
        return Err(DurableDefinitionOwnerError::InvalidSnapshot(
            "snapshot too large",
        ));
    }
    Ok((file, bytes))
}

fn open_parent_directory(path: &Path) -> Result<File, DurableDefinitionOwnerError> {
    let parent = path
        .parent()
        .filter(|parent| !parent.as_os_str().is_empty())
        .unwrap_or_else(|| Path::new("."));
    #[cfg(windows)]
    let directory = {
        use std::os::windows::fs::OpenOptionsExt;

        // Directory handles need backup semantics; flushing also needs write access.
        // Keep the real sync error: opening this handle is not a durability receipt.
        fs::OpenOptions::new()
            .read(true)
            .write(true)
            .custom_flags(0x0200_0000 | 0x0020_0000) // FILE_FLAG_BACKUP_SEMANTICS
            .open(parent)?
    };
    #[cfg(not(windows))]
    let directory = File::open(parent)?;
    if !directory.metadata()?.is_dir() {
        return Err(DurableDefinitionOwnerError::InvalidSnapshot(
            "snapshot parent is not a directory",
        ));
    }
    #[cfg(windows)]
    {
        use std::os::windows::fs::MetadataExt;
        if directory.metadata()?.file_attributes() & 0x0000_0400 != 0 {
            return Err(DurableDefinitionOwnerError::InvalidSnapshot(
                "snapshot parent is a reparse point",
            ));
        }
    }
    Ok(directory)
}

fn persist_snapshot_if_head(
    path: &Path,
    owner: &CellDefinitionOwnerV1,
    expected_head_digest: Digest32,
) -> Result<(), DurableDefinitionOwnerError> {
    verify_snapshot_head(path, expected_head_digest)?;
    persist_snapshot(path, owner)
}

fn verify_snapshot_head(
    path: &Path,
    expected_head_digest: Digest32,
) -> Result<(), DurableDefinitionOwnerError> {
    let actual_head_digest = decode_snapshot(&read_snapshot(path)?)?.head_digest();
    if actual_head_digest != expected_head_digest {
        return Err(DurableDefinitionOwnerError::PredecessorMismatch {
            expected: expected_head_digest,
            actual: actual_head_digest,
        });
    }
    Ok(())
}

fn persist_snapshot(
    path: &Path,
    owner: &CellDefinitionOwnerV1,
) -> Result<(), DurableDefinitionOwnerError> {
    persist_snapshot_with_sync(path, owner, File::sync_all)
}

fn persist_snapshot_with_sync(
    path: &Path,
    owner: &CellDefinitionOwnerV1,
    sync_directory: impl FnOnce(&File) -> std::io::Result<()>,
) -> Result<(), DurableDefinitionOwnerError> {
    reject_symlink(path)?;
    let directory = open_parent_directory(path)?;
    let temp = path.with_extension("snapshot.tmp");
    reject_symlink(&temp)?;
    let bytes = encode_snapshot(owner.records())?;
    let result = (|| -> std::io::Result<()> {
        let mut file = fs::OpenOptions::new()
            .create_new(true)
            .write(true)
            .open(&temp)?;
        file.write_all(&bytes)?;
        file.sync_all()?;
        drop(file);
        fs::rename(&temp, path)?;
        sync_directory(&directory)
    })();
    result.map_err(DurableDefinitionOwnerError::Indeterminate)
}

#[path = "durable_definition_codec.rs"]
mod codec;

use codec::decode_snapshot;
use codec::encode_snapshot;

#[cfg(test)]
#[path = "durable_definition_tests.rs"]
mod tests;

#[cfg(test)]
#[path = "durable_definition_regression_tests.rs"]
mod regression_tests;
