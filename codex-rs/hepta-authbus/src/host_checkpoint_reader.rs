//! Descriptor-bound, bounded checkpoint reads under the host owner fence.

use std::fs::File;
use std::fs::Metadata;
use std::io::Read;
use std::os::unix::fs::MetadataExt;
use std::path::Path;

use rustix::fs::Mode;
use rustix::fs::OFlags;

use super::MAX_CHECKPOINT_BYTES;
use crate::AuthBusAuthorityError;

pub(super) fn read_private_file(path: &Path) -> Result<Vec<u8>, AuthBusAuthorityError> {
    let before = validate_read_path(path)?;
    read_validated_file(path, &before)
}

fn validate_read_path(path: &Path) -> Result<Metadata, AuthBusAuthorityError> {
    let parent = path
        .parent()
        .ok_or(AuthBusAuthorityError::UnsafeCheckpoint)?;
    let directory = std::fs::metadata(parent)
        .map_err(|error| AuthBusAuthorityError::Storage(error.to_string()))?;
    let before = std::fs::symlink_metadata(path)
        .map_err(|error| AuthBusAuthorityError::Storage(error.to_string()))?;
    if !path.is_absolute()
        || parent
            .canonicalize()
            .map_err(|error| AuthBusAuthorityError::Storage(error.to_string()))?
            != parent
        || !directory.is_dir()
        || directory.mode() & 0o077 != 0
        || !before.is_file()
        || before.nlink() != 1
        || before.uid() != directory.uid()
        || before.mode() & 0o077 != 0
        || before.len() > MAX_CHECKPOINT_BYTES
    {
        return Err(AuthBusAuthorityError::UnsafeCheckpoint);
    }
    Ok(before)
}

// Prevalidation cannot prevent a dentry swap. Opening must itself refuse
// symlinks and avoid waiting for a FIFO writer before descriptor validation.
fn read_validated_file(path: &Path, before: &Metadata) -> Result<Vec<u8>, AuthBusAuthorityError> {
    let owned = rustix::fs::open(
        path,
        OFlags::RDONLY | OFlags::NOFOLLOW | OFlags::NONBLOCK | OFlags::CLOEXEC,
        Mode::empty(),
    )
    .map_err(|error| AuthBusAuthorityError::Storage(error.to_string()))?;
    let mut file = File::from(owned);
    let opened = file
        .metadata()
        .map_err(|error| AuthBusAuthorityError::Storage(error.to_string()))?;
    let identity = |metadata: &Metadata| {
        (
            metadata.dev(),
            metadata.ino(),
            metadata.len(),
            metadata.mtime(),
            metadata.mtime_nsec(),
            metadata.ctime(),
            metadata.ctime_nsec(),
            metadata.uid(),
            metadata.mode(),
            metadata.nlink(),
        )
    };
    if !opened.is_file()
        || opened.nlink() != 1
        || opened.uid() != before.uid()
        || opened.mode() & 0o077 != 0
        || opened.len() > MAX_CHECKPOINT_BYTES
        || identity(&opened) != identity(before)
    {
        return Err(AuthBusAuthorityError::UnsafeCheckpoint);
    }
    let mut bytes = Vec::new();
    std::io::Read::by_ref(&mut file)
        .take(MAX_CHECKPOINT_BYTES + 1)
        .read_to_end(&mut bytes)
        .map_err(|error| AuthBusAuthorityError::Storage(error.to_string()))?;
    let after = std::fs::symlink_metadata(path)
        .map_err(|error| AuthBusAuthorityError::Storage(error.to_string()))?;
    if bytes.len() as u64 > MAX_CHECKPOINT_BYTES
        || identity(&after) != identity(before)
        || identity(
            &file
                .metadata()
                .map_err(|error| AuthBusAuthorityError::Storage(error.to_string()))?,
        ) != identity(before)
    {
        return Err(AuthBusAuthorityError::UnsafeCheckpoint);
    }
    // Visibility after rename is not a durable acknowledgement. In particular,
    // an earlier directory-sync failure must not be accepted by checkpoint
    // reconciliation merely because the successor can now be read.
    file.sync_all()
        .map_err(|error| AuthBusAuthorityError::Storage(error.to_string()))?;
    let parent = path
        .parent()
        .ok_or(AuthBusAuthorityError::UnsafeCheckpoint)?;
    let directory = rustix::fs::open(
        parent,
        OFlags::RDONLY | OFlags::DIRECTORY | OFlags::NOFOLLOW | OFlags::NONBLOCK | OFlags::CLOEXEC,
        Mode::empty(),
    )
    .map(File::from)
    .map_err(|error| AuthBusAuthorityError::Storage(error.to_string()))?;
    directory
        .sync_all()
        .map_err(|error| AuthBusAuthorityError::Storage(error.to_string()))?;
    let confirmed = std::fs::symlink_metadata(path)
        .map_err(|error| AuthBusAuthorityError::Storage(error.to_string()))?;
    if identity(&confirmed) != identity(before)
        || identity(
            &file
                .metadata()
                .map_err(|error| AuthBusAuthorityError::Storage(error.to_string()))?,
        ) != identity(before)
    {
        return Err(AuthBusAuthorityError::UnsafeCheckpoint);
    }
    Ok(bytes)
}

#[cfg(test)]
#[path = "host_checkpoint_reader_tests.rs"]
mod tests;
