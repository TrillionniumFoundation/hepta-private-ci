//! Retained Windows recovery identities, never a pathname SQLite connection.
//!
//! The existing private-state opener rejects reparse traversal, foreign owners,
//! public DACLs and multiple file links. The directory handle denies delete
//! sharing. Every check compares both the retained handle and a newly validated
//! name by volume/full 128-bit file ID, attributes, length and timestamps. The common
//! content layer additionally binds and checks all bytes, including SHM.

use super::ObjectKind;
use super::RetainedObject;
use super::SqliteConfig;
use super::SqliteRecoveryError;
use super::indeterminate;
use codex_utils_path::PrivateFileAccess;
use codex_utils_path::create_private_state_child;
use codex_utils_path::discard_owned_private_state_child;
use codex_utils_path::open_existing_private_state_directory;
use codex_utils_path::open_private_state_child;
use codex_utils_path::private_state_handle_identity;
use std::ffi::OsStr;
use std::fs::File;
use std::io;
use std::io::Read;
use std::io::Seek;
use std::io::SeekFrom;
use std::io::Write;
use std::path::Path;
use std::sync::Mutex;

const FILE_ATTRIBUTE_DIRECTORY: u64 = 0x10;
const FILE_ATTRIBUTE_REPARSE_POINT: u64 = 0x400;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(super) struct FileSnapshot {
    volume: u64,
    file_id: [u8; 16],
    attributes: u64,
    links: u64,
    pub(super) length: u64,
    created: u64,
    modified: u64,
}

impl FileSnapshot {
    fn validated(file: &File, kind: ObjectKind) -> Result<Self, SqliteRecoveryError> {
        // This queries the live HANDLE, not std::fs pathname metadata.
        let information = winapi_util::file::information(file).map_err(indeterminate)?;
        let attributes = information.file_attributes();
        let directory = attributes & FILE_ATTRIBUTE_DIRECTORY != 0;
        if attributes & FILE_ATTRIBUTE_REPARSE_POINT != 0
            || directory != (kind == ObjectKind::PrivateDirectory)
            || (kind == ObjectKind::PrivateFile && information.number_of_links() != 1)
        {
            return Err(SqliteRecoveryError::Indeterminate);
        }
        // ReFS requires the complete native identifier, not a legacy file index.
        let (volume, file_id) = private_state_handle_identity(file).map_err(indeterminate)?;
        Ok(Self {
            volume,
            file_id,
            attributes,
            links: information.number_of_links(),
            length: information.file_size(),
            created: information
                .creation_time()
                .ok_or(SqliteRecoveryError::Indeterminate)?,
            modified: information
                .last_write_time()
                .ok_or(SqliteRecoveryError::Indeterminate)?,
        })
    }
}

impl RetainedObject {
    pub(super) fn bind_parent(path: &Path) -> Result<Self, SqliteRecoveryError> {
        let descriptor = open_existing_private_state_directory(path).map_err(indeterminate)?;
        let snapshot = FileSnapshot::validated(&descriptor, ObjectKind::PrivateDirectory)?;
        Ok(Self {
            path: path.to_path_buf(),
            kind: ObjectKind::PrivateDirectory,
            snapshot,
            descriptor,
            content_digest: None,
            cursor: Mutex::new(()),
        })
    }

    pub(super) fn bind_file(
        parent: &File,
        path: &Path,
        file_name: &OsStr,
    ) -> Result<Self, SqliteRecoveryError> {
        if path.file_name() != Some(file_name) {
            return Err(SqliteRecoveryError::Indeterminate);
        }
        let name = child_name(path)?;
        let descriptor = open_private_state_child(parent, name, PrivateFileAccess::Read)
            .map_err(indeterminate)?;
        let snapshot = FileSnapshot::validated(&descriptor, ObjectKind::PrivateFile)?;
        Ok(Self {
            path: path.to_path_buf(),
            kind: ObjectKind::PrivateFile,
            snapshot,
            descriptor,
            content_digest: None,
            cursor: Mutex::new(()),
        })
    }

    pub(super) fn revalidate(&self) -> Result<(), SqliteRecoveryError> {
        // Reopening only validates the name. Copying and fingerprinting always
        // read the original retained descriptor. The existing opener rechecks
        // owner/DACL and rejects all reparse points and additional hard links.
        let named = match self.kind {
            ObjectKind::PrivateDirectory => {
                open_existing_private_state_directory(&self.path).map_err(indeterminate)?
            }
            ObjectKind::PrivateFile => {
                let parent = self
                    .path
                    .parent()
                    .ok_or(SqliteRecoveryError::Indeterminate)?;
                let parent =
                    open_existing_private_state_directory(parent).map_err(indeterminate)?;
                let name = child_name(&self.path)?;
                open_private_state_child(&parent, name, PrivateFileAccess::Read)
                    .map_err(indeterminate)?
            }
        };
        if FileSnapshot::validated(&self.descriptor, self.kind)? != self.snapshot
            || FileSnapshot::validated(&named, self.kind)? != self.snapshot
        {
            return Err(SqliteRecoveryError::Indeterminate);
        }
        Ok(())
    }

    pub(super) fn read_exact_at(&self, buffer: &mut [u8], offset: u64) -> io::Result<()> {
        // Windows FileExt::seek_read changes the shared file cursor. Serialize
        // every internal read and restore the cursor even when the read fails;
        // guard clones share this mutex and never expose the descriptor.
        let _cursor = self
            .cursor
            .lock()
            .map_err(|_| io::Error::other("recovery descriptor cursor lock was poisoned"))?;
        let mut descriptor = &self.descriptor;
        let before = descriptor.stream_position()?;
        let read = descriptor
            .seek(SeekFrom::Start(offset))
            .and_then(|_| descriptor.read_exact(buffer));
        let restored = descriptor.seek(SeekFrom::Start(before));
        match (read, restored) {
            (Ok(()), Ok(_)) => Ok(()),
            (Err(error), _) | (Ok(()), Err(error)) => Err(error),
        }
    }
}

impl SqliteConfig {
    /// Create a private Windows main file before SQLite derives its sidecars.
    /// Existing state is validated, never re-owned or re-permissioned.
    pub fn prepare_private_bootstrap_database(
        &self,
        path: &Path,
    ) -> Result<(), SqliteRecoveryError> {
        if !path
            .parent()
            .is_some_and(|parent| same_path(parent, self.home()))
            || !same_path(
                &self.home().canonicalize().map_err(indeterminate)?,
                self.home(),
            )
        {
            return Err(SqliteRecoveryError::Indeterminate);
        }
        let parent = open_existing_private_state_directory(self.home()).map_err(indeterminate)?;
        let name = child_name(path)?;
        let file = open_private_state_child(&parent, name, PrivateFileAccess::Create)
            .map_err(indeterminate)?;
        FileSnapshot::validated(&file, ObjectKind::PrivateFile)?;
        // All raw file handles are disposed before the SQLite connection opens.
        drop(file);
        Ok(())
    }
}

pub(super) fn child_name(path: &Path) -> Result<&str, SqliteRecoveryError> {
    let name = path
        .file_name()
        .and_then(OsStr::to_str)
        .ok_or(SqliteRecoveryError::Indeterminate)?;
    // A named stream is not the single SQLite file whose identity we bind.
    if name.contains(':') {
        return Err(SqliteRecoveryError::Indeterminate);
    }
    Ok(name)
}

pub(super) fn same_path(left: &Path, right: &Path) -> bool {
    use std::path::Component;
    use std::path::Prefix;

    // AbsolutePathBuf uses native drive/UNC prefixes, while canonicalize emits
    // verbatim prefixes. Only that namespace spelling differs: do not resolve
    // symlinks, fold component case, or accept a different parent here.
    let mut left = left.components();
    let mut right = right.components();
    let (Some(Component::Prefix(left_prefix)), Some(Component::Prefix(right_prefix))) =
        (left.next(), right.next())
    else {
        return false;
    };
    let equal_prefix = match (left_prefix.kind(), right_prefix.kind()) {
        (
            Prefix::Disk(left) | Prefix::VerbatimDisk(left),
            Prefix::Disk(right) | Prefix::VerbatimDisk(right),
        ) => left == right,
        (
            Prefix::UNC(left_server, left_share) | Prefix::VerbatimUNC(left_server, left_share),
            Prefix::UNC(right_server, right_share) | Prefix::VerbatimUNC(right_server, right_share),
        ) => left_server == right_server && left_share == right_share,
        _ => false,
    };
    equal_prefix && left.eq(right)
}

struct CreatedFiles<'parent> {
    parent: &'parent File,
    files: Vec<(String, File)>,
}

impl<'parent> CreatedFiles<'parent> {
    fn new(parent: &'parent File) -> Self {
        Self {
            parent,
            files: Vec::new(),
        }
    }

    fn create(&mut self, path: &Path) -> Result<&mut File, SqliteRecoveryError> {
        let name = child_name(path)?.to_owned();
        let file = create_private_state_child(self.parent, &name).map_err(indeterminate)?;
        // Record the actual object before the first write or flush can fail.
        self.files.push((name, file));
        match self.files.last_mut() {
            Some((_, file)) => Ok(file),
            None => Err(SqliteRecoveryError::Indeterminate),
        }
    }

    fn write(&mut self, path: &Path, bytes: &[u8]) -> Result<(), SqliteRecoveryError> {
        let file = self.create(path)?;
        file.write_all(bytes).map_err(indeterminate)?;
        file.sync_all().map_err(indeterminate)
    }

    fn cleanup(self) -> Result<(), SqliteRecoveryError> {
        if self.files.is_empty() {
            return Ok(());
        }
        let mut failed = false;
        for (name, file) in self.files.into_iter().rev() {
            if discard_owned_private_state_child(self.parent, &name, &file).is_err() {
                failed = true;
            }
            // A successful disposition deletes only this object after its
            // retained creation handle closes. Failure leaves its bytes intact.
            drop(file);
        }
        if failed {
            return Err(SqliteRecoveryError::Indeterminate);
        }
        self.parent.sync_all().map_err(indeterminate)
    }
}

pub(super) fn materialize_copy(
    parent: &File,
    target: &Path,
    database: &[u8],
    wal: Option<&[u8]>,
    journal: Option<&[u8]>,
) -> Result<(), SqliteRecoveryError> {
    let mut created = CreatedFiles::new(parent);
    let result = (|| {
        created.write(target, database)?;
        if let Some(bytes) = wal {
            created.write(&super::sqlite_sidecar_path(target, "-wal"), bytes)?;
        }
        if let Some(bytes) = journal {
            created.write(&super::sqlite_sidecar_path(target, "-journal"), bytes)?;
        }
        parent.sync_all().map_err(indeterminate)
    })();
    if result.is_err() {
        created.cleanup()?;
    }
    result
}

#[cfg(test)]
#[path = "sqlite_recovery_windows_tests.rs"]
mod tests;
