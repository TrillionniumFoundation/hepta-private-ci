//! Retained Windows identities for bounded recovery copies and cold images.
//!
//! This grants no path-based recovery pool or writer capability. Every file
//! remains read-only, refuses write/delete sharing, and is consumed through its
//! retained handle. File IDs, private ACLs, link counts, bytes and path binding
//! are checked independently of the cognitive owner's current-cut witness.

use super::ExistingSqliteRecoveryGuard;
use super::ObjectKind;
use super::RecoveryGuardInner;
use super::SqliteRecoveryError;
use super::content;
use super::windows_handles as handles;
use super::windows_security as security;
use std::ffi::OsStr;
use std::fs::File;
use std::io;
use std::os::windows::fs::MetadataExt;
use std::path::Path;
use std::path::PathBuf;
use std::sync::Arc;
use windows_sys::Win32::Storage::FileSystem::FILE_ATTRIBUTE_REPARSE_POINT;
use windows_sys::Win32::Storage::FileSystem::FILE_BASIC_INFO;
use windows_sys::Win32::Storage::FileSystem::FILE_ID_INFO;
use windows_sys::Win32::Storage::FileSystem::FILE_STANDARD_INFO;
use windows_sys::Win32::Storage::FileSystem::FileBasicInfo;
use windows_sys::Win32::Storage::FileSystem::FileIdInfo;
use windows_sys::Win32::Storage::FileSystem::FileStandardInfo;
use windows_sys::Win32::Storage::FileSystem::GetFileInformationByHandleEx;

#[derive(Clone, Debug, Eq, PartialEq)]
struct HandleMetadata {
    volume: u64,
    file_id: [u8; 16],
    creation_time: i64,
    write_time: i64,
    change_time: i64,
    attributes: u32,
    length: u64,
    links: u32,
    directory: bool,
}

impl HandleMetadata {
    fn read(file: &File, kind: ObjectKind) -> Result<Self, SqliteRecoveryError> {
        handles::validate_kind(file, kind)?;
        let mut basic = FILE_BASIC_INFO::default();
        let mut identity = FILE_ID_INFO::default();
        let mut standard = FILE_STANDARD_INFO::default();
        // SAFETY: each class writes exactly its typed, initialized output size
        // through a retained live handle. Failure never yields an identity.
        let success = unsafe {
            GetFileInformationByHandleEx(
                handles::raw(file),
                FileBasicInfo,
                (&mut basic as *mut FILE_BASIC_INFO).cast(),
                std::mem::size_of::<FILE_BASIC_INFO>() as u32,
            ) != 0
                && GetFileInformationByHandleEx(
                    handles::raw(file),
                    FileIdInfo,
                    (&mut identity as *mut FILE_ID_INFO).cast(),
                    std::mem::size_of::<FILE_ID_INFO>() as u32,
                ) != 0
                && GetFileInformationByHandleEx(
                    handles::raw(file),
                    FileStandardInfo,
                    (&mut standard as *mut FILE_STANDARD_INFO).cast(),
                    std::mem::size_of::<FILE_STANDARD_INFO>() as u32,
                ) != 0
        };
        if !success {
            return Err(super::indeterminate(io::Error::last_os_error()));
        }
        if standard.DeletePending
            || standard.EndOfFile < 0
            || identity.FileId.Identifier == [0; 16]
            || basic.FileAttributes & FILE_ATTRIBUTE_REPARSE_POINT != 0
            || standard.Directory != (kind == ObjectKind::PrivateDirectory)
            || (kind == ObjectKind::PrivateFile && standard.NumberOfLinks != 1)
        {
            #[cfg(test)]
            eprintln!("Windows SQLite handle metadata did not admit the requested object kind");
            return Err(SqliteRecoveryError::Indeterminate);
        }
        Ok(Self {
            volume: identity.VolumeSerialNumber,
            file_id: identity.FileId.Identifier,
            creation_time: basic.CreationTime,
            write_time: basic.LastWriteTime,
            change_time: basic.ChangeTime,
            attributes: basic.FileAttributes,
            length: standard.EndOfFile as u64,
            links: standard.NumberOfLinks,
            directory: standard.Directory,
        })
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub(super) struct FileSnapshot {
    metadata: HandleMetadata,
    security: security::SecuritySnapshot,
    pub(super) length: u64,
}

impl FileSnapshot {
    pub(super) fn validated(file: &File, kind: ObjectKind) -> Result<Self, SqliteRecoveryError> {
        let before = HandleMetadata::read(file, kind)?;
        let security = security::snapshot(file)?;
        let after = HandleMetadata::read(file, kind)?;
        if before != after {
            #[cfg(test)]
            eprintln!("Windows SQLite handle metadata changed during owner/DACL inspection");
            return Err(SqliteRecoveryError::Indeterminate);
        }
        Ok(Self {
            length: after.length,
            metadata: after,
            security,
        })
    }

    pub(super) fn same_directory_identity(&self, other: &Self) -> bool {
        // Child creation changes the directory's timestamps/size. It may never
        // change its identity, type, attributes, owner or complete private ACL.
        self.metadata.directory
            && other.metadata.directory
            && self.metadata.volume == other.metadata.volume
            && self.metadata.file_id == other.metadata.file_id
            && self.metadata.creation_time == other.metadata.creation_time
            && self.metadata.attributes == other.metadata.attributes
            && self.metadata.links == other.metadata.links
            && self.security == other.security
    }
}

pub(super) fn canonical_parent(path: &Path) -> Result<(), SqliteRecoveryError> {
    if path.canonicalize().map_err(super::indeterminate)? != path {
        #[cfg(test)]
        eprintln!("Windows SQLite parent path was not already canonical");
        return Err(SqliteRecoveryError::Indeterminate);
    }
    for ancestor in path.ancestors() {
        let metadata = std::fs::symlink_metadata(ancestor).map_err(super::indeterminate)?;
        if !metadata.is_dir() || metadata.file_attributes() & FILE_ATTRIBUTE_REPARSE_POINT != 0 {
            #[cfg(test)]
            eprintln!("Windows SQLite parent ancestor was not a directory without reparses");
            return Err(SqliteRecoveryError::Indeterminate);
        }
    }
    Ok(())
}

#[derive(Debug)]
pub(super) struct RetainedObject {
    pub(super) path: PathBuf,
    pub(super) kind: ObjectKind,
    pub(super) snapshot: FileSnapshot,
    pub(super) descriptor: File,
    pub(super) content_digest: Option<[u8; 32]>,
    parent: Option<File>,
}

impl RetainedObject {
    pub(super) fn bind_parent(path: &Path) -> Result<Self, SqliteRecoveryError> {
        canonical_parent(path)?;
        let descriptor = handles::open_parent(path, handles::ParentAccess::Retain)
            .map_err(super::indeterminate)?;
        let snapshot = FileSnapshot::validated(&descriptor, ObjectKind::PrivateDirectory)?;
        let result = Self {
            path: path.to_path_buf(),
            kind: ObjectKind::PrivateDirectory,
            snapshot,
            descriptor,
            content_digest: None,
            parent: None,
        };
        result.revalidate()?;
        Ok(result)
    }

    pub(super) fn bind_file(
        parent: &File,
        path: &Path,
        name: &OsStr,
    ) -> Result<Self, SqliteRecoveryError> {
        let descriptor = handles::open_child(parent, name).map_err(super::indeterminate)?;
        let snapshot = FileSnapshot::validated(&descriptor, ObjectKind::PrivateFile)?;
        let result = Self {
            path: path.to_path_buf(),
            kind: ObjectKind::PrivateFile,
            snapshot,
            descriptor,
            content_digest: None,
            parent: Some(parent.try_clone().map_err(super::indeterminate)?),
        };
        result.revalidate()?;
        Ok(result)
    }

    pub(super) fn revalidate(&self) -> Result<(), SqliteRecoveryError> {
        let named = match &self.parent {
            Some(parent) => handles::open_child(
                parent,
                self.path
                    .file_name()
                    .ok_or(SqliteRecoveryError::Indeterminate)?,
            ),
            None => {
                canonical_parent(&self.path)?;
                handles::open_parent(&self.path, handles::ParentAccess::Retain)
            }
        }
        .map_err(super::indeterminate)?;
        if FileSnapshot::validated(&self.descriptor, self.kind)? != self.snapshot
            || FileSnapshot::validated(&named, self.kind)? != self.snapshot
        {
            #[cfg(test)]
            eprintln!("Windows SQLite retained handle or named identity changed");
            return Err(SqliteRecoveryError::Indeterminate);
        }
        Ok(())
    }

    pub(super) fn read_exact_at(&self, bytes: &mut [u8], offset: u64) -> io::Result<()> {
        handles::read_exact_at(&self.descriptor, bytes, offset)
    }
}

#[derive(Debug)]
pub(super) enum RetainedOptionalObject {
    Absent((PathBuf, File)),
    Present(RetainedObject),
}

impl RetainedOptionalObject {
    pub(super) fn bind(parent: &File, path: PathBuf) -> Result<Self, SqliteRecoveryError> {
        let name = path.file_name().ok_or(SqliteRecoveryError::Indeterminate)?;
        match handles::open_child(parent, name) {
            Ok(file) => {
                drop(file);
                RetainedObject::bind_file(parent, &path, name).map(Self::Present)
            }
            Err(error) if error.kind() == io::ErrorKind::NotFound => Ok(Self::Absent((
                path,
                parent.try_clone().map_err(super::indeterminate)?,
            ))),
            Err(error) => Err(super::indeterminate(error)),
        }
    }

    pub(super) fn revalidate(&self) -> Result<(), SqliteRecoveryError> {
        match self {
            Self::Absent((path, parent)) => match handles::open_child(
                parent,
                path.file_name().ok_or(SqliteRecoveryError::Indeterminate)?,
            ) {
                Err(error) if error.kind() == io::ErrorKind::NotFound => Ok(()),
                Ok(_) | Err(_) => Err(SqliteRecoveryError::Indeterminate),
            },
            Self::Present(object) => object.revalidate(),
        }
    }
}

impl ExistingSqliteRecoveryGuard {
    pub(super) fn bind(database_path: &Path) -> Result<Self, SqliteRecoveryError> {
        let parent_path = database_path
            .parent()
            .ok_or(SqliteRecoveryError::Indeterminate)?;
        let parent = RetainedObject::bind_parent(parent_path)?;
        let name = database_path
            .file_name()
            .ok_or(SqliteRecoveryError::Indeterminate)?;
        let mut database = RetainedObject::bind_file(&parent.descriptor, database_path, name)?;
        let mut sidecars = [
            RetainedOptionalObject::bind(
                &parent.descriptor,
                super::sqlite_sidecar_path(database_path, "-wal"),
            )?,
            RetainedOptionalObject::bind(
                &parent.descriptor,
                super::sqlite_sidecar_path(database_path, "-shm"),
            )?,
            RetainedOptionalObject::bind(
                &parent.descriptor,
                super::sqlite_sidecar_path(database_path, "-journal"),
            )?,
        ];
        if content::fingerprint_eligible(&database, &sidecars) {
            database.bind_content()?;
            for sidecar in &mut sidecars {
                if let RetainedOptionalObject::Present(object) = sidecar {
                    object.bind_content()?;
                }
            }
        }
        let guard = Self {
            inner: Arc::new(RecoveryGuardInner {
                database_path: database_path.to_path_buf(),
                parent,
                database,
                sidecars,
            }),
        };
        guard.revalidate_metadata()?;
        Ok(guard)
    }
}
