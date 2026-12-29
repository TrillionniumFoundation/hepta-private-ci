//! Local pathname and length fencing for the live, exclusively locked WAL.

use std::fs::File;
use std::path::Path;

use super::ScopeLaneWalError;

// FILE_SHARE_READ | FILE_SHARE_WRITE: retain the existing writer-lock contract,
// while denying DELETE sharing for live-file rename and replacement operations.
#[cfg(windows)]
pub(super) const WINDOWS_WAL_SHARE_MODE: u32 = 0x0000_0001 | 0x0000_0002;

pub(super) fn verify_live_writer_path(
    path: &Path,
    file: &File,
    expected_len: u64,
) -> Result<(), ScopeLaneWalError> {
    let named = std::fs::symlink_metadata(path).map_err(|_| ScopeLaneWalError::Poisoned)?;
    let opened = file.metadata().map_err(|_| ScopeLaneWalError::Poisoned)?;
    if !named.is_file()
        || !opened.is_file()
        || named.len() != expected_len
        || opened.len() != expected_len
    {
        return Err(ScopeLaneWalError::Poisoned);
    }
    #[cfg(unix)]
    {
        use std::os::unix::fs::MetadataExt;

        if named.dev() != opened.dev()
            || named.ino() != opened.ino()
            || named.nlink() != 1
            || opened.nlink() != 1
            || named.mode() & 0o077 != 0
            || opened.mode() & 0o077 != 0
        {
            return Err(ScopeLaneWalError::Poisoned);
        }
    }
    Ok(())
}
