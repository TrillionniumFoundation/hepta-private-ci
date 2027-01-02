//! Private ordinary records and the exact two-link terminal installation cut.
//!
//! Only terminal readers opt into the reserved `.retiring` pair. Ordinary
//! checkpoints, heads, witnesses and writer fences remain single-link files.

use super::*;
use std::io::Read;

/// Return the bounded bytes with the shared file lock still held. Callers
/// verify their named/held identity before unlocking or dropping the file.
pub(super) fn read_locked_small_record(
    mut file: File,
    limit: usize,
) -> Result<(File, Vec<u8>), ArtifactOwnerHostError> {
    if file.metadata()?.len() > limit as u64 {
        return Err(ArtifactOwnerHostError::Capacity);
    }
    match file.try_lock_shared() {
        Ok(()) => {}
        Err(TryLockError::WouldBlock) => return Err(ArtifactOwnerHostError::WriterFenceBusy),
        Err(TryLockError::Error(error)) => return Err(error.into()),
    }
    let mut bytes = Vec::new();
    (&mut file).take(limit as u64 + 1).read_to_end(&mut bytes)?;
    if bytes.len() > limit {
        return Err(ArtifactOwnerHostError::Capacity);
    }
    Ok((file, bytes))
}

pub(super) fn read_terminal_record(
    path: &Path,
    limit: usize,
) -> Result<Vec<u8>, ArtifactOwnerHostError> {
    open_terminal_record(path, limit).map(|(_, bytes)| bytes)
}

pub(super) fn open_terminal_record(
    path: &Path,
    limit: usize,
) -> Result<(File, Vec<u8>), ArtifactOwnerHostError> {
    #[cfg(unix)]
    {
        let admitted = fs::symlink_metadata(path)?;
        if admitted.nlink() == 2 {
            return open_installed_terminal_pair(path, limit, &admitted);
        }
    }
    open_small_record(path, limit)
}

/// An interrupted unlink may leave two names for the same complete terminal
/// inode. Retain both names and their parent identity throughout the read;
/// unrelated aliases and writable or replaced parents do not qualify.
#[cfg(unix)]
fn open_installed_terminal_pair(
    path: &Path,
    limit: usize,
    admitted: &fs::Metadata,
) -> Result<(File, Vec<u8>), ArtifactOwnerHostError> {
    let staging = path.with_extension("retiring");
    if staging == path
        || !admitted.is_file()
        || admitted.nlink() != 2
        || admitted.mode() & 0o077 != 0
    {
        return Err(ArtifactOwnerHostError::PathBoundary);
    }
    let parent = path.parent().ok_or(ArtifactOwnerHostError::PathBoundary)?;
    let parent_metadata = terminal_metadata(parent)?;
    if !parent_metadata.is_dir()
        || parent_metadata.uid() != admitted.uid()
        || parent_metadata.mode() & 0o022 != 0
    {
        return Err(ArtifactOwnerHostError::PathBoundary);
    }
    let directory = File::open(parent).map_err(|_| ArtifactOwnerHostError::PathBoundary)?;
    if !same_terminal_directory(&parent_metadata, &directory.metadata()?)
        || !same_terminal_file(admitted, &terminal_metadata(&staging)?)
    {
        return Err(ArtifactOwnerHostError::PathBoundary);
    }
    let file = open_owner_file_read_only(path).map_err(|_| ArtifactOwnerHostError::PathBoundary)?;
    if !same_terminal_file(admitted, &file.metadata()?)
        || !same_terminal_file(admitted, &terminal_metadata(path)?)
    {
        return Err(ArtifactOwnerHostError::PathBoundary);
    }
    let (file, bytes) = read_locked_small_record(file, limit)?;
    if bytes.len() as u64 != admitted.len()
        || !same_terminal_file(admitted, &file.metadata()?)
        || !same_terminal_file(admitted, &terminal_metadata(path)?)
        || !same_terminal_file(admitted, &terminal_metadata(&staging)?)
        || !same_terminal_directory(&parent_metadata, &directory.metadata()?)
        || !same_terminal_directory(&parent_metadata, &terminal_metadata(parent)?)
    {
        return Err(ArtifactOwnerHostError::PathBoundary);
    }
    let _ = file.unlock();
    Ok((file, bytes))
}

#[cfg(unix)]
fn terminal_metadata(path: &Path) -> Result<fs::Metadata, ArtifactOwnerHostError> {
    // Once the final name exists, a missing required peer or parent is damage,
    // not an absent terminal record that a recovery caller may ignore.
    fs::symlink_metadata(path).map_err(|_| ArtifactOwnerHostError::PathBoundary)
}

#[cfg(unix)]
fn same_terminal_file(expected: &fs::Metadata, observed: &fs::Metadata) -> bool {
    observed.is_file()
        && expected.dev() == observed.dev()
        && expected.ino() == observed.ino()
        && expected.uid() == observed.uid()
        && expected.mode() == observed.mode()
        && expected.nlink() == observed.nlink()
        && expected.len() == observed.len()
}

#[cfg(unix)]
fn same_terminal_directory(expected: &fs::Metadata, observed: &fs::Metadata) -> bool {
    observed.is_dir()
        && expected.dev() == observed.dev()
        && expected.ino() == observed.ino()
        && expected.uid() == observed.uid()
        && expected.mode() == observed.mode()
}
