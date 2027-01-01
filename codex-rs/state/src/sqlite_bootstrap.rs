//! Private main-file initialization before SQLite derives sidecar permissions.

use super::*;
use std::os::unix::fs::PermissionsExt;

// Only creation/normalization/descriptor disposal is serialized. This is not
// a migration lock. Every ordinary bootstrap caller must pass this gate before
// opening SQLite, so no caller can observe our new main inode while its raw
// descriptor is still alive. Existing live SQLite pools need no raw descriptor.
static BOOTSTRAP_CREATION: std::sync::Mutex<()> = std::sync::Mutex::new(());

impl SqliteConfig {
    /// Prepare one owner-held private main file before opening a bootstrap pool.
    ///
    /// Only newly created files are permission-normalized. Existing files must
    /// already satisfy the recovery filesystem owner's private-file checks.
    /// Existing files are checked through metadata only: closing an unrelated
    /// descriptor could discard another live SQLite connection's POSIX locks.
    /// New descriptors are closed inside the process-local creation gate before
    /// this method returns. Creation uses the retained parent descriptor and
    /// verifies both named identities before returning. This is not a migration
    /// barrier, recovery capability or descriptor-backed VFS; later SQLite
    /// pathname opens remain vulnerable to hostile same-user replacement or
    /// callers bypassing this protocol.
    pub fn prepare_private_bootstrap_database(
        &self,
        path: &Path,
    ) -> Result<(), SqliteRecoveryError> {
        let _creation = BOOTSTRAP_CREATION
            .lock()
            .map_err(|_| SqliteRecoveryError::Indeterminate)?;
        if path.parent() != Some(self.home())
            || self.home().canonicalize().map_err(indeterminate)? != self.home()
        {
            return Err(SqliteRecoveryError::Indeterminate);
        }
        let parent = RetainedObject::bind_parent(self.home())?;
        validate_bootstrap_parent(&parent)?;
        let file_name = path.file_name().ok_or(SqliteRecoveryError::Indeterminate)?;
        let file = match create_bootstrap_file_at(&parent.descriptor, file_name) {
            Ok(file) => file,
            Err(error) if error.kind() == std::io::ErrorKind::AlreadyExists => {
                FileSnapshot::validated(
                    &std::fs::symlink_metadata(path).map_err(indeterminate)?,
                    ObjectKind::PrivateFile,
                )?;
                validate_bootstrap_parent(&parent)?;
                return Ok(());
            }
            Err(error) => return Err(indeterminate(error)),
        };
        initialize_created_bootstrap_file(&parent, path, file)
    }
}

fn create_bootstrap_file_at(parent: &File, name: &OsStr) -> std::io::Result<File> {
    let name = CString::new(name.as_bytes())
        .map_err(|error| std::io::Error::new(std::io::ErrorKind::InvalidInput, error))?;
    // Use a C integer for the variadic argument: Darwin's mode_t is u16.
    let mode: libc::c_uint = 0o600;
    // SAFETY: the retained directory descriptor and NUL-terminated direct-child
    // name are valid. Only a successful, newly owned descriptor is transferred.
    let descriptor = unsafe {
        libc::openat(
            parent.as_raw_fd(),
            name.as_ptr(),
            libc::O_RDWR
                | libc::O_CREAT
                | libc::O_EXCL
                | libc::O_CLOEXEC
                | libc::O_NOFOLLOW
                | libc::O_NONBLOCK,
            mode,
        )
    };
    if descriptor < 0 {
        return Err(std::io::Error::last_os_error());
    }
    // SAFETY: openat returned a new descriptor owned by this call.
    Ok(unsafe { File::from_raw_fd(descriptor) })
}

fn initialize_created_bootstrap_file(
    parent: &RetainedObject,
    path: &Path,
    file: File,
) -> Result<(), SqliteRecoveryError> {
    let opened = file.metadata().map_err(indeterminate)?;
    let named = std::fs::symlink_metadata(path).map_err(indeterminate)?;
    if !opened.is_file()
        || opened.nlink() != 1
        || opened.uid() != parent.snapshot.owner
        || opened.len() != 0
        || opened.mode() & 0o077 != 0
        || !named.is_file()
        || named.dev() != opened.dev()
        || named.ino() != opened.ino()
    {
        return Err(SqliteRecoveryError::Indeterminate);
    }
    validate_bootstrap_parent(parent)?;
    // A restrictive umask can remove owner bits. Normalize only this exclusive
    // newly created descriptor. Never chmod an existing pathname or database.
    file.set_permissions(std::fs::Permissions::from_mode(/*mode*/ 0o600))
        .map_err(indeterminate)?;
    validate_created_bootstrap_file(parent, path, &file)?;
    file.sync_all().map_err(indeterminate)?;
    parent.descriptor.sync_all().map_err(indeterminate)?;
    validate_created_bootstrap_file(parent, path, &file)?;
    // Do not retain this raw fd once a SQLite connection may acquire POSIX locks.
    drop(file);
    Ok(())
}

fn validate_bootstrap_parent(parent: &RetainedObject) -> Result<(), SqliteRecoveryError> {
    let opened = FileSnapshot::validated(
        &parent.descriptor.metadata().map_err(indeterminate)?,
        ObjectKind::PrivateDirectory,
    )?;
    let named = FileSnapshot::validated(
        &std::fs::symlink_metadata(&parent.path).map_err(indeterminate)?,
        ObjectKind::PrivateDirectory,
    )?;
    // Creating a child legitimately changes directory size and timestamps.
    // Its device, inode, owner and private mode must still identify our parent.
    let identity = |value: FileSnapshot| (value.device, value.inode, value.owner, value.mode);
    if identity(opened) != identity(parent.snapshot) || identity(named) != identity(parent.snapshot)
    {
        return Err(SqliteRecoveryError::Indeterminate);
    }
    Ok(())
}

fn validate_created_bootstrap_file(
    parent: &RetainedObject,
    path: &Path,
    file: &File,
) -> Result<(), SqliteRecoveryError> {
    validate_bootstrap_parent(parent)?;
    let opened = FileSnapshot::validated(
        &file.metadata().map_err(indeterminate)?,
        ObjectKind::PrivateFile,
    )?;
    let named = FileSnapshot::validated(
        &std::fs::symlink_metadata(path).map_err(indeterminate)?,
        ObjectKind::PrivateFile,
    )?;
    if opened != named || opened.length != 0 {
        return Err(SqliteRecoveryError::Indeterminate);
    }
    validate_bootstrap_parent(parent)
}

#[cfg(test)]
#[path = "sqlite_bootstrap_tests.rs"]
mod tests;
