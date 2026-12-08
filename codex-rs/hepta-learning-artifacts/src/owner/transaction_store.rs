//! Filesystem store for protected owner-root ancestors; no hostile same-user
//! path-race or host-power-loss qualification is asserted by this adapter.

use super::OwnerDurableStoreV1;
use super::OwnerJournalError;
use crate::HostDurabilityError;
use crate::durable_write_new_v1;
use crate::provision_private_root_v1;
use crate::sync_directory_v1;
use std::fs;
use std::fs::File;
use std::io::Read;
#[cfg(unix)]
use std::os::unix::fs::DirBuilderExt;
use std::path::Component;
use std::path::Path;
use std::path::PathBuf;

#[derive(Debug)]
pub struct FsOwnerDurableStoreV1 {
    root: PathBuf,
}

impl FsOwnerDurableStoreV1 {
    pub fn open(root: impl AsRef<Path>) -> Result<Self, OwnerJournalError> {
        let root = provision_private_root_v1(root).map_err(OwnerJournalError::Durability)?;
        let value = Self { root };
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
        validate_relative(relative)?;
        let mut current = self.root.clone();
        let components: Vec<_> = relative.components().collect();
        for (index, component) in components.iter().enumerate() {
            let Component::Normal(name) = component else {
                return Err(OwnerJournalError::InvalidPath);
            };
            current.push(name);
            if index + 1 < components.len() && current.exists() {
                let metadata = fs::symlink_metadata(&current)?;
                if metadata.file_type().is_symlink() || !metadata.is_dir() {
                    return Err(OwnerJournalError::InvalidPath);
                }
            }
        }
        Ok(current)
    }
}

impl OwnerDurableStoreV1 for FsOwnerDurableStoreV1 {
    fn root(&self) -> &Path {
        &self.root
    }

    fn ensure_directory(&self, relative: &Path) -> Result<(), OwnerJournalError> {
        let path = self.resolve(relative)?;
        if path.exists() {
            let metadata = fs::symlink_metadata(&path)?;
            if metadata.file_type().is_symlink() || !metadata.is_dir() {
                return Err(OwnerJournalError::InvalidPath);
            }
            let parent = path.parent().ok_or(OwnerJournalError::InvalidPath)?;
            sync_directory_v1(parent).map_err(OwnerJournalError::Durability)?;
            return Ok(());
        }
        let parent = path.parent().ok_or(OwnerJournalError::InvalidPath)?;
        let parent_metadata = fs::symlink_metadata(parent)?;
        if parent_metadata.file_type().is_symlink() || !parent_metadata.is_dir() {
            return Err(OwnerJournalError::InvalidPath);
        }
        let mut builder = fs::DirBuilder::new();
        #[cfg(unix)]
        builder.mode(0o700);
        builder.create(&path)?;
        sync_directory_v1(parent).map_err(OwnerJournalError::Durability)?;
        Ok(())
    }

    fn write_new(&self, relative: &Path, bytes: &[u8]) -> Result<(), OwnerJournalError> {
        let path = self.resolve(relative)?;
        durable_write_new_v1(path, bytes).map_err(OwnerJournalError::Durability)
    }

    fn sync_exact(&self, relative: &Path, expected: &[u8]) -> Result<(), OwnerJournalError> {
        let path = self.resolve(relative)?;
        let metadata = fs::symlink_metadata(&path)?;
        if metadata.file_type().is_symlink()
            || !metadata.is_file()
            || metadata.len() != expected.len() as u64
        {
            return Err(OwnerJournalError::Corrupt);
        }
        let mut file = fs::OpenOptions::new().read(true).write(true).open(&path)?;
        if !file.metadata()?.is_file() {
            return Err(OwnerJournalError::Corrupt);
        }
        let mut bytes = Vec::with_capacity(expected.len());
        (&mut file)
            .take(expected.len() as u64 + 1)
            .read_to_end(&mut bytes)?;
        if bytes != expected {
            return Err(OwnerJournalError::ReplayConflict);
        }
        file.sync_all().map_err(|error| {
            OwnerJournalError::Durability(HostDurabilityError::Indeterminate(error))
        })?;
        let parent = path.parent().ok_or(OwnerJournalError::InvalidPath)?;
        sync_directory_v1(parent).map_err(OwnerJournalError::Durability)
    }

    fn read_optional(
        &self,
        relative: &Path,
        maximum_bytes: usize,
    ) -> Result<Option<Vec<u8>>, OwnerJournalError> {
        let path = self.resolve(relative)?;
        let metadata = match fs::symlink_metadata(&path) {
            Ok(metadata) => metadata,
            Err(error) if error.kind() == std::io::ErrorKind::NotFound => return Ok(None),
            Err(error) => return Err(error.into()),
        };
        if metadata.file_type().is_symlink()
            || !metadata.is_file()
            || metadata.len() > maximum_bytes as u64
        {
            return Err(OwnerJournalError::Corrupt);
        }
        let mut bytes = Vec::with_capacity(metadata.len() as usize);
        File::open(path)?
            .take(maximum_bytes as u64 + 1)
            .read_to_end(&mut bytes)?;
        if bytes.len() > maximum_bytes {
            return Err(OwnerJournalError::Corrupt);
        }
        Ok(Some(bytes))
    }
}

fn validate_relative(path: &Path) -> Result<(), OwnerJournalError> {
    if path.as_os_str().is_empty()
        || path.is_absolute()
        || path
            .components()
            .any(|component| !matches!(component, Component::Normal(_)))
    {
        return Err(OwnerJournalError::InvalidPath);
    }
    Ok(())
}
