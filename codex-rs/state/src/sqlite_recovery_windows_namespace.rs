//! Local fixed-NTFS namespace admission through retained ancestor handles.

use super::ObjectKind;
use super::SqliteRecoveryError;
use super::handles;
use super::identity;
use std::ffi::OsStr;
use std::fs::File;
use std::os::windows::ffi::OsStrExt;
use std::path::Component;
use std::path::Path;
use std::path::PathBuf;
use std::path::Prefix;
use windows_sys::Win32::Storage::FileSystem::GetDriveTypeW;
use windows_sys::Win32::System::WindowsProgramming::DRIVE_FIXED;

pub(in crate::sqlite_recovery) fn same_directory_spelling(
    requested: &Path,
    configured: &Path,
) -> bool {
    // AbsolutePathBuf removes the verbatim drive prefix returned by
    // canonicalize(). Compare that spelling only; every remaining component
    // must still match before retained-handle identity checks can run.
    let mut requested = requested.components();
    let mut configured = configured.components();
    let (Some(Component::Prefix(left)), Some(Component::Prefix(right))) =
        (requested.next(), configured.next())
    else {
        return false;
    };
    match (left.kind(), right.kind()) {
        (
            Prefix::Disk(left) | Prefix::VerbatimDisk(left),
            Prefix::Disk(right) | Prefix::VerbatimDisk(right),
        ) => left == right && requested.eq(configured),
        _ => false,
    }
}

pub(in crate::sqlite_recovery) fn file_name(path: &Path) -> Result<&OsStr, SqliteRecoveryError> {
    let name = path.file_name().ok_or(SqliteRecoveryError::Indeterminate)?;
    validate_name(name)?;
    Ok(name)
}

pub(in crate::sqlite_recovery) fn validate_name(
    name: &OsStr,
) -> Result<Vec<u16>, SqliteRecoveryError> {
    let units: Vec<_> = name.encode_wide().collect();
    let base = name
        .to_string_lossy()
        .split('.')
        .next()
        .unwrap_or_default()
        .to_ascii_uppercase();
    let reserved = matches!(base.as_str(), "CON" | "PRN" | "AUX" | "NUL" | "CLOCK$")
        || base
            .strip_prefix("COM")
            .or_else(|| base.strip_prefix("LPT"))
            .is_some_and(|suffix| {
                matches!(suffix.as_bytes(), [b'1'..=b'9']) || matches!(suffix, "¹" | "²" | "³")
            });
    if reserved
        || units.is_empty()
        || units.iter().any(|unit| matches!(*unit, 0 | 47 | 58 | 92))
        || units == [46]
        || units == [46, 46]
        || matches!(units.last(), Some(32 | 46))
        || units.len() > (u16::MAX as usize / 2)
    {
        return Err(SqliteRecoveryError::Indeterminate);
    }
    Ok(units)
}

pub(super) fn open_home(home: &Path) -> Result<(Vec<File>, File), SqliteRecoveryError> {
    let mut components = home.components();
    let drive = match components.next() {
        Some(Component::Prefix(prefix)) => match prefix.kind() {
            Prefix::Disk(drive) | Prefix::VerbatimDisk(drive) => drive,
            _ => return Err(SqliteRecoveryError::Indeterminate),
        },
        _ => return Err(SqliteRecoveryError::Indeterminate),
    };
    if !matches!(components.next(), Some(Component::RootDir)) {
        return Err(SqliteRecoveryError::Indeterminate);
    }
    let drive_root = [u16::from(drive), u16::from(b':'), u16::from(b'\\'), 0];
    // SAFETY: the exact drive root is NUL terminated. Mapped network and
    // removable drives do not qualify for this retained local backend.
    if unsafe { GetDriveTypeW(drive_root.as_ptr()) } != DRIVE_FIXED {
        return Err(SqliteRecoveryError::Indeterminate);
    }
    let root = PathBuf::from(format!(r"\\?\{}:\", char::from(drive)));
    let mut current = handles::open_parent(&root, handles::ParentAccess::Retain)
        .map_err(super::super::indeterminate)?;
    identity::require_local_ntfs(&current)?;
    let mut ancestors = Vec::new();
    for component in components {
        let Component::Normal(name) = component else {
            return Err(SqliteRecoveryError::Indeterminate);
        };
        let next =
            handles::open_directory_child(&current, name).map_err(super::super::indeterminate)?;
        handles::validate_kind(&next, ObjectKind::PrivateDirectory)?;
        identity::file_id(&next)?;
        ancestors.push(current);
        current = next;
    }
    if ancestors.is_empty() {
        return Err(SqliteRecoveryError::Indeterminate);
    }
    Ok((ancestors, current))
}
