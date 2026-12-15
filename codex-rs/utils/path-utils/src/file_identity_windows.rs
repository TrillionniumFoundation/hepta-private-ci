//! Compare Windows filesystem identities through borrowed file handles.

use std::fs::File;
use std::io;
use std::os::windows::io::AsRawHandle;

use windows_sys::Win32::Foundation::HANDLE;
use windows_sys::Win32::Storage::FileSystem::FILE_BASIC_INFO;
use windows_sys::Win32::Storage::FileSystem::FILE_ID_128;
use windows_sys::Win32::Storage::FileSystem::FILE_ID_INFO;
use windows_sys::Win32::Storage::FileSystem::FILE_STANDARD_INFO;
use windows_sys::Win32::Storage::FileSystem::FileBasicInfo;
use windows_sys::Win32::Storage::FileSystem::FileIdInfo;
use windows_sys::Win32::Storage::FileSystem::FileStandardInfo;
use windows_sys::Win32::Storage::FileSystem::GetFileInformationByHandleEx;

/// Identity and change-sensitive metadata observed through one borrowed handle.
///
/// This is not an atomic snapshot, a permission check or a content digest.
/// Last-access time is deliberately excluded because inspection may update it.
/// Callers must recheck the state around reads and authenticate file permissions
/// and copied bytes separately. Unsupported metadata queries return an error.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct WindowsFileState {
    pub volume_serial_number: u64,
    pub file_id: [u8; 16],
    pub attributes: u32,
    pub links: u32,
    pub length: u64,
    pub creation_time: i64,
    pub last_write_time: i64,
    pub change_time: i64,
    pub delete_pending: bool,
    pub directory: bool,
}

pub fn windows_file_state(file: &File) -> io::Result<WindowsFileState> {
    let (volume_serial_number, file_id) = file_identity(file)?;
    let mut basic = FILE_BASIC_INFO {
        CreationTime: 0,
        LastAccessTime: 0,
        LastWriteTime: 0,
        ChangeTime: 0,
        FileAttributes: 0,
    };
    let mut standard = FILE_STANDARD_INFO {
        AllocationSize: 0,
        EndOfFile: 0,
        NumberOfLinks: 0,
        DeletePending: 0,
        Directory: 0,
    };
    // SAFETY: File retains a valid handle. Both initialized buffers have the
    // exact layout and byte length required by their information classes.
    let basic_ok = unsafe {
        GetFileInformationByHandleEx(
            file.as_raw_handle() as HANDLE,
            FileBasicInfo,
            std::ptr::from_mut(&mut basic).cast(),
            std::mem::size_of::<FILE_BASIC_INFO>() as u32,
        )
    };
    if basic_ok == 0 {
        return Err(io::Error::last_os_error());
    }
    // SAFETY: The handle and FILE_STANDARD_INFO buffer remain live and valid.
    let standard_ok = unsafe {
        GetFileInformationByHandleEx(
            file.as_raw_handle() as HANDLE,
            FileStandardInfo,
            std::ptr::from_mut(&mut standard).cast(),
            std::mem::size_of::<FILE_STANDARD_INFO>() as u32,
        )
    };
    if standard_ok == 0 {
        return Err(io::Error::last_os_error());
    }
    let length = u64::try_from(standard.EndOfFile)
        .map_err(|_| io::Error::other("Windows returned a negative file length"))?;
    Ok(WindowsFileState {
        volume_serial_number,
        file_id,
        attributes: basic.FileAttributes,
        links: standard.NumberOfLinks,
        length,
        creation_time: basic.CreationTime,
        last_write_time: basic.LastWriteTime,
        change_time: basic.ChangeTime,
        delete_pending: standard.DeletePending != 0,
        directory: standard.Directory != 0,
    })
}

/// Compare the volume and full 128-bit file identifier of two open handles.
///
/// Both identity queries must succeed. Unsupported identity queries return an
/// error; there is no size or shortened-identifier fallback.
/// Callers retain both handles. This compares their objects at observation time,
/// and does not authenticate a pathname, its permissions, or future path lookups.
pub fn same_file_handles(left: &File, right: &File) -> io::Result<bool> {
    Ok(file_identity(left)? == file_identity(right)?)
}

fn file_identity(file: &File) -> io::Result<(u64, [u8; 16])> {
    let mut information = FILE_ID_INFO {
        VolumeSerialNumber: 0,
        FileId: FILE_ID_128 {
            Identifier: [0; 16],
        },
    };
    // SAFETY: File retains a valid borrowed handle for this call. The writable,
    // initialized buffer has the FILE_ID_INFO layout and its exact byte length.
    let succeeded = unsafe {
        GetFileInformationByHandleEx(
            file.as_raw_handle() as HANDLE,
            FileIdInfo,
            std::ptr::from_mut(&mut information).cast(),
            std::mem::size_of::<FILE_ID_INFO>() as u32,
        )
    };
    if succeeded == 0 {
        return Err(io::Error::last_os_error());
    }
    Ok((
        information.VolumeSerialNumber,
        information.FileId.Identifier,
    ))
}

#[cfg(test)]
#[path = "file_identity_windows_tests.rs"]
mod tests;
