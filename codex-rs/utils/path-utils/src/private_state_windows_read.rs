//! Bounded reads bound to one validated private Windows file identity.

use crate::PrivateFileAccess;
use crate::open_private_state_child;
use crate::same_file_handles;
use std::fs::File;
use std::io;
use std::io::Read;
use std::os::windows::io::AsRawHandle;
use windows_sys::Win32::Storage::FileSystem::FILE_BASIC_INFO;
use windows_sys::Win32::Storage::FileSystem::FileBasicInfo;
use windows_sys::Win32::Storage::FileSystem::GetFileInformationByHandleEx;

/// Read a private child without creating, replacing or repairing it.
///
/// The returned handle is the exact file whose bytes were read. The name,
/// ownership, ACL, link count, identity, length and native change timestamps
/// must remain valid across the bounded read. Last-access time is excluded.
pub fn read_private_state_child(
    directory: &File,
    name: &str,
    maximum_bytes: u64,
) -> io::Result<(File, Vec<u8>)> {
    let limit = maximum_bytes.checked_add(1).ok_or_else(|| {
        io::Error::new(
            io::ErrorKind::InvalidInput,
            "private read limit is too large",
        )
    })?;
    let mut file = open_private_state_child(directory, name, PrivateFileAccess::Read)?;
    let before = version(&file)?;
    if before.length > maximum_bytes {
        return Err(changed_file());
    }
    let mut bytes = Vec::new();
    Read::by_ref(&mut file)
        .take(limit)
        .read_to_end(&mut bytes)?;
    let named = open_private_state_child(directory, name, PrivateFileAccess::Read)?;
    if bytes.len() as u64 > maximum_bytes
        || version(&file)? != before
        || version(&named)? != before
        || !same_file_handles(&file, &named)?
    {
        return Err(changed_file());
    }
    Ok((file, bytes))
}

#[derive(Eq, PartialEq)]
struct FileVersion {
    creation: i64,
    write: i64,
    change: i64,
    attributes: u32,
    length: u64,
}

fn version(file: &File) -> io::Result<FileVersion> {
    let mut info = FILE_BASIC_INFO {
        CreationTime: 0,
        LastAccessTime: 0,
        LastWriteTime: 0,
        ChangeTime: 0,
        FileAttributes: 0,
    };
    // SAFETY: file owns a live handle, and info has exactly the native
    // FileBasicInfo layout and the supplied byte length.
    if unsafe {
        GetFileInformationByHandleEx(
            file.as_raw_handle() as _,
            FileBasicInfo,
            std::ptr::from_mut(&mut info).cast(),
            std::mem::size_of::<FILE_BASIC_INFO>() as u32,
        )
    } == 0
    {
        return Err(io::Error::last_os_error());
    }
    Ok(FileVersion {
        creation: info.CreationTime,
        write: info.LastWriteTime,
        change: info.ChangeTime,
        attributes: info.FileAttributes,
        length: file.metadata()?.len(),
    })
}

fn changed_file() -> io::Error {
    io::Error::new(
        io::ErrorKind::PermissionDenied,
        "private file changed during bounded read",
    )
}

#[cfg(test)]
#[path = "private_state_windows_read_tests.rs"]
mod tests;
