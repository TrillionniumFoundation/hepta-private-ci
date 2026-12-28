//! Flush an existing Windows owner file while retaining its read-only evidence.
//!
//! This is a same-file barrier under the caller's existing owner/observation
//! fences. It does not create state, repair permissions or qualify directory
//! durability, parent ownership, or protection against other same-owner writers.

use std::fs::File;
use std::fs::OpenOptions;
use std::os::windows::fs::MetadataExt;
use std::os::windows::fs::OpenOptionsExt;
use std::path::Path;

use super::ArtifactOwnerHostError;
use super::verify_owner_file;

const FILE_SHARE_READ: u32 = 0x0000_0001;
const FILE_SHARE_WRITE: u32 = 0x0000_0002;
const FILE_FLAG_OPEN_REPARSE_POINT: u32 = 0x0020_0000;
const FILE_ATTRIBUTE_REPARSE_POINT: u32 = 0x0000_0400;
const SECURITY_IDENTIFICATION: u32 = 0x0001_0000;

pub(super) fn sync(file: &File, path: &Path) -> Result<(), ArtifactOwnerHostError> {
    verify_owner_file(file, path)?;
    let canonical = codex_utils_path::canonical_existing_path_without_reparse(path)
        .map_err(|_| ArtifactOwnerHostError::PathBoundary)?;
    let mut options = OpenOptions::new();
    options
        .read(/*read*/ true)
        .share_mode(FILE_SHARE_READ | FILE_SHARE_WRITE)
        .custom_flags(FILE_FLAG_OPEN_REPARSE_POINT)
        .security_qos_flags(SECURITY_IDENTIFICATION);

    // Retain the actual named file without delete sharing before requesting
    // write access. Existing sharing restrictions remain failures, never a
    // reason to close the evidence handle or retry with weaker sharing.
    let named = options
        .open(path)
        .map_err(|_| ArtifactOwnerHostError::Indeterminate)?;
    verify_same_file(file, &named, path, &canonical)?;

    // FlushFileBuffers requires write access. Neither open may create,
    // truncate or replace the record, and no bytes are written through this
    // handle. The original read-only handle remains live throughout.
    let flushing = options
        .clone()
        .write(/*write*/ true)
        .open(path)
        .map_err(|_| ArtifactOwnerHostError::Indeterminate)?;
    verify_same_file(file, &flushing, path, &canonical)?;
    flushing
        .sync_all()
        .map_err(|_| ArtifactOwnerHostError::Indeterminate)?;
    verify_same_file(file, &flushing, path, &canonical)?;
    verify_same_file(file, &named, path, &canonical)?;

    // Independently reopen the current name after the flush. A path check or
    // equal bytes alone cannot establish that it still names the held object.
    let after = options
        .open(path)
        .map_err(|_| ArtifactOwnerHostError::Indeterminate)?;
    verify_same_file(file, &after, path, &canonical)
}

fn verify_same_file(
    original: &File,
    observed: &File,
    path: &Path,
    canonical: &Path,
) -> Result<(), ArtifactOwnerHostError> {
    verify_owner_file(original, path)?;
    verify_owner_file(observed, path)?;
    for file in [original, observed] {
        let metadata = file
            .metadata()
            .map_err(|_| ArtifactOwnerHostError::Indeterminate)?;
        if !metadata.is_file() || metadata.file_attributes() & FILE_ATTRIBUTE_REPARSE_POINT != 0 {
            return Err(ArtifactOwnerHostError::PathBoundary);
        }
    }
    if !codex_utils_path::same_file_handles(original, observed)
        .map_err(|_| ArtifactOwnerHostError::Indeterminate)?
    {
        return Err(ArtifactOwnerHostError::PathBoundary);
    }
    if codex_utils_path::canonical_existing_path_without_reparse(path)
        .map_err(|_| ArtifactOwnerHostError::PathBoundary)?
        != canonical
    {
        return Err(ArtifactOwnerHostError::PathBoundary);
    }
    Ok(())
}
