//! Exact-object Windows private-state cleanup and publication.
//!
//! Policy, schema, and recovery decisions remain with the product owner. Native
//! APIs and their complete retained-handle identities are shared in this module.

use super::HandleKind;
use super::PrivateFileAccess;
use super::open_private_state_child;
use super::validate_handle;
use std::fs::File;
use std::io;
use std::os::windows::ffi::OsStrExt;
use std::os::windows::io::AsRawHandle;
use std::os::windows::io::FromRawHandle;
use std::path::Path;
use windows_sys::Win32::Foundation::HANDLE;
use windows_sys::Win32::Foundation::INVALID_HANDLE_VALUE;
use windows_sys::Win32::Storage::FileSystem::DELETE;
use windows_sys::Win32::Storage::FileSystem::FILE_DISPOSITION_INFO;
use windows_sys::Win32::Storage::FileSystem::FILE_ID_INFO;
use windows_sys::Win32::Storage::FileSystem::FILE_READ_ATTRIBUTES;
use windows_sys::Win32::Storage::FileSystem::FILE_RENAME_INFO;
use windows_sys::Win32::Storage::FileSystem::FILE_SHARE_READ;
use windows_sys::Win32::Storage::FileSystem::FILE_SHARE_WRITE;
use windows_sys::Win32::Storage::FileSystem::FileDispositionInfo;
use windows_sys::Win32::Storage::FileSystem::FileIdInfo;
use windows_sys::Win32::Storage::FileSystem::FileRenameInfo;
use windows_sys::Win32::Storage::FileSystem::GetFileInformationByHandleEx;
use windows_sys::Win32::Storage::FileSystem::READ_CONTROL;
use windows_sys::Win32::Storage::FileSystem::ReOpenFile;
use windows_sys::Win32::Storage::FileSystem::SetFileInformationByHandle;

/// Marks the exact retained creation object for deletion after checking its name.
///
/// A replaced name or conflicting DELETE handle fails closed. The caller must
/// close its creation handle and flush the parent before claiming durable cleanup.
pub fn discard_owned_private_state_child(
    directory: &File,
    name: &str,
    created: &File,
) -> io::Result<()> {
    let pinned = pin_owned_child(directory, name, created)?;
    let mut disposition = FILE_DISPOSITION_INFO { DeleteFile: 1 };
    // SAFETY: pinned retains DELETE access and a no-delete-sharing pin; the
    // native call consumes exactly the live, correctly sized disposition value.
    if unsafe {
        SetFileInformationByHandle(
            pinned.as_raw_handle() as HANDLE,
            FileDispositionInfo,
            (&mut disposition as *mut FILE_DISPOSITION_INFO).cast(),
            std::mem::size_of::<FILE_DISPOSITION_INFO>() as u32,
        )
    } == 0
    {
        return Err(io::Error::last_os_error());
    }
    Ok(())
}

fn pin_owned_child(directory: &File, name: &str, created: &File) -> io::Result<File> {
    if child_name(Path::new(name))? != name {
        return Err(io::Error::other(
            "temporary name must be one private file component",
        ));
    }
    validate_handle(directory, HandleKind::Directory)?;
    // Reopen the actual object we created, not the current pathname. Denying
    // delete sharing pins this object against concurrent rename/delete while
    // checking the name and marking this exact object for deletion. A preexisting
    // DELETE handle makes this acquisition fail rather than weakening the pin.
    // SAFETY: created retains the CreateFile handle throughout the native call.
    let handle = unsafe {
        ReOpenFile(
            created.as_raw_handle() as HANDLE,
            DELETE | FILE_READ_ATTRIBUTES | READ_CONTROL,
            FILE_SHARE_READ | FILE_SHARE_WRITE,
            /*dwflagsandattributes*/ 0,
        )
    };
    if handle == INVALID_HANDLE_VALUE {
        return Err(io::Error::last_os_error());
    }
    // SAFETY: ReOpenFile returned one new owned handle; transfer it exactly once.
    let pinned = unsafe { File::from_raw_handle(handle as *mut std::ffi::c_void) };
    validate_handle(&pinned, HandleKind::File)?;
    let named = open_private_state_child(directory, name, PrivateFileAccess::Read)?;
    if private_state_handle_identity(&pinned)? != private_state_handle_identity(&named)? {
        return Err(io::Error::other(
            "temporary name no longer identifies this operation's file",
        ));
    }
    Ok(pinned)
}

/// Replaces one private child using the exact retained creation HANDLE.
///
/// The source is pinned against delete/rename, the target is relative to the
/// retained directory, and successful rename is followed by file/directory flush.
/// An error after rename may follow publication; the caller must reconcile it
/// without deleting the potentially published object as compensation.
pub fn replace_owned_private_state_child(
    directory: &File,
    source: &str,
    target: &str,
    created: &File,
) -> io::Result<()> {
    if source == target {
        return Err(io::Error::other(
            "recovery pointer cannot replace its temporary name",
        ));
    }
    if child_name(Path::new(target))? != target {
        return Err(io::Error::other(
            "recovery pointer must be one private file component",
        ));
    }
    // The pin excludes source rename/delete between the check and the operation.
    // The rename itself uses this exact HANDLE, never the source pathname.
    let pinned = pin_owned_child(directory, source, created)?;
    match open_private_state_child(directory, target, PrivateFileAccess::Read) {
        Ok(existing) => drop(existing),
        Err(error) if error.kind() == io::ErrorKind::NotFound => {}
        Err(error) => return Err(error),
    }
    let name: Vec<u16> = std::ffi::OsStr::new(target).encode_wide().collect();
    let name_bytes = name
        .len()
        .checked_mul(std::mem::size_of::<u16>())
        .ok_or_else(|| io::Error::other("recovery pointer name overflow"))?;
    let size = std::mem::size_of::<FILE_RENAME_INFO>()
        .checked_add(name_bytes)
        .and_then(|size| u32::try_from(size).ok())
        .ok_or_else(|| io::Error::other("recovery pointer rename buffer overflow"))?;
    // The locked native type supplies alignment. Trailing allocation contains
    // the complete UTF-16 name and extra zeroed bytes for a terminating NUL.
    let count = (size as usize).div_ceil(std::mem::size_of::<FILE_RENAME_INFO>());
    let mut buffer = vec![std::mem::MaybeUninit::<FILE_RENAME_INFO>::zeroed(); count];
    let information = buffer.as_mut_ptr().cast::<FILE_RENAME_INFO>();
    // SAFETY: the buffer is aligned/sized for the header and full name. Handles
    // stay live; RootDirectory binds the target to the retained private directory.
    if unsafe {
        (*information).Anonymous.ReplaceIfExists = 1;
        (*information).RootDirectory = directory.as_raw_handle() as HANDLE;
        (*information).FileNameLength = name_bytes as u32;
        std::ptr::copy_nonoverlapping(
            name.as_ptr(),
            std::ptr::addr_of_mut!((*information).FileName).cast::<u16>(),
            name.len(),
        );
        SetFileInformationByHandle(
            pinned.as_raw_handle() as HANDLE,
            FileRenameInfo,
            information.cast(),
            size,
        )
    } == 0
    {
        return Err(io::Error::last_os_error());
    }
    let named = open_private_state_child(directory, target, PrivateFileAccess::Read)?;
    if private_state_handle_identity(&named)? != private_state_handle_identity(&pinned)? {
        return Err(io::Error::other(
            "published pointer lost its retained file identity",
        ));
    }
    // Rename success alone is not durable. Both flush errors remain failures.
    created.sync_all()?;
    directory.sync_all()
}

/// Reads the volume serial and complete 128-bit identity from a retained handle.
///
/// Unsupported filesystems fail closed. This identity alone does not establish
/// private ownership, grant writer authority, or validate the file contents.
pub fn private_state_handle_identity(file: &File) -> io::Result<(u64, [u8; 16])> {
    // SAFETY: FILE_ID_INFO contains only integer fields; zero is a valid buffer value.
    let mut identity: FILE_ID_INFO = unsafe { std::mem::zeroed() };
    // SAFETY: file retains the handle and the output buffer has the exact native
    // FILE_ID_INFO size, alignment and lifetime for this synchronous call.
    if unsafe {
        GetFileInformationByHandleEx(
            file.as_raw_handle() as HANDLE,
            FileIdInfo,
            (&mut identity as *mut FILE_ID_INFO).cast(),
            std::mem::size_of::<FILE_ID_INFO>() as u32,
        )
    } == 0
    {
        return Err(io::Error::last_os_error());
    }
    Ok((identity.VolumeSerialNumber, identity.FileId.Identifier))
}

fn child_name(path: &Path) -> io::Result<&str> {
    path.file_name()
        .and_then(std::ffi::OsStr::to_str)
        .filter(|name| !name.contains(':'))
        .ok_or_else(|| io::Error::other("invalid private state child name"))
}
