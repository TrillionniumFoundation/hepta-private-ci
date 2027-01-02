//! Windows handle operations used only by the retained recovery backend.
//!
//! Every child is opened relative to a retained directory handle. Reparse
//! points are opened as objects and then rejected. The asynchronous read
//! handle uses explicit OVERLAPPED offsets, never a shared file cursor.

use super::ObjectKind;
use super::SqliteRecoveryError;
use std::ffi::OsStr;
use std::fs::File;
use std::io;
use std::os::windows::ffi::OsStrExt;
use std::os::windows::io::AsRawHandle;
use std::os::windows::io::FromRawHandle;
use std::os::windows::io::OwnedHandle;
use std::path::Path;
use windows_sys::Wdk::Foundation::OBJECT_ATTRIBUTES;
use windows_sys::Wdk::Storage::FileSystem::FILE_CREATE;
use windows_sys::Wdk::Storage::FileSystem::FILE_DIRECTORY_FILE;
use windows_sys::Wdk::Storage::FileSystem::FILE_NON_DIRECTORY_FILE;
use windows_sys::Wdk::Storage::FileSystem::FILE_OPEN;
use windows_sys::Wdk::Storage::FileSystem::FILE_OPEN_REPARSE_POINT;
use windows_sys::Wdk::Storage::FileSystem::FILE_SYNCHRONOUS_IO_NONALERT;
use windows_sys::Wdk::Storage::FileSystem::NtCreateFile;
use windows_sys::Win32::Foundation::ERROR_IO_PENDING;
use windows_sys::Win32::Foundation::GetLastError;
use windows_sys::Win32::Foundation::HANDLE;
use windows_sys::Win32::Foundation::INVALID_HANDLE_VALUE;
use windows_sys::Win32::Foundation::UNICODE_STRING;
use windows_sys::Win32::Security::SECURITY_DESCRIPTOR;
use windows_sys::Win32::Storage::FileSystem::FILE_ATTRIBUTE_NORMAL;
use windows_sys::Win32::Storage::FileSystem::FILE_ATTRIBUTE_REPARSE_POINT;
use windows_sys::Win32::Storage::FileSystem::FILE_GENERIC_READ;
use windows_sys::Win32::Storage::FileSystem::FILE_GENERIC_WRITE;
use windows_sys::Win32::Storage::FileSystem::FILE_LIST_DIRECTORY;
use windows_sys::Win32::Storage::FileSystem::FILE_READ_ATTRIBUTES;
use windows_sys::Win32::Storage::FileSystem::FILE_SHARE_DELETE;
use windows_sys::Win32::Storage::FileSystem::FILE_SHARE_READ;
use windows_sys::Win32::Storage::FileSystem::FILE_SHARE_WRITE;
use windows_sys::Win32::Storage::FileSystem::FILE_TRAVERSE;
use windows_sys::Win32::Storage::FileSystem::FILE_TYPE_DISK;
use windows_sys::Win32::Storage::FileSystem::GetFileType;
use windows_sys::Win32::Storage::FileSystem::READ_CONTROL;
use windows_sys::Win32::Storage::FileSystem::ReadFile;
use windows_sys::Win32::Storage::FileSystem::SYNCHRONIZE;
use windows_sys::Win32::System::IO::GetOverlappedResult;
use windows_sys::Win32::System::IO::IO_STATUS_BLOCK;
use windows_sys::Win32::System::IO::OVERLAPPED;
use windows_sys::Win32::System::Threading::CreateEventW;

#[derive(Clone, Copy)]
pub(super) enum ParentAccess {
    Retain,
    Flush,
}

const STATUS_OBJECT_NAME_COLLISION: i32 = 0xc000_0035_u32 as i32;
const STATUS_OBJECT_NAME_NOT_FOUND: i32 = 0xc000_0034_u32 as i32;
const STATUS_OBJECT_PATH_NOT_FOUND: i32 = 0xc000_003a_u32 as i32;

pub(super) fn raw(file: &File) -> HANDLE {
    file.as_raw_handle()
}

fn invalid() -> io::Error {
    io::Error::new(
        io::ErrorKind::InvalidInput,
        "invalid retained Windows filename",
    )
}

fn child_name(name: &OsStr) -> io::Result<Vec<u16>> {
    super::windows_recovery::validate_name(name).map_err(|_| invalid())
}

fn absolute_name(path: &Path) -> io::Result<Vec<u16>> {
    use std::path::Component;
    use std::path::Prefix;
    if !matches!(path.components().next(), Some(Component::Prefix(prefix)) if matches!(prefix.kind(), Prefix::VerbatimDisk(_) | Prefix::VerbatimUNC(_, _)))
    {
        return Err(invalid());
    }
    let path: Vec<u16> = path.as_os_str().encode_wide().collect();
    let verbatim: Vec<u16> = r"\\?\".encode_utf16().collect();
    if !path.starts_with(&verbatim) || path.contains(&0) {
        return Err(invalid());
    }
    // Canonical Win32 verbatim drive and UNC names map to the native DOS
    // namespace without any relative current-directory or device fallback.
    let mut value: Vec<u16> = r"\??\".encode_utf16().collect();
    value.extend_from_slice(&path[verbatim.len()..]);
    Ok(value)
}

fn open_native(
    parent: Option<&File>,
    mut name: Vec<u16>,
    access: u32,
    share: u32,
    disposition: u32,
    options: u32,
    security: Option<&SECURITY_DESCRIPTOR>,
) -> io::Result<File> {
    let byte_length = name.len().checked_mul(2).ok_or_else(invalid)?;
    let byte_length = u16::try_from(byte_length).map_err(|_| invalid())?;
    let byte_length = if byte_length == 0 {
        return Err(invalid());
    } else {
        byte_length
    };
    let unicode_name = UNICODE_STRING {
        Length: byte_length,
        MaximumLength: byte_length,
        Buffer: name.as_mut_ptr(),
    };
    let attributes = OBJECT_ATTRIBUTES {
        Length: std::mem::size_of::<OBJECT_ATTRIBUTES>() as u32,
        RootDirectory: parent.map(raw).unwrap_or(std::ptr::null_mut()),
        ObjectName: &unicode_name,
        Attributes: 0,
        SecurityDescriptor: security.map_or(std::ptr::null(), std::ptr::from_ref),
        SecurityQualityOfService: std::ptr::null(),
    };
    let mut status_block = IO_STATUS_BLOCK::default();
    let mut handle: HANDLE = std::ptr::null_mut();
    // SAFETY: the UTF-16 buffer, attributes and optional descriptor remain
    // alive throughout this synchronous create/open call. RootDirectory is an
    // existing owned handle. Inheritance is not enabled.
    let status = unsafe {
        NtCreateFile(
            &mut handle,
            access,
            &attributes,
            &mut status_block,
            std::ptr::null(),
            FILE_ATTRIBUTE_NORMAL,
            share,
            disposition,
            options,
            std::ptr::null(),
            /*ealength*/ 0,
        )
    };
    let file = if !handle.is_null() && handle != INVALID_HANDLE_VALUE {
        // SAFETY: this is the unique successful output handle from NtCreateFile.
        Some(unsafe { File::from_raw_handle(handle) })
    } else {
        None
    };
    if status != 0 {
        eprintln!(
            "Windows SQLite NtCreateFile failure: status={status:#x}, name={:?}, relative={}, access={access:#x}, share={share:#x}, disposition={disposition:#x}, options={options:#x}",
            String::from_utf16_lossy(&name),
            parent.is_some(),
        );
        drop(file);
        let kind = match status {
            STATUS_OBJECT_NAME_COLLISION => io::ErrorKind::AlreadyExists,
            STATUS_OBJECT_NAME_NOT_FOUND | STATUS_OBJECT_PATH_NOT_FOUND => io::ErrorKind::NotFound,
            _ => io::ErrorKind::Other,
        };
        return Err(io::Error::new(
            kind,
            format!("NtCreateFile returned {status:#x}"),
        ));
    }
    file.ok_or_else(|| io::Error::other("NtCreateFile returned no owned handle"))
}

pub(super) fn open_parent(path: &Path, access: ParentAccess) -> io::Result<File> {
    let access = match access {
        ParentAccess::Flush => FILE_GENERIC_READ | FILE_GENERIC_WRITE,
        ParentAccess::Retain => {
            FILE_READ_ATTRIBUTES | FILE_LIST_DIRECTORY | FILE_TRAVERSE | READ_CONTROL | SYNCHRONIZE
        }
    };
    // Type-neutral open avoids combining FILE_DIRECTORY_FILE with reparse
    // options. The returned object must subsequently pass directory admission.
    open_native(
        /*parent*/ None,
        absolute_name(path)?,
        access,
        FILE_SHARE_READ | FILE_SHARE_WRITE,
        FILE_OPEN,
        FILE_SYNCHRONOUS_IO_NONALERT | FILE_OPEN_REPARSE_POINT,
        /*security*/ None,
    )
}

pub(super) fn open_directory_child(parent: &File, name: &OsStr) -> io::Result<File> {
    // Keep ancestor names pinned without denying ordinary child creation.
    // Type-neutral opening retains the main reparse-point option contract;
    // the caller then requires an actual directory without a reparse tag.
    open_native(
        Some(parent),
        child_name(name)?,
        FILE_READ_ATTRIBUTES | FILE_LIST_DIRECTORY | FILE_TRAVERSE | READ_CONTROL | SYNCHRONIZE,
        FILE_SHARE_READ | FILE_SHARE_WRITE,
        FILE_OPEN,
        FILE_SYNCHRONOUS_IO_NONALERT | FILE_OPEN_REPARSE_POINT,
        /*security*/ None,
    )
}

pub(super) fn open_child(parent: &File, name: &OsStr) -> io::Result<File> {
    open_native(
        Some(parent),
        child_name(name)?,
        FILE_GENERIC_READ,
        FILE_SHARE_READ,
        FILE_OPEN,
        FILE_NON_DIRECTORY_FILE | FILE_OPEN_REPARSE_POINT,
        /*security*/ None,
    )
}

pub(super) fn inspect_child(parent: &File, name: &OsStr) -> io::Result<File> {
    // Metadata-only bootstrap inspection must coexist with a live ordinary
    // SQLite pool. It grants no recovery/content authority.
    open_native(
        Some(parent),
        child_name(name)?,
        FILE_READ_ATTRIBUTES | READ_CONTROL | SYNCHRONIZE,
        FILE_SHARE_READ | FILE_SHARE_WRITE | FILE_SHARE_DELETE,
        FILE_OPEN,
        FILE_NON_DIRECTORY_FILE | FILE_SYNCHRONOUS_IO_NONALERT | FILE_OPEN_REPARSE_POINT,
        /*security*/ None,
    )
}

pub(super) fn create_child(
    parent: &File,
    name: &OsStr,
    security: &SECURITY_DESCRIPTOR,
) -> io::Result<File> {
    open_native(
        Some(parent),
        child_name(name)?,
        FILE_GENERIC_READ | FILE_GENERIC_WRITE,
        FILE_SHARE_READ,
        FILE_CREATE,
        FILE_NON_DIRECTORY_FILE | FILE_SYNCHRONOUS_IO_NONALERT | FILE_OPEN_REPARSE_POINT,
        Some(security),
    )
}

pub(super) fn create_directory(
    parent: &File,
    name: &OsStr,
    security: &SECURITY_DESCRIPTOR,
) -> io::Result<File> {
    // FILE_CREATE refuses every existing final component. The documented
    // directory option set does not include FILE_OPEN_REPARSE_POINT; no
    // existing directory or reparse point is opened by this creation call.
    open_native(
        Some(parent),
        child_name(name)?,
        FILE_GENERIC_READ | FILE_GENERIC_WRITE,
        FILE_SHARE_READ | FILE_SHARE_WRITE,
        FILE_CREATE,
        FILE_DIRECTORY_FILE | FILE_SYNCHRONOUS_IO_NONALERT,
        Some(security),
    )
}

pub(super) fn open_writable_child(parent: &File, name: &OsStr) -> io::Result<File> {
    open_native(
        Some(parent),
        child_name(name)?,
        FILE_GENERIC_READ | FILE_GENERIC_WRITE,
        FILE_SHARE_READ,
        FILE_OPEN,
        FILE_NON_DIRECTORY_FILE | FILE_SYNCHRONOUS_IO_NONALERT | FILE_OPEN_REPARSE_POINT,
        /*security*/ None,
    )
}

pub(super) fn validate_kind(file: &File, kind: ObjectKind) -> Result<(), SqliteRecoveryError> {
    use std::os::windows::fs::MetadataExt;

    let metadata = file.metadata().map_err(super::indeterminate)?;
    // SAFETY: GetFileType only inspects the live borrowed handle.
    if unsafe { GetFileType(raw(file)) } != FILE_TYPE_DISK
        || metadata.file_attributes() & FILE_ATTRIBUTE_REPARSE_POINT != 0
        || match kind {
            ObjectKind::PrivateDirectory => !metadata.is_dir(),
            ObjectKind::PrivateFile => !metadata.is_file(),
        }
    {
        eprintln!(
            "Windows SQLite handle kind rejection at {}:{}",
            file!(),
            line!()
        );
        return Err(SqliteRecoveryError::Indeterminate);
    }
    Ok(())
}

pub(super) fn read_exact_at(file: &File, mut bytes: &mut [u8], mut offset: u64) -> io::Result<()> {
    while !bytes.is_empty() {
        let count = bytes.len().min(64 * 1024) as u32;
        // SAFETY: CreateEventW receives no borrowed security/name buffers and
        // returns a new non-inheritable manual-reset event.
        let event = unsafe {
            CreateEventW(
                std::ptr::null(),
                /*bmanualreset*/ 1,
                /*binitialstate*/ 0,
                std::ptr::null(),
            )
        };
        if event.is_null() {
            return Err(io::Error::last_os_error());
        }
        // SAFETY: a successful event handle transfers exactly once to RAII.
        let event = unsafe { OwnedHandle::from_raw_handle(event) };
        let mut overlapped = OVERLAPPED::default();
        overlapped.hEvent = event.as_raw_handle();
        // SAFETY: this selects the offset pair of the freshly zeroed union.
        unsafe {
            overlapped.Anonymous.Anonymous.Offset = offset as u32;
            overlapped.Anonymous.Anonymous.OffsetHigh = (offset >> 32) as u32;
        }
        // SAFETY: the private asynchronous file handle, event, OVERLAPPED and
        // exact output slice remain valid until GetOverlappedResult completes.
        let started = unsafe {
            ReadFile(
                raw(file),
                bytes.as_mut_ptr(),
                count,
                std::ptr::null_mut(),
                &mut overlapped,
            )
        };
        if started == 0 {
            // SAFETY: this reads the immediately preceding call's thread error.
            let error = unsafe { GetLastError() };
            if error != ERROR_IO_PENDING {
                return Err(io::Error::from_raw_os_error(error as i32));
            }
        }
        let mut read = 0;
        // SAFETY: wait=true waits for this exact operation before any buffer or
        // event is released. No other call uses this OVERLAPPED or event.
        if unsafe {
            GetOverlappedResult(raw(file), &overlapped, &mut read, /*bwait*/ 1)
        } == 0
        {
            return Err(io::Error::last_os_error());
        }
        if read == 0 || read > count {
            return Err(io::Error::new(
                io::ErrorKind::UnexpectedEof,
                "retained recovery read was short",
            ));
        }
        offset = offset.checked_add(u64::from(read)).ok_or_else(invalid)?;
        bytes = &mut bytes[read as usize..];
    }
    Ok(())
}
