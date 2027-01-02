//! Full handle identity, distinct from path spelling, size or timestamps.

#[cfg(test)]
use super::ObjectKind;
use super::SqliteRecoveryError;
use std::fs::File;
use std::os::windows::io::AsRawHandle;
use windows_sys::Win32::Storage::FileSystem::*;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(super) struct FileId {
    volume: u64,
    id: [u8; 16],
}

pub(super) fn file_id(file: &File) -> Result<FileId, SqliteRecoveryError> {
    // SAFETY: the borrowed File owns a live handle across these read-only calls.
    if unsafe { GetFileType(file.as_raw_handle() as _) } != FILE_TYPE_DISK {
        return Err(SqliteRecoveryError::Indeterminate);
    }
    let mut tag: FILE_ATTRIBUTE_TAG_INFO = unsafe { std::mem::zeroed() };
    query(file, FileAttributeTagInfo, &mut tag)?;
    if tag.FileAttributes & FILE_ATTRIBUTE_REPARSE_POINT != 0 || tag.ReparseTag != 0 {
        return Err(SqliteRecoveryError::Indeterminate);
    }
    let mut information: FILE_ID_INFO = unsafe { std::mem::zeroed() };
    query(file, FileIdInfo, &mut information)?;
    if information.VolumeSerialNumber == 0 || information.FileId.Identifier == [0; 16] {
        return Err(SqliteRecoveryError::Indeterminate);
    }
    Ok(FileId {
        volume: information.VolumeSerialNumber,
        id: information.FileId.Identifier,
    })
}

#[cfg(test)]
pub(super) fn snapshot(
    file: &File,
    kind: ObjectKind,
) -> Result<super::FileSnapshot, SqliteRecoveryError> {
    super::FileSnapshot::validated(file, kind)
}

fn query<T>(
    file: &File,
    class: FILE_INFO_BY_HANDLE_CLASS,
    value: &mut T,
) -> Result<(), SqliteRecoveryError> {
    let size =
        u32::try_from(std::mem::size_of::<T>()).map_err(|_| SqliteRecoveryError::Indeterminate)?;
    // SAFETY: only correctly sized Windows FILE_* information structures are
    // passed by the private callers above. The API writes no more than size.
    if unsafe {
        GetFileInformationByHandleEx(
            file.as_raw_handle() as _,
            class,
            std::ptr::from_mut(value).cast(),
            size,
        )
    } == 0
    {
        return Err(SqliteRecoveryError::Indeterminate);
    }
    Ok(())
}

pub(super) fn require_local_ntfs(file: &File) -> Result<(), SqliteRecoveryError> {
    file_id(file)?;
    let mut filesystem = [0u16; 32];
    // SAFETY: filesystem is a writable buffer of exactly the declared length;
    // optional outputs are null. An unrecognized filesystem remains refused.
    let result = unsafe {
        GetVolumeInformationByHandleW(
            file.as_raw_handle() as _,
            std::ptr::null_mut(),
            0,
            std::ptr::null_mut(),
            std::ptr::null_mut(),
            std::ptr::null_mut(),
            filesystem.as_mut_ptr(),
            filesystem.len() as u32,
        )
    };
    if result == 0 || filesystem[..5] != [78, 84, 70, 83, 0] {
        return Err(SqliteRecoveryError::Indeterminate);
    }
    Ok(())
}
