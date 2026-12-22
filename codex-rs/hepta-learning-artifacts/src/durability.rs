//! Host durability primitives for reference-owner state.
//!
//! Existing-owner mutations require its writer fence; initial provisioning
//! requires exclusive setup authority. Protect ancestor directories from replacement. These functions describe an available synchronization
//! mechanism; filesystem and power-loss qualification remain host obligations.
//! Immutable payloads and registries must stay on their create-only APIs.

use std::error::Error as StdError;
use std::fmt;
use std::fs;
use std::fs::File;
use std::fs::OpenOptions;
use std::io;
use std::io::Write;
#[cfg(unix)]
use std::os::unix::fs::DirBuilderExt;
#[cfg(unix)]
use std::os::unix::fs::OpenOptionsExt;
#[cfg(unix)]
use std::os::unix::fs::PermissionsExt;
use std::path::Component;
use std::path::Path;
use std::path::PathBuf;
#[cfg(unix)]
use std::sync::atomic::AtomicU64;
#[cfg(unix)]
use std::sync::atomic::Ordering;
#[cfg(unix)]
use std::time::SystemTime;
#[cfg(unix)]
use std::time::UNIX_EPOCH;

use crate::DirectoryDurabilityProfileV1;
use crate::directory_durability_profile_v1;

#[cfg(unix)]
static NEXT_TEMPORARY: AtomicU64 = AtomicU64::new(1);

#[derive(Debug)]
pub enum HostDurabilityError {
    InvalidPath,
    ExistingTarget,
    DirectorySyncUnsupported,
    Indeterminate(io::Error),
    Io(io::Error),
}

impl fmt::Display for HostDurabilityError {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::InvalidPath => formatter.write_str("invalid host durability path"),
            Self::ExistingTarget => formatter.write_str("durable target already exists"),
            Self::DirectorySyncUnsupported => {
                formatter.write_str("target platform has no supported directory sync mechanism")
            }
            Self::Indeterminate(error) => {
                write!(formatter, "indeterminate durable mutation: {error}")
            }
            Self::Io(error) => write!(formatter, "host durability I/O error: {error}"),
        }
    }
}

impl StdError for HostDurabilityError {
    fn source(&self) -> Option<&(dyn StdError + 'static)> {
        match self {
            Self::Indeterminate(error) | Self::Io(error) => Some(error),
            Self::InvalidPath | Self::ExistingTarget | Self::DirectorySyncUnsupported => None,
        }
    }
}

impl From<io::Error> for HostDurabilityError {
    fn from(value: io::Error) -> Self {
        Self::Io(value)
    }
}

fn require_directory_sync() -> Result<(), HostDurabilityError> {
    match directory_durability_profile_v1() {
        DirectoryDurabilityProfileV1::UnixDirectorySync => Ok(()),
        DirectoryDurabilityProfileV1::Unsupported => {
            Err(HostDurabilityError::DirectorySyncUnsupported)
        }
    }
}

fn after_mutation(error: HostDurabilityError) -> HostDurabilityError {
    match error {
        HostDurabilityError::Io(error) => HostDurabilityError::Indeterminate(error),
        other => other,
    }
}

/// Synchronize a real directory on a supported target.
/// Unsupported targets return before opening any path.
/// Retain the owner's writer fence, or exclusive initial setup authority, and
/// protect ancestor directories from concurrent replacement.
pub fn sync_directory_v1(path: impl AsRef<Path>) -> Result<(), HostDurabilityError> {
    require_directory_sync()?;
    let path = path.as_ref();
    validate_real_directory(path)?;
    File::open(path)
        .and_then(|directory| directory.sync_all())
        .map_err(HostDurabilityError::Io)
}

/// Create and synchronize one new file and its parent directory.
/// Existing paths, including empty files and symlinks, are never adopted.
/// A failed write or synchronization leaves an uncertain record for reconciliation.
/// Hold the owner's writer fence and protect ancestors throughout the call.
pub fn durable_write_new_v1(
    path: impl AsRef<Path>,
    bytes: &[u8],
) -> Result<(), HostDurabilityError> {
    require_directory_sync()?;
    let path = path.as_ref();
    validate_final_path(path)?;
    let parent = path.parent().ok_or(HostDurabilityError::InvalidPath)?;
    validate_real_directory(parent)?;

    let mut options = OpenOptions::new();
    options.write(true).create_new(true);
    #[cfg(unix)]
    options.mode(0o600);
    let mut file = match options.open(path) {
        Ok(file) => file,
        Err(error) if error.kind() == io::ErrorKind::AlreadyExists => {
            return Err(HostDurabilityError::ExistingTarget);
        }
        Err(error) => return Err(HostDurabilityError::Io(error)),
    };
    file.write_all(bytes)
        .and_then(|()| file.sync_all())
        .map_err(HostDurabilityError::Indeterminate)?;
    sync_directory_v1(parent).map_err(after_mutation)
}

/// Replace a small mutable control file, then synchronize its parent.
/// Artifact payloads and registries must never use this operation.
/// Existing symlinks and non-regular targets are rejected. A post-rename failure
/// has an indeterminate result and requires reading the final control record.
/// Hold the owner's writer fence and protect ancestors throughout the call.
pub fn durable_replace_control_file_v1(
    path: impl AsRef<Path>,
    bytes: &[u8],
) -> Result<(), HostDurabilityError> {
    require_directory_sync()?;
    let path = path.as_ref();
    validate_final_path(path)?;
    let parent = path.parent().ok_or(HostDurabilityError::InvalidPath)?;
    validate_real_directory(parent)?;
    match fs::symlink_metadata(path) {
        Ok(metadata) if !metadata.is_file() => return Err(HostDurabilityError::InvalidPath),
        Ok(_) => {}
        Err(error) if error.kind() == io::ErrorKind::NotFound => {}
        Err(error) => return Err(error.into()),
    }

    #[cfg(unix)]
    {
        let temporary = temporary_path(
            parent,
            path.file_name().ok_or(HostDurabilityError::InvalidPath)?,
        );
        replace_control_with_temporary(path, bytes, &temporary)
    }
    #[cfg(not(unix))]
    {
        let _ = bytes;
        Err(HostDurabilityError::DirectorySyncUnsupported)
    }
}

#[cfg(unix)]
fn replace_control_with_temporary(
    path: &Path,
    bytes: &[u8],
    temporary: &Path,
) -> Result<(), HostDurabilityError> {
    let parent = path.parent().ok_or(HostDurabilityError::InvalidPath)?;
    if temporary == path || temporary.parent() != Some(parent) {
        return Err(HostDurabilityError::InvalidPath);
    }
    let mut options = OpenOptions::new();
    options.write(true).create_new(true).mode(0o600);
    // A failed create never grants ownership of the temporary pathname.
    // In particular, a collision must not remove an existing file.
    let mut file = options.open(temporary)?;
    let mut renamed = false;
    let result = (|| {
        file.write_all(bytes)?;
        file.sync_all()?;
        drop(file);
        fs::rename(temporary, path)?;
        renamed = true;
        sync_directory_v1(parent)
    })();
    if !renamed {
        // This invocation created the temporary file, and its protected parent
        // remains under the caller's writer fence.
        let _ = fs::remove_file(temporary);
    }
    result.map_err(after_mutation)
}

/// Remove one regular file and synchronize its parent directory.
/// Unsupported targets fail before removing any bytes.
/// Hold the owner's writer fence and protect ancestors throughout the call.
pub fn durable_remove_file_v1(path: impl AsRef<Path>) -> Result<(), HostDurabilityError> {
    require_directory_sync()?;
    let path = path.as_ref();
    validate_final_path(path)?;
    let parent = path.parent().ok_or(HostDurabilityError::InvalidPath)?;
    validate_real_directory(parent)?;
    if !fs::symlink_metadata(path)?.is_file() {
        return Err(HostDurabilityError::InvalidPath);
    }
    fs::remove_file(path)?;
    sync_directory_v1(parent).map_err(after_mutation)
}

/// Provision or validate a private owner root.
/// Every new directory is created with private Unix permissions and its parent
/// entry is synchronized before descending. Existing roots are re-synchronized.
/// Hold the existing owner's writer fence, or exclusive setup authority for a
/// new root. Ownership identity and ancestor protection remain host duties.
pub fn provision_private_root_v1(path: impl AsRef<Path>) -> Result<PathBuf, HostDurabilityError> {
    require_directory_sync()?;
    provision_private_root_with_sync(path.as_ref(), |directory| sync_directory_v1(directory))
}

fn provision_private_root_with_sync(
    path: &Path,
    mut synchronize: impl FnMut(&Path) -> Result<(), HostDurabilityError>,
) -> Result<PathBuf, HostDurabilityError> {
    require_directory_sync()?;
    validate_final_path(path)?;
    let path = if path.is_absolute() {
        path.to_owned()
    } else {
        std::env::current_dir()?.join(path)
    };
    let mut missing = Vec::new();
    let mut ancestor = path.as_path();
    loop {
        match fs::symlink_metadata(ancestor) {
            Ok(metadata) => {
                if !metadata.is_dir() {
                    return Err(HostDurabilityError::InvalidPath);
                }
                break;
            }
            Err(error) if error.kind() == io::ErrorKind::NotFound => {
                missing.push(ancestor.to_owned());
                ancestor = ancestor.parent().ok_or(HostDurabilityError::InvalidPath)?;
            }
            Err(error) => return Err(error.into()),
        }
    }
    if missing.is_empty() {
        validate_private_root(&path)?;
        synchronize(&path)?;
        synchronize(path.parent().ok_or(HostDurabilityError::InvalidPath)?)?;
        return fs::canonicalize(path).map_err(HostDurabilityError::Io);
    }

    // An earlier attempt may have created this ancestor but failed to sync
    // its parent entry. Reconcile that boundary before creating another level.
    synchronize(ancestor)?;
    if let Some(parent) = ancestor.parent() {
        synchronize(parent)?;
    }

    let mut created = false;
    let result = (|| {
        for directory in missing.iter().rev() {
            let mut builder = fs::DirBuilder::new();
            builder.recursive(/*recursive*/ false);
            #[cfg(unix)]
            builder.mode(0o700);
            builder.create(directory)?;
            created = true;
            synchronize(directory)?;
            synchronize(directory.parent().ok_or(HostDurabilityError::InvalidPath)?)?;
        }
        validate_private_root(&path)?;
        fs::canonicalize(path).map_err(HostDurabilityError::Io)
    })();
    if created {
        result.map_err(after_mutation)
    } else {
        result
    }
}

fn validate_private_root(path: &Path) -> Result<(), HostDurabilityError> {
    validate_real_directory(path)?;
    #[cfg(unix)]
    if fs::symlink_metadata(path)?.permissions().mode() & 0o077 != 0 {
        return Err(HostDurabilityError::InvalidPath);
    }
    Ok(())
}

fn validate_final_path(path: &Path) -> Result<(), HostDurabilityError> {
    if path.as_os_str().is_empty()
        || path.file_name().is_none()
        || path
            .components()
            .any(|component| matches!(component, Component::ParentDir | Component::CurDir))
    {
        return Err(HostDurabilityError::InvalidPath);
    }
    Ok(())
}

fn validate_real_directory(path: &Path) -> Result<(), HostDurabilityError> {
    if !fs::symlink_metadata(path)?.is_dir() {
        return Err(HostDurabilityError::InvalidPath);
    }
    Ok(())
}

#[cfg(unix)]
fn temporary_path(parent: &Path, final_name: &std::ffi::OsStr) -> PathBuf {
    let sequence = NEXT_TEMPORARY.fetch_add(1, Ordering::Relaxed);
    let time = SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .map_or(0, |duration| duration.as_nanos());
    let name = format!(
        ".{}.tmp-{}-{time}-{sequence}",
        final_name.to_string_lossy(),
        std::process::id()
    );
    parent.join(name)
}

#[cfg(test)]
#[path = "durability_tests.rs"]
mod tests;
