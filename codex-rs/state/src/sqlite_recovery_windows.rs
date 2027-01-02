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
use codex_utils_absolute_path::AbsolutePathBuf;
use std::ffi::OsStr;
use std::fs::File;
use std::io;
use std::os::windows::fs::MetadataExt;
use std::path::Component;
use std::path::Path;
use std::path::PathBuf;
use std::path::Prefix;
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
    allocated: u64,
    links: u32,
    directory: bool,
}

impl HandleMetadata {
    fn read(file: &File, kind: ObjectKind) -> Result<Self, SqliteRecoveryError> {
        handles::validate_kind(file, kind)?;
        identity::file_id(file)?;
        let mut basic = FILE_BASIC_INFO::default();
        let mut identity = FILE_ID_INFO::default();
        let mut standard = FILE_STANDARD_INFO::default();
        // SAFETY: each class writes exactly its typed, initialized output size
        // through a retained live handle. Failure never yields an identity.
        let mut information_class = FileBasicInfo;
        let success = unsafe {
            GetFileInformationByHandleEx(
                handles::raw(file),
                FileBasicInfo,
                (&mut basic as *mut FILE_BASIC_INFO).cast(),
                std::mem::size_of::<FILE_BASIC_INFO>() as u32,
            ) != 0
                && {
                    information_class = FileIdInfo;
                    GetFileInformationByHandleEx(
                        handles::raw(file),
                        FileIdInfo,
                        (&mut identity as *mut FILE_ID_INFO).cast(),
                        std::mem::size_of::<FILE_ID_INFO>() as u32,
                    ) != 0
                }
                && {
                    information_class = FileStandardInfo;
                    GetFileInformationByHandleEx(
                        handles::raw(file),
                        FileStandardInfo,
                        (&mut standard as *mut FILE_STANDARD_INFO).cast(),
                        std::mem::size_of::<FILE_STANDARD_INFO>() as u32,
                    ) != 0
                }
        };
        if !success {
            let error = io::Error::last_os_error();
            eprintln!(
                "Windows SQLite GetFileInformationByHandleEx failure: class={information_class}, kind={kind:?}, os_error={:?}, error={error}",
                error.raw_os_error(),
            );
            return Err(super::indeterminate(error));
        }
        if standard.DeletePending
            || standard.EndOfFile < 0
            || standard.AllocationSize < 0
            || identity.VolumeSerialNumber == 0
            || basic.CreationTime <= 0
            || basic.LastWriteTime <= 0
            || basic.ChangeTime <= 0
            || identity.FileId.Identifier == [0; 16]
            || basic.FileAttributes & FILE_ATTRIBUTE_REPARSE_POINT != 0
            || standard.Directory != (kind == ObjectKind::PrivateDirectory)
            || (kind == ObjectKind::PrivateFile && standard.NumberOfLinks != 1)
        {
            eprintln!(
                "Windows SQLite handle metadata did not admit the requested object kind: kind={kind:?}, volume={}, file_id={:?}, creation={}, write={}, change={}, attributes={:#x}, length={}, links={}, directory={}, delete_pending={}",
                identity.VolumeSerialNumber,
                identity.FileId.Identifier,
                basic.CreationTime,
                basic.LastWriteTime,
                basic.ChangeTime,
                basic.FileAttributes,
                standard.EndOfFile,
                standard.NumberOfLinks,
                standard.Directory,
                standard.DeletePending,
            );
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
            allocated: standard.AllocationSize as u64,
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
            eprintln!(
                "Windows SQLite handle metadata changed during owner/DACL inspection: kind={kind:?}, before={before:?}, after={after:?}"
            );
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

pub(super) fn canonical_parent(path: &Path) -> Result<PathBuf, SqliteRecoveryError> {
    let mut components = path.components();
    let supported_prefix = matches!(
        components.next(),
        Some(Component::Prefix(prefix))
            if matches!(
                prefix.kind(),
                Prefix::Disk(_)
                    | Prefix::UNC(_, _)
                    | Prefix::VerbatimDisk(_)
                    | Prefix::VerbatimUNC(_, _)
            )
    );
    if !path.is_absolute()
        || !supported_prefix
        || components.any(|part| !matches!(part, Component::RootDir | Component::Normal(_)))
    {
        return Err(SqliteRecoveryError::Indeterminate);
    }
    let canonical = path.canonicalize().map_err(super::indeterminate)?;
    let configured =
        AbsolutePathBuf::from_absolute_path_checked(&canonical).map_err(super::indeterminate)?;
    // SqliteConfig uses AbsolutePathBuf's ordinary drive/UNC spelling. Accept
    // that spelling and the verbatim canonical spelling only after both resolve
    // to the same existing directory. Prefix stripping alone is not identity.
    if (path != canonical && path != configured.as_path())
        || configured
            .as_path()
            .canonicalize()
            .map_err(super::indeterminate)?
            != canonical
    {
        eprintln!("Windows SQLite parent path was not an exact canonical namespace spelling");
        return Err(SqliteRecoveryError::Indeterminate);
    }
    // Validate the caller's ancestors as well as the configured spelling; a
    // junction may not become acceptable merely because its target is private.
    for ancestor in path.ancestors().chain(configured.as_path().ancestors()) {
        let metadata = std::fs::symlink_metadata(ancestor).map_err(super::indeterminate)?;
        if !metadata.is_dir() || metadata.file_attributes() & FILE_ATTRIBUTE_REPARSE_POINT != 0 {
            eprintln!("Windows SQLite parent ancestor was not a directory without reparses");
            return Err(SqliteRecoveryError::Indeterminate);
        }
    }
    Ok(canonical)
}

#[derive(Debug)]
pub(super) struct RetainedObject {
    pub(super) path: PathBuf,
    pub(super) kind: ObjectKind,
    pub(super) snapshot: FileSnapshot,
    pub(super) descriptor: File,
    pub(super) content_digest: Option<[u8; 32]>,
    parent: Option<File>,
    ancestors: Vec<File>,
}

impl RetainedObject {
    pub(super) fn bind_parent(path: &Path) -> Result<Self, SqliteRecoveryError> {
        let path = canonical_parent(path)?;
        let (ancestors, descriptor) = namespace::open_home(&path)?;
        let snapshot = FileSnapshot::validated(&descriptor, ObjectKind::PrivateDirectory)?;
        let result = Self {
            path,
            kind: ObjectKind::PrivateDirectory,
            snapshot,
            descriptor,
            content_digest: None,
            parent: None,
            ancestors,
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
            ancestors: Vec::new(),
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
                let (ancestors, directory) = namespace::open_home(&self.path)?;
                if ancestors.len() != self.ancestors.len() {
                    return Err(SqliteRecoveryError::Indeterminate);
                }
                for (original, current) in self.ancestors.iter().zip(&ancestors) {
                    if identity::file_id(original)? != identity::file_id(current)? {
                        return Err(SqliteRecoveryError::Indeterminate);
                    }
                }
                Ok(directory)
            }
        }
        .map_err(super::indeterminate)?;
        if FileSnapshot::validated(&self.descriptor, self.kind)? != self.snapshot
            || FileSnapshot::validated(&named, self.kind)? != self.snapshot
        {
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
        #[cfg(test)]
        retained_tests::after_home_snapshot().map_err(super::indeterminate)?;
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

#[path = "sqlite_recovery_windows_identity.rs"]
mod identity;
#[path = "sqlite_recovery_windows_namespace.rs"]
mod namespace;
pub(super) use namespace::file_name;
pub(super) use namespace::same_directory_spelling;
pub(super) use namespace::validate_name;

#[path = "sqlite_recovery_windows_image.rs"]
mod image;
pub(super) use image::materialize;

#[cfg(test)]
#[path = "sqlite_recovery_windows_io.rs"]
pub(super) mod descriptor_io;
#[cfg(test)]
#[path = "sqlite_recovery_windows_retained_tests.rs"]
mod retained_tests;

pub(super) fn require_private_created_file(file: &File) -> Result<(), SqliteRecoveryError> {
    FileSnapshot::validated(file, ObjectKind::PrivateFile).map(|_| ())
}

pub(super) fn require_private_directory(file: &File) -> Result<(), SqliteRecoveryError> {
    FileSnapshot::validated(file, ObjectKind::PrivateDirectory).map(|_| ())
}
