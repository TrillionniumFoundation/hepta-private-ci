//! Windows private-file bootstrap and checked recovery publication.

use super::CognitiveStoreError;
use super::canonical_path_without_redirection;
use super::unavailable;
use codex_utils_path::PrivateFileAccess;
use codex_utils_path::create_private_state_child;
pub(super) use codex_utils_path::discard_owned_private_state_child as discard_owned_temporary;
use codex_utils_path::open_existing_private_state_directory;
use codex_utils_path::open_private_state_child;
use codex_utils_path::open_private_state_directory;
pub(super) use codex_utils_path::replace_owned_private_state_child as replace_owned_temporary;
use std::fs;
use std::fs::File;
use std::io;
use std::io::Write;
use std::path::Path;

pub(super) fn create_private_root(path: &Path) -> Result<(), CognitiveStoreError> {
    let parent = path
        .parent()
        .ok_or_else(|| unavailable("private cognitive root has no parent"))?;
    fs::create_dir_all(parent).map_err(unavailable)?;
    canonical_path_without_redirection(parent)
        .map_err(unavailable)?
        .ok_or_else(|| {
            CognitiveStoreError::Invalid(
                "per-agent cognitive root must be canonical and must not traverse a symlink"
                    .to_string(),
            )
        })?;
    // The protected owner/DACL is applied atomically only on creation. An
    // existing public or redirected leaf is rejected, never repaired.
    open_private_state_directory(path).map_err(unavailable)?;
    Ok(())
}

pub(super) fn open_private_file(path: &Path, access: PrivateFileAccess) -> io::Result<File> {
    let parent = path
        .parent()
        .ok_or_else(|| io::Error::other("private cognitive file has no parent"))?;
    let directory = open_existing_private_state_directory(parent)?;
    open_private_state_child(&directory, child_name(path)?, access)
}

pub(super) fn sync_generation(root: &Path, candidate: &Path) -> io::Result<()> {
    if candidate.parent() != Some(root) {
        return Err(io::Error::other(
            "recovery generation escaped its private root",
        ));
    }
    let directory = open_existing_private_state_directory(root)?;
    // FlushFileBuffers requires write access, including for the real retained
    // directory handle. A normal File::open cannot open a Windows directory.
    let file =
        open_private_state_child(&directory, child_name(candidate)?, PrivateFileAccess::Write)?;
    file.sync_all()?;
    directory.sync_all()
}

pub(super) fn publish_pointer(
    root: &Path,
    temporary: &Path,
    pointer: &Path,
    generation: &str,
) -> Result<(), CognitiveStoreError> {
    if temporary.parent() != Some(root) || pointer.parent() != Some(root) {
        return Err(unavailable("recovery pointer escaped its private root"));
    }
    let directory = open_existing_private_state_directory(root).map_err(unavailable)?;
    let temporary_name = child_name(temporary).map_err(unavailable)?;
    let mut file = create_private_state_child(&directory, temporary_name).map_err(unavailable)?;
    let staged = (|| {
        file.write_all(generation.as_bytes()).map_err(unavailable)?;
        file.write_all(b"\n").map_err(unavailable)?;
        file.sync_all().map_err(unavailable)
    })();
    if let Err(error) = staged {
        return match discard_owned_temporary(&directory, temporary_name, &file) {
            Ok(()) => Err(error),
            Err(cleanup) => Err(unavailable(format!(
                "{error}; temporary-file cleanup was not acknowledged: {cleanup}"
            ))),
        };
    }
    // After rename is attempted the outcome may already be publication. Never
    // delete by either name or handle on this side of that boundary: the owner
    // reconciler must inspect the pointer and retain a possibly-active generation.
    replace_owned_temporary(
        &directory,
        temporary_name,
        child_name(pointer).map_err(unavailable)?,
        &file,
    )
    .map_err(unavailable)
}

fn child_name(path: &Path) -> io::Result<&str> {
    path.file_name()
        .and_then(std::ffi::OsStr::to_str)
        .filter(|name| !name.contains(':'))
        .ok_or_else(|| io::Error::other("invalid private cognitive file name"))
}
