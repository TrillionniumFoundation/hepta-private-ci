//! Descriptor-checked snapshot I/O under caller-protected directories.
//! The owner fence or exclusive initial-setup authority must remain held.
//! Metadata checks detect replacement; they are not a hostile-path capability.

use std::collections::BTreeMap;
use std::fs;
use std::fs::File;
use std::fs::Metadata;
use std::io::Read;
#[cfg(unix)]
use std::os::unix::fs::DirBuilderExt;
#[cfg(unix)]
use std::os::unix::fs::MetadataExt;
#[cfg(unix)]
use std::os::unix::fs::PermissionsExt;
use std::path::Component;
use std::path::Path;
use std::path::PathBuf;
use std::time::SystemTime;

use super::ArtifactOwnerReconciliationError;
use super::MAX_BACKUP_FILE_BYTES;
use super::MAX_BACKUP_FILES;
use crate::sync_directory_v1;

#[derive(Clone, Debug, Eq, PartialEq)]
pub(super) struct FileStamp {
    bytes: u64,
    modified: SystemTime,
    #[cfg(unix)]
    identity: (u64, u64, u64, u32, i64, i64),
}

pub(super) fn file_stamp(
    metadata: &Metadata,
    maximum: u64,
) -> Result<FileStamp, ArtifactOwnerReconciliationError> {
    if !metadata.is_file() || metadata.file_type().is_symlink() || metadata.len() > maximum {
        return Err(ArtifactOwnerReconciliationError::PathBoundary);
    }
    #[cfg(unix)]
    if metadata.nlink() != 1 || metadata.permissions().mode() & 0o077 != 0 {
        return Err(ArtifactOwnerReconciliationError::PathBoundary);
    }
    Ok(FileStamp {
        bytes: metadata.len(),
        modified: metadata.modified()?,
        #[cfg(unix)]
        identity: (
            metadata.dev(),
            metadata.ino(),
            metadata.nlink(),
            metadata.permissions().mode(),
            metadata.ctime(),
            metadata.ctime_nsec(),
        ),
    })
}

pub(super) fn read_bounded_file(
    path: &Path,
    maximum: u64,
) -> Result<Vec<u8>, ArtifactOwnerReconciliationError> {
    validate_ancestors(path)?;
    let before = file_stamp(&fs::symlink_metadata(path)?, maximum)?;
    let file = File::open(path)?;
    let opened = file_stamp(&file.metadata()?, maximum)?;
    if before != opened {
        return Err(ArtifactOwnerReconciliationError::SnapshotChanged);
    }
    let mut bytes = Vec::with_capacity(opened.bytes as usize);
    (&file).take(maximum + 1).read_to_end(&mut bytes)?;
    if bytes.len() as u64 > maximum {
        return Err(ArtifactOwnerReconciliationError::Capacity);
    }
    if bytes.len() as u64 != opened.bytes
        || opened != file_stamp(&file.metadata()?, maximum)?
        || opened != file_stamp(&fs::symlink_metadata(path)?, maximum)?
    {
        return Err(ArtifactOwnerReconciliationError::SnapshotChanged);
    }
    Ok(bytes)
}

pub(super) fn validate_relative(path: &Path) -> Result<(), ArtifactOwnerReconciliationError> {
    if path.as_os_str().is_empty()
        || path.is_absolute()
        || path
            .components()
            .any(|part| !matches!(part, Component::Normal(_)))
        || path.to_str().is_none_or(|value| {
            value.contains(['\n', '\r', '|', '\\'])
                || value
                    .split('/')
                    .any(|part| part.is_empty() || matches!(part, "." | ".."))
        })
    {
        return Err(ArtifactOwnerReconciliationError::PathBoundary);
    }
    Ok(())
}

pub(super) fn validate_ancestors(path: &Path) -> Result<(), ArtifactOwnerReconciliationError> {
    if !path.is_absolute()
        || path
            .components()
            .any(|part| matches!(part, Component::ParentDir | Component::CurDir))
    {
        return Err(ArtifactOwnerReconciliationError::PathBoundary);
    }
    for parent in path.ancestors().skip(1) {
        match fs::symlink_metadata(parent) {
            Ok(metadata) if metadata.is_dir() && !metadata.file_type().is_symlink() => {}
            Err(error) if error.kind() == std::io::ErrorKind::NotFound => {}
            Err(error) => return Err(error.into()),
            Ok(_) => return Err(ArtifactOwnerReconciliationError::PathBoundary),
        }
    }
    Ok(())
}

pub(super) fn real_directory(path: &Path) -> Result<(), ArtifactOwnerReconciliationError> {
    validate_ancestors(path)?;
    let metadata = fs::symlink_metadata(path)?;
    if !metadata.is_dir() || metadata.file_type().is_symlink() {
        return Err(ArtifactOwnerReconciliationError::PathBoundary);
    }
    Ok(())
}

pub(super) fn private_directory(path: &Path) -> Result<(), ArtifactOwnerReconciliationError> {
    real_directory(path)?;
    #[cfg(unix)]
    let metadata = fs::symlink_metadata(path)?;
    #[cfg(unix)]
    if metadata.permissions().mode() & 0o077 != 0 {
        return Err(ArtifactOwnerReconciliationError::PathBoundary);
    }
    Ok(())
}

pub(super) fn create_directory(path: &Path) -> Result<(), ArtifactOwnerReconciliationError> {
    validate_ancestors(path)?;
    let parent = path
        .parent()
        .ok_or(ArtifactOwnerReconciliationError::PathBoundary)?;
    // Reject unsupported directory-sync targets before the first mutation.
    sync_directory_v1(parent)?;
    let mut builder = fs::DirBuilder::new();
    #[cfg(unix)]
    builder.mode(/*mode*/ 0o700);
    builder.create(path)?;
    sync_directory_v1(path)?;
    sync_directory_v1(parent)?;
    private_directory(path)
}

pub(super) fn ensure_parent_directories(
    trusted_root: &Path,
    file: &Path,
) -> Result<(), ArtifactOwnerReconciliationError> {
    let parent = file
        .parent()
        .ok_or(ArtifactOwnerReconciliationError::PathBoundary)?;
    let relative = parent
        .strip_prefix(trusted_root)
        .map_err(|_| ArtifactOwnerReconciliationError::PathBoundary)?;
    let mut current = trusted_root.to_path_buf();
    for component in relative.components() {
        let Component::Normal(name) = component else {
            return Err(ArtifactOwnerReconciliationError::PathBoundary);
        };
        current.push(name);
        match fs::symlink_metadata(&current) {
            Ok(_) => private_directory(&current)?,
            Err(error) if error.kind() == std::io::ErrorKind::NotFound => {
                create_directory(&current)?
            }
            Err(error) => return Err(error.into()),
        }
    }
    Ok(())
}

pub(super) fn excluded(relative: &Path) -> bool {
    relative == Path::new("writer/owner.lock")
        || relative.starts_with("host/status")
        || relative.starts_with("host/backups")
}

pub(super) fn inventory(
    root: &Path,
    exclude_owner_controls: bool,
) -> Result<BTreeMap<PathBuf, FileStamp>, ArtifactOwnerReconciliationError> {
    private_directory(root)?;
    let mut pending = vec![root.to_owned()];
    let mut directory_count = 0usize;
    let mut files = BTreeMap::new();
    while let Some(directory) = pending.pop() {
        directory_count = directory_count
            .checked_add(1)
            .ok_or(ArtifactOwnerReconciliationError::Capacity)?;
        if directory_count > MAX_BACKUP_FILES {
            return Err(ArtifactOwnerReconciliationError::Capacity);
        }
        // Current owner subdirectories may use the process umask; the real
        // private root and caller-protected ancestry remain the boundary.
        real_directory(&directory)?;
        for entry in fs::read_dir(&directory)? {
            let entry = entry?;
            let path = entry.path();
            let relative = path
                .strip_prefix(root)
                .map_err(|_| ArtifactOwnerReconciliationError::PathBoundary)?
                .to_owned();
            validate_relative(&relative)?;
            let metadata = fs::symlink_metadata(&path)?;
            if metadata.file_type().is_symlink() {
                return Err(ArtifactOwnerReconciliationError::PathBoundary);
            }
            if exclude_owner_controls && excluded(&relative) {
                continue;
            }
            if metadata.is_dir() {
                pending.push(path);
                if pending.len() > MAX_BACKUP_FILES {
                    return Err(ArtifactOwnerReconciliationError::Capacity);
                }
            } else {
                if files.len() >= MAX_BACKUP_FILES + 2 {
                    return Err(ArtifactOwnerReconciliationError::Capacity);
                }
                files.insert(relative, file_stamp(&metadata, MAX_BACKUP_FILE_BYTES)?);
            }
        }
    }
    Ok(files)
}
