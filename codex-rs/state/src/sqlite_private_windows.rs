//! A private local NTFS namespace retained by every real SQLite connection.
//!
//! This supplies filesystem identity and the existing five-connection durable
//! profile. The caller still owns authentication, writer leases and recovery.
//! It does not admit a historical image or manufacture an authority checkpoint.

use super::SqliteConfig;
use codex_utils_path::PrivateFileAccess;
use codex_utils_path::create_private_state_child;
use codex_utils_path::open_existing_private_state_directory;
use codex_utils_path::open_private_state_child;
use codex_utils_path::same_file_handles;
use libsqlite3_sys as ffi;
use log::LevelFilter;
use sqlx::ConnectOptions;
use sqlx::Connection;
use sqlx::Error;
use sqlx::SqlitePool;
use sqlx::sqlite::SqliteConnectOptions;
use sqlx::sqlite::SqliteJournalMode;
use sqlx::sqlite::SqlitePoolOptions;
use sqlx::sqlite::SqliteSynchronous;
use std::fs::File;
use std::fs::OpenOptions;
use std::io;
use std::os::windows::fs::OpenOptionsExt;
use std::os::windows::io::AsRawHandle;
use std::os::windows::io::BorrowedHandle;
use std::path::Component;
use std::path::Path;
use std::path::PathBuf;
use std::path::Prefix;
use std::sync::Arc;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::Ordering;
use std::time::Duration;
use windows_sys::Win32::Storage::FileSystem::FILE_FLAG_OPEN_REPARSE_POINT;
use windows_sys::Win32::Storage::FileSystem::FILE_SHARE_READ;
use windows_sys::Win32::Storage::FileSystem::FILE_SHARE_WRITE;
use windows_sys::Win32::Storage::FileSystem::GetDriveTypeW;
use windows_sys::Win32::Storage::FileSystem::GetVolumeInformationByHandleW;
use windows_sys::Win32::System::WindowsProgramming::DRIVE_FIXED;

impl SqliteConfig {
    /// Open an existing private database on local fixed NTFS, retaining its
    /// directory, main file, WAL and SHM through every connection's native close.
    ///
    /// Missing WAL/SHM files are created privately without replacing existing
    /// bytes. Existing security is validated, never repaired. PERSIST_WAL keeps
    /// those names stable across reconnects; WAL/FULL, foreign keys, recursive
    /// triggers, the five-second busy timeout and five-connection limit remain.
    /// Any observed identity/security drift permanently refuses later commits.
    pub async fn open_private_windows_durable_evidence_pool(
        &self,
        path: &Path,
    ) -> Result<SqlitePool, Error> {
        let namespace = Arc::new(PrivateNamespace::bind(self.home(), path)?);
        let reuse = Arc::clone(&namespace);
        let options = SqliteConnectOptions::new()
            .filename(path)
            .create_if_missing(/*create*/ false)
            .journal_mode(SqliteJournalMode::Wal)
            .synchronous(SqliteSynchronous::Full)
            .foreign_keys(/*on*/ true)
            .pragma("recursive_triggers", "ON")
            .busy_timeout(Duration::from_secs(/*secs*/ 5))
            .log_statements(LevelFilter::Off)
            // Options carry the guard before the first open, including a
            // cancelled connection future. SQLx drops its per-connection copy
            // after closing the native SQLite handle, not with its hooks.
            .retain_until_closed(Arc::clone(&namespace));
        SqlitePoolOptions::new()
            .max_connections(/*max*/ 5)
            .after_connect(move |connection, _metadata| {
                let namespace = Arc::clone(&namespace);
                Box::pin(async move {
                    namespace.validate()?;
                    let mut handle = connection.lock_handle().await?;
                    let database = handle.as_raw_handle().as_ptr();
                    if let Err(error) = bind_native_handle(database, &namespace) {
                        namespace.admitted.store(/*val*/ false, Ordering::Release);
                        return Err(Error::Io(error));
                    }
                    // The hook only reads a monotonic flag. Filesystem I/O and
                    // SQLite calls stay outside the synchronous commit hook.
                    handle.set_commit_hook(move || namespace.admitted.load(Ordering::Acquire));
                    Ok(())
                })
            })
            .before_acquire(move |connection, _metadata| {
                let namespace = Arc::clone(&reuse);
                Box::pin(async move {
                    if connection.is_in_transaction() {
                        return Ok(false);
                    }
                    namespace.validate()?;
                    Ok(true)
                })
            })
            .connect_with(options)
            .await
    }
}

struct PrivateNamespace {
    directory: File,
    home: PathBuf,
    files: Vec<(String, File)>,
    admitted: AtomicBool,
}

impl PrivateNamespace {
    fn bind(home: &Path, path: &Path) -> io::Result<Self> {
        let parent = path.parent().ok_or_else(unsafe_namespace)?;
        if !path.is_absolute() || path.components().any(|c| matches!(c, Component::ParentDir)) {
            return Err(unsafe_namespace());
        }
        let directory = open_existing_private_state_directory(home)?;
        let supplied = open_existing_private_state_directory(parent)?;
        if !same_file_handles(&directory, &supplied)? {
            return Err(unsafe_namespace());
        }
        require_fixed_ntfs(home, &directory)?;
        let name = path
            .file_name()
            .and_then(|n| n.to_str())
            .ok_or_else(unsafe_namespace)?;
        if name
            .chars()
            .any(|c| c.is_control() || ":/\\<>\"|?*".contains(c))
            || name.ends_with(['.', ' '])
            || name.encode_utf16().count() > 240
        {
            return Err(unsafe_namespace());
        }
        let mut files = Vec::with_capacity(/*capacity*/ 3);
        for suffix in ["", "-wal", "-shm"] {
            let name = format!("{name}{suffix}");
            let checked = if suffix.is_empty() {
                open_private_state_child(&directory, &name, PrivateFileAccess::Write)?
            } else {
                match create_private_state_child(&directory, &name) {
                    Ok(file) => {
                        file.sync_all()?;
                        directory.sync_all()?;
                        file
                    }
                    Err(error) if error.kind() == io::ErrorKind::AlreadyExists => {
                        open_private_state_child(&directory, &name, PrivateFileAccess::Write)?
                    }
                    Err(error) => return Err(error),
                }
            };
            // Excluding DELETE sharing pins the exact name while SQLite may
            // read, write, grow and map the already-private file normally.
            let pinned = OpenOptions::new()
                .read(true)
                .write(true)
                .custom_flags(FILE_FLAG_OPEN_REPARSE_POINT)
                .share_mode(FILE_SHARE_READ | FILE_SHARE_WRITE)
                .open(home.join(&name))?;
            if !same_file_handles(&checked, &pinned)? {
                return Err(unsafe_namespace());
            }
            files.push((name, pinned));
        }
        let result = Self {
            directory,
            home: home.to_owned(),
            files,
            admitted: AtomicBool::new(/*v*/ true),
        };
        result.validate()?;
        Ok(result)
    }

    fn validate(&self) -> io::Result<()> {
        let result = (|| {
            if !self.admitted.load(Ordering::Acquire) {
                return Err(unsafe_namespace());
            }
            let directory = open_existing_private_state_directory(&self.home)?;
            if !same_file_handles(&self.directory, &directory)? {
                return Err(unsafe_namespace());
            }
            for (name, retained) in &self.files {
                let named = open_private_state_child(&directory, name, PrivateFileAccess::Write)?;
                if !same_file_handles(retained, &named)? {
                    return Err(unsafe_namespace());
                }
            }
            Ok(())
        })();
        if result.is_err() {
            self.admitted.store(/*val*/ false, Ordering::Release);
        }
        result
    }
}

fn bind_native_handle(database: *mut ffi::sqlite3, namespace: &PrivateNamespace) -> io::Result<()> {
    let mut persist: std::ffi::c_int = 1;
    let mut raw: *mut std::ffi::c_void = std::ptr::null_mut();
    // SAFETY: the caller retains SQLx's exclusive LockedSqliteHandle. All
    // pointers have the exact argument layout of these documented controls.
    let set = unsafe {
        ffi::sqlite3_file_control(
            database,
            c"main".as_ptr(),
            ffi::SQLITE_FCNTL_PERSIST_WAL,
            std::ptr::from_mut(&mut persist).cast(),
        )
    };
    persist = -1;
    let get = unsafe {
        ffi::sqlite3_file_control(
            database,
            c"main".as_ptr(),
            ffi::SQLITE_FCNTL_PERSIST_WAL,
            std::ptr::from_mut(&mut persist).cast(),
        )
    };
    let native = unsafe {
        ffi::sqlite3_file_control(
            database,
            c"main".as_ptr(),
            ffi::SQLITE_FCNTL_WIN32_GET_HANDLE,
            std::ptr::from_mut(&mut raw).cast(),
        )
    };
    if set != ffi::SQLITE_OK
        || get != ffi::SQLITE_OK
        || persist != 1
        || native != ffi::SQLITE_OK
        || raw.is_null()
        || raw as isize == -1
    {
        return Err(unsafe_namespace());
    }
    // SAFETY: SQLite owns this live handle while LockedSqliteHandle is held.
    // Duplicate it; never close or take ownership of SQLite's borrowed handle.
    let duplicate = unsafe { BorrowedHandle::borrow_raw(raw) }.try_clone_to_owned()?;
    let opened = File::from(duplicate);
    if !same_file_handles(&namespace.files[0].1, &opened)? {
        return Err(unsafe_namespace());
    }
    namespace.validate()
}

fn require_fixed_ntfs(home: &Path, directory: &File) -> io::Result<()> {
    let Some(Component::Prefix(prefix)) = home.components().next() else {
        return Err(unsafe_namespace());
    };
    let drive = match prefix.kind() {
        Prefix::Disk(drive) | Prefix::VerbatimDisk(drive) => drive,
        _ => return Err(unsafe_namespace()),
    };
    let root = [u16::from(drive), u16::from(b':'), u16::from(b'\\'), 0];
    let mut filesystem = [0_u16; 32];
    // SAFETY: the root is NUL terminated, directory owns its borrowed handle,
    // and the output buffer has exactly the supplied length.
    let fixed = unsafe { GetDriveTypeW(root.as_ptr()) } == DRIVE_FIXED;
    let known = unsafe {
        GetVolumeInformationByHandleW(
            directory.as_raw_handle() as _,
            std::ptr::null_mut(),
            0,
            std::ptr::null_mut(),
            std::ptr::null_mut(),
            std::ptr::null_mut(),
            filesystem.as_mut_ptr(),
            filesystem.len() as u32,
        )
    } != 0;
    if !fixed || !known || filesystem[..5] != [78, 84, 70, 83, 0] {
        return Err(unsafe_namespace());
    }
    Ok(())
}

fn unsafe_namespace() -> io::Error {
    io::Error::new(
        io::ErrorKind::PermissionDenied,
        "private SQLite namespace is not retained",
    )
}

#[cfg(test)]
#[path = "sqlite_private_windows_tests.rs"]
mod tests;
