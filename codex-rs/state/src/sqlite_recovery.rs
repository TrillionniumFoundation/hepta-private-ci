//! Fail-closed admission for recovery of existing SQLite evidence.
//!
//! A normal SQLite filename, including a descriptor pseudo-path, does not bind
//! SQLite's WAL and shared-memory opens to the same retained filesystem objects.
//! A pool can also reconnect after the caller inspected a different object.
//! Writer recovery still requires a qualified descriptor-backed VFS and a
//! current writer fence. Those entry points return `Unavailable`. The separate
//! cold-image API copies a retained descriptor into read-only memory; it cannot
//! replay sidecars or restore a writer, and requires independent cut validation.

use crate::SqliteConfig;
use sqlx::SqlitePool;
use std::fmt;
use std::path::Path;
use std::path::PathBuf;
use std::sync::Arc;

#[cfg(unix)]
#[path = "sqlite_bootstrap.rs"]
mod bootstrap;

#[path = "sqlite_recovery_image.rs"]
mod image;

#[cfg(any(unix, windows))]
#[path = "sqlite_recovery_content.rs"]
mod content;

#[cfg(windows)]
#[path = "sqlite_bootstrap_windows.rs"]
mod windows_bootstrap;
#[cfg(windows)]
#[path = "sqlite_windows_handles.rs"]
mod windows_handles;
#[cfg(windows)]
#[path = "sqlite_recovery_windows.rs"]
mod windows_recovery;
#[cfg(windows)]
#[path = "sqlite_windows_security.rs"]
mod windows_security;
#[cfg(all(test, windows))]
#[path = "sqlite_recovery_windows_tests.rs"]
mod windows_tests;
#[cfg(windows)]
use windows_recovery::RetainedObject;
#[cfg(windows)]
use windows_recovery::RetainedOptionalObject;
#[cfg(all(test, windows))]
use windows_recovery::descriptor_io;

#[cfg(unix)]
use std::ffi::CString;
#[cfg(unix)]
use std::ffi::OsStr;
#[cfg(any(unix, windows))]
use std::fs::File;
#[cfg(unix)]
use std::fs::Metadata;
#[cfg(unix)]
use std::fs::OpenOptions;
#[cfg(unix)]
use std::os::fd::AsRawFd;
#[cfg(unix)]
use std::os::fd::FromRawFd;
#[cfg(unix)]
use std::os::unix::ffi::OsStrExt;
#[cfg(unix)]
use std::os::unix::fs::MetadataExt;
#[cfg(unix)]
use std::os::unix::fs::OpenOptionsExt;

/// A stable, fail-closed result from SQLite recovery admission.
///
/// `Unavailable` means the input identities were validated but this build has
/// no safe connection mechanism. `Indeterminate` means the identities could
/// not be established or changed while they were retained. Neither result
/// grants read or write access.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
#[non_exhaustive]
pub enum SqliteRecoveryError {
    Unavailable,
    Indeterminate,
}

impl fmt::Display for SqliteRecoveryError {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::Unavailable => formatter.write_str(
                "SQLite recovery is unavailable: a descriptor-backed, single-connection VFS is required",
            ),
            Self::Indeterminate => formatter.write_str(
                "SQLite recovery is indeterminate: the complete immutable file identity was not established",
            ),
        }
    }
}

impl std::error::Error for SqliteRecoveryError {}

/// Retained, read-only filesystem identities for one recovery attempt.
///
/// This is not a recovery capability. A cold image can be copied into a separate
/// read-only memory database, but requires an independently authenticated cut
/// before its contents may be trusted. Clones share the same descriptors.
#[derive(Clone, Debug)]
pub struct ExistingSqliteRecoveryGuard {
    inner: Arc<RecoveryGuardInner>,
}

#[derive(Debug)]
struct RecoveryGuardInner {
    database_path: PathBuf,
    #[cfg(any(unix, windows))]
    parent: RetainedObject,
    #[cfg(any(unix, windows))]
    database: RetainedObject,
    #[cfg(any(unix, windows))]
    sidecars: [RetainedOptionalObject; 3],
}

fn is_configured_home(parent: Option<&Path>, home: &Path) -> bool {
    let Some(parent) = parent else {
        return false;
    };
    #[cfg(windows)]
    {
        windows_recovery::same_directory_spelling(parent, home)
    }
    #[cfg(not(windows))]
    {
        parent == home
    }
}

impl SqliteConfig {
    fn require_recovery_parent(&self, path: &Path) -> Result<(), SqliteRecoveryError> {
        if !self.has_recovery_parent(path) {
            return Err(SqliteRecoveryError::Indeterminate);
        }
        let parent = path.parent().ok_or(SqliteRecoveryError::Indeterminate)?;
        #[cfg(windows)]
        if windows_recovery::canonical_parent(parent)?
            != windows_recovery::canonical_parent(self.home())?
        {
            return Err(SqliteRecoveryError::Indeterminate);
        }
        #[cfg(not(windows))]
        if parent != self.home() {
            return Err(SqliteRecoveryError::Indeterminate);
        }
        Ok(())
    }

    /// Retain the parent, database, WAL, SHM, and rollback-journal identities.
    ///
    /// A complete retained file set of at most 128 MiB per file and 256 MiB
    /// total is also fingerprinted through those descriptors. SHM participates
    /// in this fingerprint budget. Oversized sets retain identities only and
    /// cannot pass content verification; binding alone grants no access.
    ///
    /// Retained descriptors are read-only. Unix uses `O_NOFOLLOW`; Windows
    /// opens direct children with reparse-point admission and denies write/delete
    /// sharing. This operation never creates, truncates, renames, changes an ACL
    /// or mode, checkpoints, or opens SQLite.
    pub fn bind_existing_recovery_database(
        &self,
        path: &Path,
    ) -> Result<ExistingSqliteRecoveryGuard, SqliteRecoveryError> {
        self.require_recovery_parent(path)?;
        ExistingSqliteRecoveryGuard::bind(path)
    }

    // Match only the local drive namespace spellings accepted by the retained
    // Windows backend. This is a path precondition, never a file-identity proof.
    fn has_recovery_parent(&self, path: &Path) -> bool {
        if !is_configured_home(path.parent(), self.home()) {
            return false;
        }
        let Some(parent) = path.parent() else {
            return false;
        };
        #[cfg(not(windows))]
        {
            parent == self.home()
        }
        #[cfg(windows)]
        {
            use std::path::Component;
            use std::path::Prefix;

            let mut actual = parent.components();
            let mut expected = self.home().components();
            let (Some(Component::Prefix(actual_drive)), Some(Component::Prefix(expected_drive))) =
                (actual.next(), expected.next())
            else {
                return false;
            };
            let same_drive = matches!(
                (actual_drive.kind(), expected_drive.kind()),
                (
                    Prefix::Disk(left) | Prefix::VerbatimDisk(left),
                    Prefix::Disk(right) | Prefix::VerbatimDisk(right),
                ) if left == right
            );
            if !same_drive
                || !matches!(actual.next(), Some(Component::RootDir))
                || !matches!(expected.next(), Some(Component::RootDir))
            {
                return false;
            }
            loop {
                match (actual.next(), expected.next()) {
                    (Some(Component::Normal(left)), Some(Component::Normal(right)))
                        if left == right => {}
                    (None, None) => return true,
                    _ => return false,
                }
            }
        }
    }

    /// Fail closed instead of returning a reconnect-capable inspection pool.
    pub async fn open_immutable_recovery_pool(
        &self,
        guard: &ExistingSqliteRecoveryGuard,
    ) -> Result<SqlitePool, SqliteRecoveryError> {
        guard.revalidate_for(self)?;
        Err(SqliteRecoveryError::Unavailable)
    }

    /// Fail closed instead of opening a path-based recovery writer.
    ///
    /// A positive implementation must use the retained database and sidecar
    /// descriptors through a qualified VFS, enforce a current writer fence,
    /// and disable implicit reconnect before this can return a pool.
    pub async fn open_identity_bound_durable_evidence_pool(
        &self,
        guard: ExistingSqliteRecoveryGuard,
    ) -> Result<SqlitePool, SqliteRecoveryError> {
        guard.revalidate_for(self)?;
        Err(SqliteRecoveryError::Unavailable)
    }
}

impl ExistingSqliteRecoveryGuard {
    #[cfg(unix)]
    fn bind(database_path: &Path) -> Result<Self, SqliteRecoveryError> {
        let parent_path = database_path
            .parent()
            .ok_or(SqliteRecoveryError::Indeterminate)?;
        let canonical_parent = parent_path.canonicalize().map_err(indeterminate)?;
        if canonical_parent != parent_path {
            return Err(SqliteRecoveryError::Indeterminate);
        }

        let parent = RetainedObject::bind_parent(parent_path)?;
        let database_name = database_path
            .file_name()
            .ok_or(SqliteRecoveryError::Indeterminate)?;
        let mut database =
            RetainedObject::bind_file(&parent.descriptor, database_path, database_name)?;
        let mut sidecars = [
            RetainedOptionalObject::bind(
                &parent.descriptor,
                sqlite_sidecar_path(database_path, "-wal"),
            )?,
            RetainedOptionalObject::bind(
                &parent.descriptor,
                sqlite_sidecar_path(database_path, "-shm"),
            )?,
            RetainedOptionalObject::bind(
                &parent.descriptor,
                sqlite_sidecar_path(database_path, "-journal"),
            )?,
        ];
        // Identity admission remains available for oversized files. Such a
        // guard has no content qualification and cannot pass byte verification.
        // The fingerprint budget includes SHM, even though copying excludes it.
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

    #[cfg(not(any(unix, windows)))]
    fn bind(database_path: &Path) -> Result<Self, SqliteRecoveryError> {
        let _ = database_path;
        Err(SqliteRecoveryError::Indeterminate)
    }

    /// Revalidate bound paths, metadata, and every retained file's byte digest.
    ///
    /// An identity-only guard outside the fingerprint budget is `Unavailable`,
    /// never a successful content proof. Reads use retained descriptors without
    /// changing their shared offsets. This is not an atomic filesystem snapshot,
    /// a current-cut witness, or a writer fence; no SQLite inspection is opened.
    pub fn verify_inspection_unchanged(&self) -> Result<(), SqliteRecoveryError> {
        self.revalidate()
    }

    fn revalidate_for(&self, config: &SqliteConfig) -> Result<(), SqliteRecoveryError> {
        config.require_recovery_parent(&self.inner.database_path)?;
        self.revalidate()
    }

    #[cfg(any(unix, windows))]
    fn revalidate_metadata_for(&self, config: &SqliteConfig) -> Result<(), SqliteRecoveryError> {
        config.require_recovery_parent(&self.inner.database_path)?;
        self.revalidate_metadata()
    }

    #[cfg(any(unix, windows))]
    fn revalidate_metadata(&self) -> Result<(), SqliteRecoveryError> {
        self.inner.parent.revalidate()?;
        self.inner.database.revalidate()?;
        for sidecar in &self.inner.sidecars {
            sidecar.revalidate()?;
        }
        Ok(())
    }

    #[cfg(any(unix, windows))]
    fn revalidate(&self) -> Result<(), SqliteRecoveryError> {
        self.revalidate_metadata()?;
        self.inner.database.revalidate_content()?;
        for sidecar in &self.inner.sidecars {
            if let RetainedOptionalObject::Present(object) = sidecar {
                object.revalidate_content()?;
            }
        }
        self.revalidate_metadata()
    }

    #[cfg(not(any(unix, windows)))]
    fn revalidate(&self) -> Result<(), SqliteRecoveryError> {
        Err(SqliteRecoveryError::Indeterminate)
    }
}

#[cfg(any(unix, windows))]
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
enum ObjectKind {
    PrivateDirectory,
    PrivateFile,
}

#[cfg(unix)]
#[derive(Debug)]
struct RetainedObject {
    path: PathBuf,
    kind: ObjectKind,
    snapshot: FileSnapshot,
    descriptor: File,
    content_digest: Option<[u8; 32]>,
}

#[cfg(unix)]
impl RetainedObject {
    fn read_exact_at(&self, bytes: &mut [u8], offset: u64) -> std::io::Result<()> {
        use std::os::unix::fs::FileExt;
        self.descriptor.read_exact_at(bytes, offset)
    }

    fn bind_parent(path: &Path) -> Result<Self, SqliteRecoveryError> {
        let before = std::fs::symlink_metadata(path).map_err(indeterminate)?;
        let snapshot = FileSnapshot::validated(&before, ObjectKind::PrivateDirectory)?;
        let descriptor = OpenOptions::new()
            .read(true)
            .custom_flags(libc::O_CLOEXEC | libc::O_DIRECTORY | libc::O_NOFOLLOW | libc::O_NONBLOCK)
            .open(path)
            .map_err(indeterminate)?;
        let opened = FileSnapshot::validated(
            &descriptor.metadata().map_err(indeterminate)?,
            ObjectKind::PrivateDirectory,
        )?;
        if opened != snapshot {
            return Err(SqliteRecoveryError::Indeterminate);
        }
        Ok(Self {
            path: path.to_path_buf(),
            kind: ObjectKind::PrivateDirectory,
            snapshot,
            descriptor,
            content_digest: None,
        })
    }

    fn bind_file(
        parent: &File,
        path: &Path,
        file_name: &OsStr,
    ) -> Result<Self, SqliteRecoveryError> {
        let before = std::fs::symlink_metadata(path).map_err(indeterminate)?;
        let snapshot = FileSnapshot::validated(&before, ObjectKind::PrivateFile)?;
        let descriptor = openat_read_only(parent, file_name)?;
        let opened = FileSnapshot::validated(
            &descriptor.metadata().map_err(indeterminate)?,
            ObjectKind::PrivateFile,
        )?;
        if opened != snapshot {
            return Err(SqliteRecoveryError::Indeterminate);
        }
        Ok(Self {
            path: path.to_path_buf(),
            kind: ObjectKind::PrivateFile,
            snapshot,
            descriptor,
            content_digest: None,
        })
    }

    fn revalidate(&self) -> Result<(), SqliteRecoveryError> {
        let path_snapshot = FileSnapshot::validated(
            &std::fs::symlink_metadata(&self.path).map_err(indeterminate)?,
            self.kind,
        )?;
        let descriptor_snapshot = FileSnapshot::validated(
            &self.descriptor.metadata().map_err(indeterminate)?,
            self.kind,
        )?;
        if path_snapshot != self.snapshot || descriptor_snapshot != self.snapshot {
            return Err(SqliteRecoveryError::Indeterminate);
        }
        Ok(())
    }
}

#[cfg(unix)]
#[derive(Debug)]
enum RetainedOptionalObject {
    Absent(PathBuf),
    Present(RetainedObject),
}

#[cfg(unix)]
impl RetainedOptionalObject {
    fn bind(parent: &File, path: PathBuf) -> Result<Self, SqliteRecoveryError> {
        match std::fs::symlink_metadata(&path) {
            Ok(_) => {
                let file_name = path.file_name().ok_or(SqliteRecoveryError::Indeterminate)?;
                RetainedObject::bind_file(parent, &path, file_name).map(Self::Present)
            }
            Err(error) if error.kind() == std::io::ErrorKind::NotFound => Ok(Self::Absent(path)),
            Err(_) => Err(SqliteRecoveryError::Indeterminate),
        }
    }

    fn revalidate(&self) -> Result<(), SqliteRecoveryError> {
        match self {
            Self::Absent(path) => match std::fs::symlink_metadata(path) {
                Err(error) if error.kind() == std::io::ErrorKind::NotFound => Ok(()),
                Ok(_) | Err(_) => Err(SqliteRecoveryError::Indeterminate),
            },
            Self::Present(object) => object.revalidate(),
        }
    }
}

#[cfg(unix)]
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
struct FileSnapshot {
    device: u64,
    inode: u64,
    mode: u32,
    owner: u32,
    links: u64,
    length: u64,
    modified_seconds: i64,
    modified_nanoseconds: i64,
    changed_seconds: i64,
    changed_nanoseconds: i64,
}

#[cfg(unix)]
impl FileSnapshot {
    fn validated(metadata: &Metadata, kind: ObjectKind) -> Result<Self, SqliteRecoveryError> {
        let mode = metadata.mode() & 0o7777;
        // SAFETY: `geteuid` has no preconditions and does not dereference memory.
        let effective_user = unsafe { libc::geteuid() };
        let valid = match kind {
            ObjectKind::PrivateDirectory => {
                metadata.is_dir()
                    && !metadata.file_type().is_symlink()
                    && metadata.uid() == effective_user
                    && mode == 0o700
            }
            ObjectKind::PrivateFile => {
                metadata.is_file()
                    && !metadata.file_type().is_symlink()
                    && metadata.uid() == effective_user
                    && mode == 0o600
                    && metadata.nlink() == 1
            }
        };
        if !valid {
            return Err(SqliteRecoveryError::Indeterminate);
        }
        Ok(Self {
            device: metadata.dev(),
            inode: metadata.ino(),
            mode: metadata.mode(),
            owner: metadata.uid(),
            links: metadata.nlink(),
            length: metadata.len(),
            modified_seconds: metadata.mtime(),
            modified_nanoseconds: metadata.mtime_nsec(),
            changed_seconds: metadata.ctime(),
            changed_nanoseconds: metadata.ctime_nsec(),
        })
    }
}

#[cfg(unix)]
fn openat_read_only(parent: &File, file_name: &OsStr) -> Result<File, SqliteRecoveryError> {
    let file_name =
        CString::new(file_name.as_bytes()).map_err(|_| SqliteRecoveryError::Indeterminate)?;
    // SAFETY: the retained parent descriptor and NUL-terminated name are valid
    // for this call. The returned descriptor is checked before it is wrapped.
    let descriptor = unsafe {
        libc::openat(
            parent.as_raw_fd(),
            file_name.as_ptr(),
            libc::O_RDONLY | libc::O_CLOEXEC | libc::O_NOFOLLOW | libc::O_NONBLOCK,
        )
    };
    if descriptor < 0 {
        return Err(SqliteRecoveryError::Indeterminate);
    }
    // SAFETY: `openat` returned a new owned descriptor, transferred exactly
    // once to `File` here.
    Ok(unsafe { File::from_raw_fd(descriptor) })
}

#[cfg(any(unix, windows))]
fn sqlite_sidecar_path(database_path: &Path, suffix: &str) -> PathBuf {
    let mut path = database_path.as_os_str().to_os_string();
    path.push(suffix);
    PathBuf::from(path)
}

#[cfg(any(unix, windows))]
#[track_caller]
fn indeterminate(_error: std::io::Error) -> SqliteRecoveryError {
    #[cfg(windows)]
    eprintln!(
        "Windows SQLite recovery I/O failed at {}: {_error}",
        std::panic::Location::caller()
    );
    SqliteRecoveryError::Indeterminate
}

#[cfg(all(test, unix))]
#[path = "sqlite_recovery_tests.rs"]
mod tests;
