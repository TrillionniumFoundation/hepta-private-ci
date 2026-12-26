//! Windows private-handle I/O for cognitive recovery publication.
//!
//! Admission, the full current cut, and exclusive writer ownership remain in
//! the caller. Recovery publication uses existing private roots. Ordinary
//! bootstrap creates missing private state; existing ACLs are never repaired.

use std::fs;
use std::fs::File;
use std::io;
use std::path::Component;
use std::path::Path;
use std::path::PathBuf;

use codex_utils_path::PrivateFileAccess;
use codex_utils_path::create_private_state_child;
use codex_utils_path::open_existing_private_state_directory;
use codex_utils_path::open_existing_private_state_directory_for_sync;
use codex_utils_path::open_private_state_child;
use codex_utils_path::open_private_state_directory;
use codex_utils_path::replace_private_state_child;

use super::COGNITIVE_ACTIVE_DB_POINTER;
use super::COGNITIVE_DB_FILENAME;
use super::COGNITIVE_RECOVERED_DB_PREFIX;
use super::CognitiveStoreError;
use super::Read;
use super::Write;
use super::legacy_database_path_if_no_recovered_generation;
use super::unavailable;
use super::valid_recovered_database_filename;
use crate::cognitive_path::canonical_path_without_redirection;

// The host controls the existing ancestor namespace. Validate the nearest
// existing private ancestor, create only its missing descendants, and retain
// all acquired directory pins until the resulting canonical path is checked.
// Existing objects are never re-owned or re-permissioned.
pub(super) fn create_private_directory(path: &Path) -> Result<PathBuf, CognitiveStoreError> {
    if !path.is_absolute()
        || path
            .components()
            .any(|part| matches!(part, Component::CurDir | Component::ParentDir))
    {
        return Err(CognitiveStoreError::Invalid(
            "cognitive root must be an absolute path without traversal".to_string(),
        ));
    }
    let mut missing = Vec::new();
    let mut current = path;
    let first = loop {
        match open_existing_private_state_directory(current) {
            Ok(directory) => break directory,
            Err(error) if error.kind() == io::ErrorKind::NotFound => {
                missing.push(current);
                current = current.parent().ok_or_else(|| {
                    CognitiveStoreError::Invalid(
                        "cognitive root has no existing private ancestor".to_string(),
                    )
                })?;
            }
            Err(error) => return Err(private_directory_error(current, error)),
        }
    };
    let mut pins = vec![first];
    for child in missing.into_iter().rev() {
        pins.push(
            open_private_state_directory(child)
                .map_err(|error| private_directory_error(child, error))?,
        );
    }
    canonical_path_without_redirection(path)
        .map_err(unavailable)?
        .ok_or_else(|| {
            CognitiveStoreError::Invalid(
                "per-agent cognitive root must be canonical and must not traverse a symlink"
                    .to_string(),
            )
        })
}

// The protected native open has already refused admission. Preserve the
// established Invalid classification only for a confirmed redirected path;
// failed inspection retains the original acquisition error and never admits.
fn private_directory_error(path: &Path, error: io::Error) -> CognitiveStoreError {
    for ancestor in path.ancestors() {
        match canonical_path_without_redirection(ancestor) {
            Ok(None) => {
                return CognitiveStoreError::Invalid(
                    "per-agent cognitive root must be canonical and must not traverse a symlink"
                        .to_string(),
                );
            }
            Err(inspect_error) if inspect_error.kind() == io::ErrorKind::NotFound => {}
            Ok(Some(_)) | Err(_) => break,
        }
    }
    unavailable(error)
}

// This is ordinary initialization before the first SQLite pathname open, not
// recovery admission. CREATE_NEW makes a missing main file private at creation;
// an existing file is validated without truncation, ACL repair or byte writes.
pub(super) fn prepare_private_bootstrap_database(
    root: &Path,
    path: &Path,
) -> Result<(), CognitiveStoreError> {
    let name = path
        .file_name()
        .and_then(|value| value.to_str())
        .filter(|value| {
            path.parent() == Some(root)
                && (*value == COGNITIVE_DB_FILENAME || valid_recovered_database_filename(value))
        })
        .ok_or_else(|| {
            CognitiveStoreError::Invalid(
                "cognitive bootstrap database must name a database in the private root".to_string(),
            )
        })?;
    let directory = open_existing_private_state_directory(root).map_err(unavailable)?;
    match create_private_state_child(&directory, name) {
        Ok(file) => {
            file.sync_all().map_err(unavailable)?;
            directory.sync_all().map_err(unavailable)?;
        }
        Err(error) if error.kind() == io::ErrorKind::AlreadyExists => {
            let _file = open_private_state_child(&directory, name, PrivateFileAccess::Write)
                .map_err(unavailable)?;
        }
        Err(error) => return Err(unavailable(error)),
    }
    Ok(())
}

pub(super) fn open_lock_file(root: &Path, name: &str) -> Result<(File, File), CognitiveStoreError> {
    let directory = open_existing_private_state_directory(root).map_err(unavailable)?;
    let file = open_private_state_child(&directory, name, PrivateFileAccess::Create)
        .map_err(unavailable)?;
    // The guard retains the directory as well as the original file-lock handle.
    Ok((file, directory))
}

pub(super) fn sync_recovery_candidate(root: &Path, candidate: &Path) -> io::Result<()> {
    let name = candidate
        .file_name()
        .and_then(|value| value.to_str())
        .filter(|value| {
            candidate.parent() == Some(root) && valid_recovered_database_filename(value)
        })
        .ok_or_else(|| {
            io::Error::new(
                io::ErrorKind::InvalidInput,
                "recovered cognitive database must name a generation in the private root",
            )
        })?;
    let directory = open_existing_private_state_directory_for_sync(root)?;
    let file = open_private_state_child(&directory, name, PrivateFileAccess::Write)?;
    file.sync_all()?;
    directory.sync_all()
}

pub(super) fn resolve_active_database_path(
    root: &Path,
    resolution: super::ActiveDatabaseResolution<'_>,
) -> Result<PathBuf, CognitiveStoreError> {
    let directory = open_existing_private_state_directory(root).map_err(unavailable)?;
    let pointer_file = match open_private_state_child(
        &directory,
        COGNITIVE_ACTIVE_DB_POINTER,
        PrivateFileAccess::Read,
    ) {
        Ok(file) => file,
        Err(error) if error.kind() == io::ErrorKind::NotFound => {
            return legacy_database_path_if_no_recovered_generation(root, resolution);
        }
        Err(error) => return Err(unavailable(error)),
    };

    let mut value = String::new();
    pointer_file
        .take(257)
        .read_to_string(&mut value)
        .map_err(unavailable)?;
    if value.len() > 256 {
        return Err(CognitiveStoreError::Corrupt(
            "cognitive active database pointer exceeds its bound".to_string(),
        ));
    }
    let value = value.trim();
    if !valid_recovered_database_filename(value) {
        return Err(CognitiveStoreError::Corrupt(
            "cognitive active database pointer is invalid".to_string(),
        ));
    }
    let path = root.join(value);
    let canonical = canonical_path_without_redirection(&path)
        .map_err(unavailable)?
        .ok_or_else(|| {
            CognitiveStoreError::Corrupt(
                "cognitive active database target is missing or redirected".to_string(),
            )
        })?;
    if canonical.parent() != Some(root) || canonical != path {
        return Err(CognitiveStoreError::Corrupt(
            "cognitive active database escapes the private root".to_string(),
        ));
    }
    // Validate the selected file under the same retained private directory.
    // This is a filesystem check, not authentication of the database contents.
    let _database = open_private_state_child(&directory, value, PrivateFileAccess::Read)
        .map_err(unavailable)?;
    Ok(path)
}

pub(super) fn publish_active_database(
    root: &Path,
    database: &Path,
) -> Result<(), CognitiveStoreError> {
    if database.parent() != Some(root) {
        return Err(CognitiveStoreError::Invalid(
            "recovered cognitive database must remain in the private root".to_string(),
        ));
    }
    let file_name = database
        .file_name()
        .and_then(|value| value.to_str())
        .filter(|value| valid_recovered_database_filename(value))
        .ok_or_else(|| {
            CognitiveStoreError::Invalid(
                "recovered cognitive database has an invalid generation name".to_string(),
            )
        })?;
    let generation = file_name
        .strip_prefix(COGNITIVE_RECOVERED_DB_PREFIX)
        .and_then(|value| value.strip_suffix(".sqlite3"))
        .unwrap_or("invalid");
    let temporary_name = format!(
        "{COGNITIVE_ACTIVE_DB_POINTER}.tmp-{}-{}",
        std::process::id(),
        &generation[..generation.len().min(16)]
    );
    let directory = open_existing_private_state_directory_for_sync(root).map_err(unavailable)?;
    let _database = open_private_state_child(&directory, file_name, PrivateFileAccess::Read)
        .map_err(unavailable)?;
    let mut file = create_private_state_child(&directory, &temporary_name).map_err(unavailable)?;

    let result = (|| {
        file.write_all(file_name.as_bytes()).map_err(unavailable)?;
        file.write_all(b"\n").map_err(unavailable)?;
        file.sync_all().map_err(unavailable)?;
        replace_private_state_child(&directory, &temporary_name, COGNITIVE_ACTIVE_DB_POINTER)
            .map_err(unavailable)?;
        directory.sync_all().map_err(unavailable)?;
        Ok(())
    })();
    if result.is_err() {
        let _ = fs::remove_file(root.join(&temporary_name));
    }
    result
}

// Validate the existing database after SQLite work without creating objects or
// changing their owner, ACL, or bytes.
pub(super) fn verify_database_file(path: &Path) -> Result<(), CognitiveStoreError> {
    let root = path
        .parent()
        .ok_or_else(|| unavailable("cognitive database has no parent"))?;
    let name = path
        .file_name()
        .and_then(|name| name.to_str())
        .ok_or_else(|| unavailable("cognitive database has no normal UTF-8 filename"))?;
    let directory = open_existing_private_state_directory(root).map_err(unavailable)?;
    let _file =
        open_private_state_child(&directory, name, PrivateFileAccess::Read).map_err(unavailable)?;
    Ok(())
}

#[cfg(test)]
#[path = "cognitive_store_windows_tests.rs"]
mod tests;
