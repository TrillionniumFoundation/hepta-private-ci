use std::fs::File;
use std::fs::OpenOptions;
use std::io::Read;
use std::os::unix::fs::OpenOptionsExt;
use std::path::Path;

use super::MAX_SMALL_FILE_BYTES;
use super::invalid;
use super::same_file_identity;
use super::same_file_snapshot;
use super::sidecar_parent;
use super::verify_private_mode;
use super::verify_regular_metadata;
use super::verify_secure_directory;
use super::write_new_file;
use crate::AcceptanceError;

pub(crate) fn write_new_with_parent_sync(
    path: &Path,
    bytes: &[u8],
    sync_parent: impl FnOnce(&File) -> std::io::Result<()>,
) -> Result<(), AcceptanceError> {
    write_new_file(path, bytes)?;
    sync_parent(&File::open(sidecar_parent(path)?)?)?;
    Ok(())
}

pub(crate) fn recover_receipt_files(files: [(&Path, &[u8]); 2]) -> Result<(), AcceptanceError> {
    recover_receipt_files_with_sync(files, File::sync_all)
}

// The caller holds the sidecar lock and has validated the complete canonical
// receipt and nonce claim. Reopen, compare and sync those exact bytes, retaining
// both file descriptors through the one shared parent-directory barrier.
pub(crate) fn recover_receipt_files_with_sync(
    files: [(&Path, &[u8]); 2],
    sync_parent: impl FnOnce(&File) -> std::io::Result<()>,
) -> Result<(), AcceptanceError> {
    let parent = sidecar_parent(files[0].0)?;
    if files[0].0 == files[1].0 || sidecar_parent(files[1].0)? != parent {
        return Err(invalid("replayed sidecars must be distinct siblings"));
    }
    verify_secure_directory(parent, "replayed sidecar directory")?;
    let parent_before = std::fs::symlink_metadata(parent)?;
    let directory = OpenOptions::new()
        .read(true)
        .custom_flags(libc::O_CLOEXEC | libc::O_NOFOLLOW | libc::O_DIRECTORY)
        .open(parent)?;
    let directory_before = directory.metadata()?;
    verify_private_mode(&directory_before, "replayed sidecar directory")?;
    if !directory_before.is_dir() || !same_file_identity(&parent_before, &directory_before) {
        return Err(invalid("replayed sidecar directory changed while opened"));
    }

    let mut opened = Vec::with_capacity(files.len());
    for (path, expected) in files {
        if expected.len() > MAX_SMALL_FILE_BYTES {
            return Err(invalid("replayed sidecar exceeds its read bound"));
        }
        let mut file = OpenOptions::new()
            .read(true)
            .custom_flags(libc::O_CLOEXEC | libc::O_NOFOLLOW)
            .open(path)?;
        let before = file.metadata()?;
        verify_regular_metadata(&before, "replayed sidecar")?;
        if before.len() != expected.len() as u64 {
            return Err(invalid("replayed sidecar differs from validated bytes"));
        }
        let mut bytes = vec![0; expected.len() + 1];
        let mut used = 0;
        while used < bytes.len() {
            let count = file.read(&mut bytes[used..])?;
            if count == 0 {
                break;
            }
            used += count;
        }
        if used != expected.len() || &bytes[..used] != expected {
            return Err(invalid("replayed sidecar differs from validated bytes"));
        }
        let current = std::fs::symlink_metadata(path)?;
        verify_regular_metadata(&current, "replayed sidecar")?;
        if current.file_type().is_symlink()
            || !same_file_snapshot(&before, &current)
            || !same_file_snapshot(&before, &file.metadata()?)
        {
            return Err(invalid("replayed sidecar changed before recovery sync"));
        }
        file.sync_all()?;
        opened.push((path, file, before));
    }

    // Failure is returned unchanged: a visible pair must not become Sealed.
    sync_parent(&directory)?;
    verify_secure_directory(parent, "replayed sidecar directory")?;
    let parent_after = std::fs::symlink_metadata(parent)?;
    let directory_after = directory.metadata()?;
    verify_private_mode(&directory_after, "replayed sidecar directory")?;
    if !same_file_identity(&directory_before, &directory_after)
        || !same_file_identity(&directory_before, &parent_after)
    {
        return Err(invalid(
            "replayed sidecar directory changed during recovery",
        ));
    }
    for (path, file, before) in opened {
        let current = std::fs::symlink_metadata(path)?;
        verify_regular_metadata(&current, "replayed sidecar")?;
        if current.file_type().is_symlink()
            || !same_file_snapshot(&before, &current)
            || !same_file_snapshot(&before, &file.metadata()?)
        {
            return Err(invalid("replayed sidecar changed during recovery sync"));
        }
    }
    Ok(())
}
