//! Private Windows control files for the existing AuthBus owner boundary.
//!
//! Existing objects are never re-owned or re-permissioned. Native directory
//! handles reject reparses and pin the namespace; files retain full identities.
//! The owner still serializes mutations and publishes the external checkpoint
//! before advancing the database checkpoint.

use crate::AuthBusAuthorityError;
use crate::AuthorityCheckpoint;
use codex_utils_path::PrivateFileAccess;
use codex_utils_path::create_private_state_child;
use codex_utils_path::open_existing_private_state_directory;
use codex_utils_path::open_private_state_child;
use codex_utils_path::read_private_state_child;
use codex_utils_path::replace_private_state_child;
use codex_utils_path::same_file_handles;
use serde::Serialize;
use std::fs::File;
use std::io;
use std::io::Write;
use std::path::Component;
use std::path::Path;

const MAX_CONTROL_BYTES: u64 = 4096;

pub(crate) fn private_parent(path: &Path) -> io::Result<File> {
    if !path.is_absolute()
        || path
            .components()
            .any(|part| matches!(part, Component::ParentDir))
    {
        return Err(unsafe_file());
    }
    leaf_name(path)?;
    open_existing_private_state_directory(path.parent().ok_or_else(unsafe_file)?)
}

fn leaf_name(path: &Path) -> io::Result<&str> {
    let name = path
        .file_name()
        .and_then(|name| name.to_str())
        .ok_or_else(unsafe_file)?;
    if name
        .chars()
        .any(|c| c.is_control() || ":/\\<>\"|?*".contains(c))
        || name.ends_with(['.', ' '])
        || name.encode_utf16().count() > 240
    {
        return Err(unsafe_file());
    }
    Ok(name)
}

pub(crate) fn separate_parents(
    database: &Path,
    checkpoint: &Path,
) -> Result<[File; 2], AuthBusAuthorityError> {
    let database = private_parent(database).map_err(storage)?;
    let checkpoint = private_parent(checkpoint).map_err(storage)?;
    if same_file_handles(&database, &checkpoint).map_err(storage)? {
        return Err(AuthBusAuthorityError::UnsafeCheckpoint);
    }
    Ok([database, checkpoint])
}

pub(crate) fn create_control(path: &Path) -> io::Result<File> {
    let directory = private_parent(path)?;
    create_private_state_child(&directory, leaf_name(path)?)
}

pub(crate) fn sync_parent(path: &Path) -> Result<(), AuthBusAuthorityError> {
    private_parent(path)
        .and_then(|directory| directory.sync_all())
        .map_err(storage)
}

pub(crate) fn prepare_database(path: &Path) -> Result<(), AuthBusAuthorityError> {
    let file = create_control(path).map_err(storage)?;
    file.sync_all().map_err(storage)?;
    sync_parent(path)
}

pub(crate) fn validate_database(path: &Path) -> Result<(), AuthBusAuthorityError> {
    validate_database_entries(path, /*require_companions*/ true)
}

pub(crate) fn validate_existing_database(path: &Path) -> Result<(), AuthBusAuthorityError> {
    validate_database_entries(path, /*require_companions*/ false)
}

fn validate_database_entries(
    path: &Path,
    require_companions: bool,
) -> Result<(), AuthBusAuthorityError> {
    let directory = private_parent(path).map_err(storage)?;
    let name = leaf_name(path).map_err(storage)?;
    for suffix in ["", "-wal", "-shm"] {
        match open_private_state_child(
            &directory,
            &format!("{name}{suffix}"),
            PrivateFileAccess::Read,
        ) {
            Ok(_) => {}
            Err(error)
                if !suffix.is_empty()
                    && !require_companions
                    && error.kind() == io::ErrorKind::NotFound => {}
            Err(error) => return Err(storage(error)),
        }
    }
    Ok(())
}

pub(crate) fn validate_checkpoint(
    checkpoint: &Path,
    database: &Path,
) -> Result<(), AuthBusAuthorityError> {
    let _parents = separate_parents(database, checkpoint)?;
    read_private(checkpoint)?;
    Ok(())
}

pub(crate) fn assert_lease(
    retained: &File,
    path: &Path,
    payload: &[u8],
    parent: &File,
) -> Result<(), AuthBusAuthorityError> {
    let check = || -> io::Result<()> {
        let directory = private_parent(path)?;
        if !same_file_handles(&directory, parent)? {
            return Err(unsafe_file());
        }
        let (named, bytes) =
            read_private_state_child(&directory, leaf_name(path)?, MAX_CONTROL_BYTES)?;
        if !same_file_handles(retained, &named)? || bytes != payload {
            return Err(unsafe_file());
        }
        Ok(())
    };
    check().map_err(|_| AuthBusAuthorityError::WriterLeaseLost)
}

pub(crate) fn read_private(path: &Path) -> Result<Vec<u8>, AuthBusAuthorityError> {
    let directory = private_parent(path).map_err(storage)?;
    let (_, bytes) = read_private_state_child(
        &directory,
        leaf_name(path).map_err(storage)?,
        MAX_CONTROL_BYTES,
    )
    .map_err(storage)?;
    Ok(bytes)
}

#[derive(Serialize)]
struct CheckpointDocument<'a> {
    schema_version: u32,
    owner_id: &'a str,
    generation: u64,
    digest: String,
}

pub(crate) fn write_checkpoint(
    path: &Path,
    owner_id: &str,
    checkpoint: AuthorityCheckpoint,
    replace: bool,
) -> Result<(), AuthBusAuthorityError> {
    if checkpoint.generation == 0 || checkpoint.digest.is_zero() {
        return Err(AuthBusAuthorityError::UnsafeCheckpoint);
    }
    let payload = serde_json::to_vec(&CheckpointDocument {
        schema_version: 1,
        owner_id,
        generation: checkpoint.generation,
        digest: checkpoint.digest.to_string(),
    })
    .map_err(|_| AuthBusAuthorityError::UnsafeCheckpoint)?;
    if payload.len() as u64 > MAX_CONTROL_BYTES {
        return Err(AuthBusAuthorityError::UnsafeCheckpoint);
    }
    let directory = private_parent(path).map_err(storage)?;
    let name = leaf_name(path).map_err(storage)?;
    let staged_name = if replace {
        format!(
            ".{name}.{}.{}.tmp",
            std::process::id(),
            checkpoint.generation
        )
    } else {
        name.to_owned()
    };
    let mut file = create_private_state_child(&directory, &staged_name).map_err(|error| {
        if error.kind() == io::ErrorKind::AlreadyExists {
            AuthBusAuthorityError::AlreadyExists
        } else {
            storage(error)
        }
    })?;
    let result = (|| {
        file.write_all(&payload).map_err(storage)?;
        file.sync_all().map_err(storage)?;
        if replace {
            replace_private_state_child(&directory, &staged_name, name).map_err(storage)?;
        }
        directory.sync_all().map_err(storage)
    })();
    if replace && result.is_err() {
        // Initial publication is retained after uncertain durability.
        // After replacement, only the obsolete staging name may be removed.
        // A possibly-published checkpoint is retained for normal reconciliation.
        let _ = std::fs::remove_file(path.with_file_name(&staged_name));
    }
    result
}

fn unsafe_file() -> io::Error {
    io::Error::new(
        io::ErrorKind::PermissionDenied,
        "AuthBus control file identity is unsafe",
    )
}

fn storage(error: io::Error) -> AuthBusAuthorityError {
    AuthBusAuthorityError::Storage(error.to_string())
}
