//! Bounded reference-owner metadata storage under the actual artifact fence.
//!
//! The host must protect the owner root and its ancestors from replacement.
//! A retained lock grants no publication, lease, admission, or execution right.
//! Opening this store requires an existing owner and a private, supported root.

use std::error::Error as StdError;
use std::fmt;
use std::fs;
use std::fs::File;
use std::io::Read;
#[cfg(unix)]
use std::os::unix::fs::MetadataExt;
#[cfg(unix)]
use std::os::unix::fs::PermissionsExt;
use std::path::Component;
use std::path::Path;
use std::path::PathBuf;
use std::sync::Arc;

use codex_hepta_types::Digest32;

use super::LearningArtifactOwnerService;
use crate::HostDurabilityError;
use crate::durable_write_new_v1;
use crate::owner_host::RetainedArtifactOwnerFence;
use crate::provision_private_root_v1;
use crate::sync_directory_v1;

pub const MAX_OWNER_RECORD_BYTES: usize = 2 * 1024 * 1024;

/// Stable owner/store identity. A current lease must still be checked by the host.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct OwnerJournalBindingV1 {
    trust_digest: Digest32,
    storage_binding: Digest32,
}

impl OwnerJournalBindingV1 {
    #[must_use]
    pub const fn trust_digest(self) -> Digest32 {
        self.trust_digest
    }

    #[must_use]
    pub const fn storage_binding(self) -> Digest32 {
        self.storage_binding
    }
}

/// Create-only metadata storage for the request journal.
/// Implementations must retain the existing owner's exclusion, bind its actual
/// identity, bound reads, and confirm file and directory durability before
/// success. Existing records must never be overwritten or silently adopted.
/// This contract provides storage evidence, not request authentication.
pub trait OwnerDurableStoreV1: Send + Sync {
    fn root(&self) -> &Path;
    fn binding(&self) -> OwnerJournalBindingV1;
    fn ensure_directory(&self, relative: &Path) -> Result<(), OwnerJournalError>;
    fn write_new(&self, relative: &Path, bytes: &[u8]) -> Result<(), OwnerJournalError>;
    fn read_optional(
        &self,
        relative: &Path,
        maximum_bytes: usize,
    ) -> Result<Option<Vec<u8>>, OwnerJournalError>;
}

#[derive(Debug)]
pub struct FsOwnerDurableStoreV1 {
    root: PathBuf,
    binding: OwnerJournalBindingV1,
    _writer_fence: Arc<RetainedArtifactOwnerFence>,
}

impl FsOwnerDurableStoreV1 {
    /// Retain this owner's actual lock before creating any journal directories.
    /// The root must already be private. Directory sync is explicitly required;
    /// an unsupported platform returns an error, not a durability receipt.
    pub fn from_owner(owner: &LearningArtifactOwnerService) -> Result<Self, OwnerJournalError> {
        let (root, writer_fence) = owner.host.retain_journal_fence();
        let canonical = provision_private_root_v1(&root)?;
        if canonical != root {
            return Err(OwnerJournalError::InvalidPath);
        }
        let value = Self {
            root,
            binding: OwnerJournalBindingV1 {
                trust_digest: owner.trust_digest(),
                storage_binding: owner.storage_binding,
            },
            _writer_fence: writer_fence,
        };
        for relative in [
            "host",
            "host/requests",
            "host/results",
            "host/audit",
            "host/status",
            "host/backups",
        ] {
            value.ensure_directory(Path::new(relative))?;
        }
        Ok(value)
    }

    fn resolve(&self, relative: &Path) -> Result<PathBuf, OwnerJournalError> {
        let components: Vec<_> = relative.components().collect();
        if components.first() != Some(&Component::Normal("host".as_ref()))
            || components
                .iter()
                .any(|part| !matches!(part, Component::Normal(_)))
        {
            return Err(OwnerJournalError::InvalidPath);
        }
        let mut current = self.root.clone();
        for (index, component) in components.iter().enumerate() {
            current.push(component.as_os_str());
            if index + 1 < components.len() && !fs::symlink_metadata(&current)?.is_dir() {
                return Err(OwnerJournalError::InvalidPath);
            }
        }
        Ok(current)
    }
}

impl OwnerDurableStoreV1 for FsOwnerDurableStoreV1 {
    fn root(&self) -> &Path {
        &self.root
    }

    fn binding(&self) -> OwnerJournalBindingV1 {
        self.binding
    }

    fn ensure_directory(&self, relative: &Path) -> Result<(), OwnerJournalError> {
        let path = self.resolve(relative)?;
        provision_private_root_v1(path)?;
        Ok(())
    }

    fn write_new(&self, relative: &Path, bytes: &[u8]) -> Result<(), OwnerJournalError> {
        if bytes.len() > MAX_OWNER_RECORD_BYTES {
            return Err(OwnerJournalError::Capacity);
        }
        durable_write_new_v1(self.resolve(relative)?, bytes)?;
        Ok(())
    }

    /// Read a bounded immutable record and confirm its file/parent durability.
    /// A prior indeterminate write is never treated as durable merely because a
    /// pathname exists. Any failed synchronization remains an error.
    fn read_optional(
        &self,
        relative: &Path,
        maximum_bytes: usize,
    ) -> Result<Option<Vec<u8>>, OwnerJournalError> {
        if maximum_bytes > MAX_OWNER_RECORD_BYTES {
            return Err(OwnerJournalError::Capacity);
        }
        let path = self.resolve(relative)?;
        let metadata = match fs::symlink_metadata(&path) {
            Ok(metadata) => metadata,
            Err(error) if error.kind() == std::io::ErrorKind::NotFound => return Ok(None),
            Err(error) => return Err(error.into()),
        };
        validate_record_metadata(&metadata, maximum_bytes)?;
        let file = File::open(&path)?;
        let opened = file.metadata()?;
        validate_record_metadata(&opened, maximum_bytes)?;
        #[cfg(unix)]
        if (metadata.dev(), metadata.ino()) != (opened.dev(), opened.ino()) {
            return Err(OwnerJournalError::Corrupt);
        }
        let mut bytes = Vec::with_capacity(opened.len() as usize);
        (&file)
            .take(maximum_bytes as u64 + 1)
            .read_to_end(&mut bytes)?;
        if bytes.len() > maximum_bytes {
            return Err(OwnerJournalError::Capacity);
        }
        let final_metadata = fs::symlink_metadata(&path)?;
        validate_record_metadata(&final_metadata, maximum_bytes)?;
        #[cfg(unix)]
        if (opened.dev(), opened.ino()) != (final_metadata.dev(), final_metadata.ino()) {
            return Err(OwnerJournalError::Corrupt);
        }
        file.sync_all()
            .map_err(HostDurabilityError::Indeterminate)?;
        sync_directory_v1(path.parent().ok_or(OwnerJournalError::InvalidPath)?)?;
        Ok(Some(bytes))
    }
}

fn validate_record_metadata(
    metadata: &fs::Metadata,
    maximum_bytes: usize,
) -> Result<(), OwnerJournalError> {
    if !metadata.is_file() || metadata.len() > maximum_bytes as u64 {
        return Err(OwnerJournalError::Corrupt);
    }
    #[cfg(unix)]
    if metadata.nlink() != 1 || metadata.permissions().mode() & 0o077 != 0 {
        return Err(OwnerJournalError::Corrupt);
    }
    Ok(())
}

#[derive(Debug)]
pub enum OwnerJournalError {
    Durability(HostDurabilityError),
    Io(std::io::Error),
    InvalidPath,
    InvalidRecord,
    Corrupt,
    ReplayConflict,
    Capacity,
}

impl fmt::Display for OwnerJournalError {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl StdError for OwnerJournalError {
    fn source(&self) -> Option<&(dyn StdError + 'static)> {
        match self {
            Self::Durability(error) => Some(error),
            Self::Io(error) => Some(error),
            Self::InvalidPath
            | Self::InvalidRecord
            | Self::Corrupt
            | Self::ReplayConflict
            | Self::Capacity => None,
        }
    }
}

impl From<std::io::Error> for OwnerJournalError {
    fn from(value: std::io::Error) -> Self {
        Self::Io(value)
    }
}

impl From<HostDurabilityError> for OwnerJournalError {
    fn from(value: HostDurabilityError) -> Self {
        Self::Durability(value)
    }
}
