//! Create a private candidate from content-qualified retained source handles.
//! This is neither activation nor a current-cut or writer-fence authority.

use super::super::SqliteConfig;
use super::ExistingSqliteRecoveryGuard;
use super::RetainedObject;
use super::RetainedOptionalObject;
use super::SqliteRecoveryError;
use super::content;
use super::identity;
use codex_utils_path::PrivateFileAccess;
use codex_utils_path::create_private_state_child;
use codex_utils_path::open_existing_private_state_directory;
use codex_utils_path::open_private_state_child;
use codex_utils_path::private_state_child_exists;
use std::ffi::OsStr;
use std::fs::File;
use std::io::Write;
use std::path::Path;
use windows_sys::Win32::Globalization::CSTR_EQUAL;
use windows_sys::Win32::Globalization::CSTR_GREATER_THAN;
use windows_sys::Win32::Globalization::CSTR_LESS_THAN;
use windows_sys::Win32::Globalization::CompareStringOrdinal;

pub(in crate::sqlite_recovery) fn materialize(
    config: &SqliteConfig,
    guard: &ExistingSqliteRecoveryGuard,
    target: &Path,
) -> Result<(), SqliteRecoveryError> {
    config.require_recovery_parent(target)?;
    if target == guard.inner.database_path {
        return Err(SqliteRecoveryError::Indeterminate);
    }
    let suffixes = ["", "-wal", "-shm", "-journal"];
    let mut names = Vec::new();
    for suffix in suffixes {
        let candidate = super::super::sqlite_sidecar_path(target, suffix);
        let name = super::file_name(&candidate)?;
        // No candidate component may use any source component's name, including
        // absent sidecars. Use Windows ordinal case comparison for this check.
        for source_suffix in suffixes {
            let source =
                super::super::sqlite_sidecar_path(&guard.inner.database_path, source_suffix);
            if same_name(name, super::file_name(&source)?)? {
                return Err(SqliteRecoveryError::Indeterminate);
            }
        }
        names.push(
            name.to_str()
                .ok_or(SqliteRecoveryError::Indeterminate)?
                .to_owned(),
        );
    }
    guard.revalidate_for(config)?;
    let database = retained_bytes(&guard.inner.database, /*allow_empty*/ false)?;
    let wal = optional_bytes(&guard.inner.sidecars[0])?;
    let journal = optional_bytes(&guard.inner.sidecars[2])?;
    // SHM stays in the guard's fingerprint budget, but is never copied.
    let total = [
        Some(database.as_slice()),
        wal.as_deref(),
        journal.as_deref(),
    ]
    .into_iter()
    .flatten()
    .try_fold(0_u64, |total, bytes| {
        total.checked_add(u64::try_from(bytes.len()).ok()?)
    })
    .ok_or(SqliteRecoveryError::Unavailable)?;
    if total > content::MAX_COPY_BUNDLE_BYTES {
        return Err(SqliteRecoveryError::Unavailable);
    }
    let directory = open_existing_private_state_directory(config.home())
        .map_err(super::super::indeterminate)?;
    super::require_private_directory(&directory)?;
    if identity::file_id(&directory)? != identity::file_id(&guard.inner.parent.descriptor)? {
        return Err(SqliteRecoveryError::Indeterminate);
    }
    guard.revalidate_for(config)?;
    for name in &names {
        if private_state_child_exists(&directory, name).map_err(super::super::indeterminate)? {
            return Err(SqliteRecoveryError::Indeterminate);
        }
    }
    let bundles = [
        Some(database.as_slice()),
        wal.as_deref(),
        None,
        journal.as_deref(),
    ];
    let mut created: Vec<(usize, File)> = Vec::new();
    for (index, bytes) in bundles.iter().enumerate() {
        let Some(bytes) = bytes else { continue };
        let mut file = create_private_state_child(&directory, &names[index])
            .map_err(super::super::indeterminate)?;
        super::require_private_created_file(&file)?;
        file.write_all(bytes).map_err(super::super::indeterminate)?;
        file.sync_all().map_err(super::super::indeterminate)?;
        super::require_private_created_file(&file)?;
        created.push((index, file));
    }
    // Keep all created handles until their names and private ownership have
    // been checked. Failure leaves an unqualified private candidate; deleting
    // a path here could remove a replacement rather than our retained object.
    for (index, file) in &created {
        let named = open_private_state_child(&directory, &names[*index], PrivateFileAccess::Read)
            .map_err(super::super::indeterminate)?;
        if identity::file_id(&named)? != identity::file_id(file)? {
            return Err(SqliteRecoveryError::Indeterminate);
        }
        super::require_private_created_file(&named)?;
    }
    for (index, bytes) in bundles.iter().enumerate() {
        if bytes.is_none()
            && private_state_child_exists(&directory, &names[index])
                .map_err(super::super::indeterminate)?
        {
            return Err(SqliteRecoveryError::Indeterminate);
        }
    }
    directory.sync_all().map_err(super::super::indeterminate)
}

fn retained_bytes(
    object: &RetainedObject,
    allow_empty: bool,
) -> Result<Vec<u8>, SqliteRecoveryError> {
    let length = object.snapshot.length;
    if (!allow_empty && length == 0) || length > content::MAX_FILE_BYTES {
        return Err(SqliteRecoveryError::Unavailable);
    }
    let length = usize::try_from(length).map_err(|_| SqliteRecoveryError::Unavailable)?;
    let mut bytes = vec![0; length];
    object
        .read_exact_at(&mut bytes, /*offset*/ 0)
        .map_err(super::super::indeterminate)?;
    object.verify_copied_bytes(&bytes)?;
    Ok(bytes)
}

fn optional_bytes(object: &RetainedOptionalObject) -> Result<Option<Vec<u8>>, SqliteRecoveryError> {
    match object {
        RetainedOptionalObject::Absent(_) => Ok(None),
        RetainedOptionalObject::Present(object) => {
            retained_bytes(object, /*allow_empty*/ true).map(Some)
        }
    }
}

fn same_name(left: &OsStr, right: &OsStr) -> Result<bool, SqliteRecoveryError> {
    let left = super::validate_name(left)?;
    let right = super::validate_name(right)?;
    let left_len = i32::try_from(left.len()).map_err(|_| SqliteRecoveryError::Indeterminate)?;
    let right_len = i32::try_from(right.len()).map_err(|_| SqliteRecoveryError::Indeterminate)?;
    // SAFETY: both buffers contain the specified live UTF-16 units. A zero
    // result is an API error and never authorizes an otherwise ambiguous name.
    match unsafe { CompareStringOrdinal(left.as_ptr(), left_len, right.as_ptr(), right_len, 1) } {
        CSTR_EQUAL => Ok(true),
        CSTR_LESS_THAN | CSTR_GREATER_THAN => Ok(false),
        _ => Err(SqliteRecoveryError::Indeterminate),
    }
}
