//! Private retained-handle recovery identities on Windows.
//!
//! The directory opener rejects reparse points throughout the lookup and pins
//! the directory against deletion. Child opens validate owner/DACL, type and
//! hard-link count. Revalidation compares the complete named and retained file
//! state; byte fingerprints remain a separate requirement. This is not a VFS,
//! a filesystem snapshot, or permission to reopen the source through SQLite.

use super::*;
use codex_utils_path::PrivateFileAccess;
use codex_utils_path::open_existing_private_state_directory;
use codex_utils_path::open_private_state_child;
use codex_utils_path::private_state_child_exists;
use codex_utils_path::windows_file_state;
use std::io::Read;
use std::io::Seek;
use std::io::SeekFrom;

impl RetainedObject {
    pub(super) fn bind_parent(path: &Path) -> Result<Self, SqliteRecoveryError> {
        let descriptor = open_existing_private_state_directory(path).map_err(indeterminate)?;
        let snapshot = validated_snapshot(&descriptor, ObjectKind::PrivateDirectory)?;
        Ok(Self {
            path: path.to_path_buf(),
            kind: ObjectKind::PrivateDirectory,
            snapshot,
            descriptor,
            content_digest: None,
            read_cursor: std::sync::Mutex::new(()),
        })
    }

    pub(super) fn bind_file(
        parent: &File,
        path: &Path,
        file_name: &OsStr,
    ) -> Result<Self, SqliteRecoveryError> {
        let name = file_name
            .to_str()
            .ok_or(SqliteRecoveryError::Indeterminate)?;
        let descriptor = open_private_state_child(parent, name, PrivateFileAccess::Read)
            .map_err(indeterminate)?;
        let snapshot = validated_snapshot(&descriptor, ObjectKind::PrivateFile)?;
        Ok(Self {
            path: path.to_path_buf(),
            kind: ObjectKind::PrivateFile,
            snapshot,
            descriptor,
            content_digest: None,
            read_cursor: std::sync::Mutex::new(()),
        })
    }

    pub(super) fn revalidate(&self) -> Result<(), SqliteRecoveryError> {
        let named = match self.kind {
            ObjectKind::PrivateDirectory => {
                open_existing_private_state_directory(&self.path).map_err(indeterminate)?
            }
            ObjectKind::PrivateFile => {
                let parent = self
                    .path
                    .parent()
                    .ok_or(SqliteRecoveryError::Indeterminate)?;
                let name = self
                    .path
                    .file_name()
                    .and_then(OsStr::to_str)
                    .ok_or(SqliteRecoveryError::Indeterminate)?;
                let parent =
                    open_existing_private_state_directory(parent).map_err(indeterminate)?;
                open_private_state_child(&parent, name, PrivateFileAccess::Read)
                    .map_err(indeterminate)?
            }
        };
        let opened = validated_snapshot(&self.descriptor, self.kind)?;
        let named = validated_snapshot(&named, self.kind)?;
        if opened != self.snapshot || named != self.snapshot {
            return Err(SqliteRecoveryError::Indeterminate);
        }
        Ok(())
    }

    pub(super) fn read_exact_at(&self, buffer: &mut [u8], offset: u64) -> std::io::Result<()> {
        // Windows seek_read also changes the handle's file pointer. Cloned
        // guards share this mutex and descriptor; no raw handle escapes them.
        let _cursor = self
            .read_cursor
            .lock()
            .map_err(|_| std::io::Error::other("recovery read cursor lock is poisoned"))?;
        let mut file = &self.descriptor;
        let original = file.stream_position()?;
        let result = file
            .seek(SeekFrom::Start(offset))
            .and_then(|_| file.read_exact(buffer));
        let restored = file.seek(SeekFrom::Start(original));
        match (result, restored) {
            (_, Err(error)) | (Err(error), Ok(_)) => Err(error),
            (Ok(()), Ok(_)) => Ok(()),
        }
    }
}

impl RetainedOptionalObject {
    pub(super) fn bind(parent: &File, path: PathBuf) -> Result<Self, SqliteRecoveryError> {
        let name = path
            .file_name()
            .and_then(OsStr::to_str)
            .ok_or(SqliteRecoveryError::Indeterminate)?;
        if !private_state_child_exists(parent, name).map_err(indeterminate)? {
            return Ok(Self::Absent(path));
        }
        RetainedObject::bind_file(parent, &path, OsStr::new(name)).map(Self::Present)
    }

    pub(super) fn revalidate(&self) -> Result<(), SqliteRecoveryError> {
        match self {
            Self::Absent(path) => {
                let parent = path.parent().ok_or(SqliteRecoveryError::Indeterminate)?;
                let name = path
                    .file_name()
                    .and_then(OsStr::to_str)
                    .ok_or(SqliteRecoveryError::Indeterminate)?;
                let parent =
                    open_existing_private_state_directory(parent).map_err(indeterminate)?;
                if private_state_child_exists(&parent, name).map_err(indeterminate)? {
                    return Err(SqliteRecoveryError::Indeterminate);
                }
                Ok(())
            }
            Self::Present(object) => object.revalidate(),
        }
    }
}

fn validated_snapshot(file: &File, kind: ObjectKind) -> Result<FileSnapshot, SqliteRecoveryError> {
    const FILE_ATTRIBUTE_REPARSE_POINT: u32 = 0x0400;
    let snapshot = windows_file_state(file).map_err(indeterminate)?;
    if snapshot.delete_pending
        || snapshot.attributes & FILE_ATTRIBUTE_REPARSE_POINT != 0
        || snapshot.directory != (kind == ObjectKind::PrivateDirectory)
        || kind == ObjectKind::PrivateFile && snapshot.links != 1
    {
        return Err(SqliteRecoveryError::Indeterminate);
    }
    Ok(snapshot)
}

#[cfg(test)]
#[path = "sqlite_recovery_windows_tests.rs"]
mod tests;
