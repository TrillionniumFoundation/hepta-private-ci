//! Read-only existing identities for bounded cold recovery.
//!
//! These handles never create or repair a source. Their observations are not
//! current-cut authentication or an independent writer fence.

use super::HandleKind;
use super::child_path;
use super::directory;
use super::final_path;
use super::open_existing_private_state_directory;
use super::unsafe_state;
use super::validate_handle;
use std::ffi::OsStr;
use std::fs::File;
use std::fs::OpenOptions;
use std::io;
use std::os::windows::fs::OpenOptionsExt;
use std::os::windows::io::AsRawHandle;
use std::path::Component;
use std::path::Path;
use std::path::Prefix;
use std::ptr;
use windows_sys::Win32::Foundation::HANDLE;
use windows_sys::Win32::Storage::FileSystem::FILE_DISPOSITION_INFO;
use windows_sys::Win32::Storage::FileSystem::FILE_FLAG_OPEN_REPARSE_POINT;
use windows_sys::Win32::Storage::FileSystem::FILE_SHARE_READ;
use windows_sys::Win32::Storage::FileSystem::FileDispositionInfo;
use windows_sys::Win32::Storage::FileSystem::GetDriveTypeW;
use windows_sys::Win32::Storage::FileSystem::GetVolumeInformationByHandleW;
use windows_sys::Win32::Storage::FileSystem::SetFileInformationByHandle;

// GetDriveTypeW's DRIVE_FIXED result (WinBase.h / windows-sys WindowsProgramming).
const DRIVE_FIXED: u32 = 3;

pub use super::snapshot::PrivateStateSnapshot;

/// Retain an existing private directory with the write right needed for a real
/// directory flush. Missing paths and unsafe descriptors are never repaired.
pub fn open_existing_private_state_directory_for_sync(root: &Path) -> io::Result<File> {
    let file = open_existing_private_state_directory(root)?;
    validate_handle(&file, HandleKind::Directory)?;
    require_local_ntfs(&file)?;
    Ok(file)
}

/// Open one existing private regular child read-only, with no write/delete
/// sharing. Existing live writers cause refusal rather than a sharing fallback.
pub fn open_frozen_private_state_child(directory: &File, name: &str) -> io::Result<File> {
    require_literal_leaf(name)?;
    let before = private_state_directory_snapshot(directory)?;
    let path = child_path(directory, name)?;
    let file = OpenOptions::new()
        .read(true)
        .share_mode(FILE_SHARE_READ)
        .custom_flags(FILE_FLAG_OPEN_REPARSE_POINT)
        .open(&path)?;
    validate_handle(&file, HandleKind::File)?;
    let opened = final_path(&file)?;
    if opened.parent() != path.parent()
        || opened.file_name() != path.file_name()
        || private_state_directory_snapshot(directory)? != before
    {
        return Err(unsafe_state(
            "recovery child changed its retained namespace",
        ));
    }
    Ok(file)
}

/// Create a new private materialization leaf. An occupied name is always a
/// failure; this never opens, truncates, repairs or adopts existing state.
pub fn create_new_private_state_child(directory: &File, name: &str) -> io::Result<File> {
    require_literal_leaf(name)?;
    validate_handle(directory, HandleKind::Directory)?;
    require_local_ntfs(directory)?;
    let file = super::create_private_state_child(directory, name)?;
    validate_handle(directory, HandleKind::Directory)?;
    Ok(file)
}

fn require_literal_leaf(name: &str) -> io::Result<()> {
    if name.is_empty()
        || name.encode_utf16().count() > 255
        || matches!(name, "." | "..")
        || (name.ends_with('.') || name.ends_with(' '))
        || name
            .chars()
            .any(|character| matches!(character, '\0' | '/' | '\\' | ':'))
    {
        return Err(unsafe_state(
            "recovery child must be one literal normal leaf",
        ));
    }
    Ok(())
}

/// Observe a retained private directory without changing its permissions.
pub fn private_state_directory_snapshot(file: &File) -> io::Result<PrivateStateSnapshot> {
    snapshot(file, HandleKind::Directory)
}

/// Observe a retained private regular file without changing its permissions.
pub fn private_state_file_snapshot(file: &File) -> io::Result<PrivateStateSnapshot> {
    snapshot(file, HandleKind::File)
}

fn require_local_ntfs(file: &File) -> io::Result<()> {
    let path = final_path(file)?;
    let drive = match path.components().next() {
        Some(Component::Prefix(prefix)) => match prefix.kind() {
            Prefix::Disk(drive) | Prefix::VerbatimDisk(drive) => drive,
            _ => return Err(unsafe_state("recovery requires a local NTFS volume")),
        },
        _ => return Err(unsafe_state("recovery requires an absolute disk path")),
    };
    let root = [u16::from(drive), u16::from(b':'), u16::from(b'\\'), 0];
    // The real handle's filesystem and its resolved drive must both qualify.
    // A UNC or mapped network drive never becomes a local recovery source.
    if unsafe { GetDriveTypeW(root.as_ptr()) } != DRIVE_FIXED {
        return Err(unsafe_state("recovery requires a fixed local volume"));
    }
    let mut filesystem = [0_u16; 32];
    let result = unsafe {
        GetVolumeInformationByHandleW(
            file.as_raw_handle() as HANDLE,
            ptr::null_mut(),
            0,
            ptr::null_mut(),
            ptr::null_mut(),
            ptr::null_mut(),
            filesystem.as_mut_ptr(),
            filesystem.len() as u32,
        )
    };
    if result == 0 {
        return Err(io::Error::last_os_error());
    }
    let length = filesystem
        .iter()
        .position(|unit| *unit == 0)
        .unwrap_or(filesystem.len());
    if !String::from_utf16_lossy(&filesystem[..length]).eq_ignore_ascii_case("NTFS") {
        return Err(unsafe_state("recovery requires the retained NTFS object"));
    }
    Ok(())
}

fn snapshot(file: &File, kind: HandleKind) -> io::Result<PrivateStateSnapshot> {
    validate_handle(file, kind)?;
    require_local_ntfs(file)?;
    let observed = super::snapshot::private_state_snapshot(file)?;
    validate_handle(file, kind)?;
    Ok(observed)
}

/// Opens a source child relative to the retained parent, denying write/delete
/// sharing. All clones must be dropped before a writer can acquire the source.
pub fn open_private_recovery_source(parent: &File, name: &OsStr) -> io::Result<File> {
    validate_handle(parent, HandleKind::Directory)?;
    let file = directory::open_recovery_child(parent, name, /*create*/ false)?;
    validate_handle(&file, HandleKind::File)?;
    Ok(file)
}

/// Creates a new private copy relative to the retained parent. Existing files
/// are never opened, overwritten, truncated, re-owned, or re-permissioned.
pub fn create_private_recovery_copy(parent: &File, name: &OsStr) -> io::Result<File> {
    validate_handle(parent, HandleKind::Directory)?;
    let file = directory::open_recovery_child(parent, name, /*create*/ true)?;
    if let Err(error) = validate_handle(&file, HandleKind::File) {
        // FILE_CREATE has already made our entry. Retain ownership through
        // validation failure and delete that exact new object, never a name.
        discard_private_recovery_copy(&file)?;
        return Err(error);
    }
    Ok(file)
}

/// Creates a new private staging file for a retained-owner write-through
/// publication. This file alone permits delete sharing so its name can be
/// published while its handle remains owned; it still denies writer sharing.
pub fn create_private_publication_staging(parent: &File, name: &OsStr) -> io::Result<File> {
    validate_handle(parent, HandleKind::Directory)?;
    let file = directory::open_publication_child(parent, name)?;
    if let Err(error) = validate_handle(&file, HandleKind::File) {
        discard_private_recovery_copy(&file)?;
        return Err(error);
    }
    Ok(file)
}

/// Deletes only an owned create-new copy through its retained DELETE handle.
/// This never resolves a pathname during cleanup; the last handle closes it.
pub fn discard_private_recovery_copy(file: &File) -> io::Result<()> {
    let information = FILE_DISPOSITION_INFO { DeleteFile: 1 };
    // SAFETY: this fixed-size information buffer and owned handle remain live
    // throughout the synchronous call. A source read-only handle lacks DELETE.
    let result = unsafe {
        SetFileInformationByHandle(
            file.as_raw_handle() as HANDLE,
            FileDispositionInfo,
            (&information as *const FILE_DISPOSITION_INFO).cast(),
            std::mem::size_of::<FILE_DISPOSITION_INFO>() as u32,
        )
    };
    if result == 0 {
        return Err(io::Error::last_os_error());
    }
    Ok(())
}

#[cfg(test)]
#[path = "private_state_windows_recovery_tests.rs"]
mod tests;
