use std::fs::File;
#[cfg(not(windows))]
use std::fs::OpenOptions;
use std::io::Read;
use std::io::Seek;
use std::io::SeekFrom;
use std::io::Write;
use std::path::Path;
use std::path::PathBuf;

use serde::Serialize;
use serde_json::Value;
use sha2::Digest;
use sha2::Sha256;

use crate::AcceptanceError;

#[cfg(windows)]
#[path = "durable_windows.rs"]
mod windows;

pub(crate) const SIDECAR_LOCK_FILE: &str = ".operator-acceptance.lock";
pub(crate) const MAX_SMALL_FILE_BYTES: usize = 1024 * 1024;
pub(crate) const MAX_ARTIFACT_BYTES: u64 = 2 * 1024 * 1024 * 1024;

pub(crate) fn canonical_json<T: Serialize>(value: &T) -> Result<Vec<u8>, AcceptanceError> {
    let mut value = serde_json::to_value(value)
        .map_err(|error| AcceptanceError::Serialization(error.to_string()))?;
    sort_value(&mut value);
    serde_json::to_vec(&value).map_err(|error| AcceptanceError::Serialization(error.to_string()))
}

pub(crate) fn sha256(bytes: &[u8]) -> String {
    format!("{:x}", Sha256::digest(bytes))
}

pub(crate) fn secure_root(path: &Path, label: &str) -> Result<PathBuf, AcceptanceError> {
    if !path.is_absolute() {
        return Err(invalid(format!("{label} must be absolute")));
    }
    #[cfg(windows)]
    let _directory = windows::DirectoryGuard::open(path, false)?;
    let canonical = path.canonicalize()?;
    if canonical != path {
        return Err(invalid(format!(
            "{label} must already be canonical and contain no symlink components"
        )));
    }
    verify_secure_directory(&canonical, label)?;
    Ok(canonical)
}

pub(crate) fn secure_canonical_file_path(
    path: &Path,
    label: &str,
) -> Result<PathBuf, AcceptanceError> {
    if !path.is_absolute() {
        return Err(invalid(format!("{label} must be absolute")));
    }
    #[cfg(windows)]
    let (_file, _directory) = windows::open_input(path)?;
    let canonical = path.canonicalize()?;
    if canonical != path {
        return Err(invalid(format!(
            "{label} must already be canonical and contain no symlink components"
        )));
    }
    let metadata = std::fs::symlink_metadata(&canonical)?;
    verify_regular_metadata(&metadata, label)?;
    #[cfg(windows)]
    windows::verify_path(&canonical, label)?;
    Ok(canonical)
}

pub(crate) fn verify_secure_directory(path: &Path, label: &str) -> Result<(), AcceptanceError> {
    let metadata = std::fs::symlink_metadata(path)?;
    if metadata.file_type().is_symlink() || !metadata.is_dir() {
        return Err(invalid(format!("{label} must be a real directory")));
    }
    verify_private_mode(&metadata, label)?;
    #[cfg(windows)]
    windows::DirectoryGuard::open(path, false)?;
    Ok(())
}

pub(crate) fn secure_read(path: &Path, max_bytes: usize) -> Result<Vec<u8>, AcceptanceError> {
    secure_read_with_snapshot(path, max_bytes).map(|(bytes, _)| bytes)
}

/// Read and retain the original open file's metadata from the same verified
/// descriptor. A second pathname lookup cannot prove which inode supplied
/// bytes during a concurrent replacement.
pub(crate) fn secure_read_with_snapshot(
    path: &Path,
    max_bytes: usize,
) -> Result<(Vec<u8>, std::fs::Metadata), AcceptanceError> {
    #[cfg(not(windows))]
    let mut file = {
        let mut options = OpenOptions::new();
        options.read(true);
        #[cfg(unix)]
        {
            use std::os::unix::fs::OpenOptionsExt;
            options.custom_flags(libc::O_CLOEXEC | libc::O_NOFOLLOW);
        }
        options.open(path)?
    };
    #[cfg(windows)]
    let (mut file, _directory) = windows::open_input(path)?;
    let before = file.metadata()?;
    verify_regular_metadata(&before, "input artifact")?;
    #[cfg(windows)]
    let windows_before = windows::FileSnapshot::capture(&file, "input artifact")?;
    if before.len() > max_bytes as u64 {
        return Err(invalid("input artifact exceeds its read bound"));
    }
    let mut bytes = Vec::new();
    (&mut file)
        .take(max_bytes.saturating_add(1) as u64)
        .read_to_end(&mut bytes)?;
    if bytes.len() > max_bytes {
        return Err(invalid("input artifact exceeds its read bound"));
    }
    #[cfg(windows)]
    windows::verify_unchanged(&file, path, &windows_before, "input artifact")?;
    let after_fd = file.metadata()?;
    let after_path = std::fs::metadata(path)?;
    let after_link = std::fs::symlink_metadata(path)?;
    if after_link.file_type().is_symlink()
        || !same_file_snapshot(&before, &after_fd)
        || !same_file_snapshot(&before, &after_path)
    {
        return Err(invalid("input artifact changed while it was read"));
    }
    Ok((bytes, before))
}

pub(crate) fn secure_hash(path: &Path) -> Result<(String, u64), AcceptanceError> {
    #[cfg(not(windows))]
    let mut file = {
        let mut options = OpenOptions::new();
        options.read(true);
        #[cfg(unix)]
        {
            use std::os::unix::fs::OpenOptionsExt;
            options.custom_flags(libc::O_CLOEXEC | libc::O_NOFOLLOW);
        }
        options.open(path)?
    };
    #[cfg(windows)]
    let (mut file, _directory) = windows::open_input(path)?;
    let before = file.metadata()?;
    verify_regular_metadata(&before, "manifest artifact")?;
    #[cfg(windows)]
    let windows_before = windows::FileSnapshot::capture(&file, "manifest artifact")?;
    if before.len() > MAX_ARTIFACT_BYTES {
        return Err(invalid("manifest artifact exceeds the 2 GiB bound"));
    }
    let mut hasher = Sha256::new();
    let mut buffer = [0_u8; 128 * 1024];
    loop {
        let count = file.read(&mut buffer)?;
        if count == 0 {
            break;
        }
        hasher.update(&buffer[..count]);
    }
    #[cfg(windows)]
    windows::verify_unchanged(&file, path, &windows_before, "manifest artifact")?;
    let after_fd = file.metadata()?;
    let after_path = std::fs::metadata(path)?;
    let after_link = std::fs::symlink_metadata(path)?;
    if after_link.file_type().is_symlink()
        || !same_file_snapshot(&before, &after_fd)
        || !same_file_snapshot(&before, &after_path)
    {
        return Err(invalid("manifest artifact changed while it was hashed"));
    }
    Ok((format!("{:x}", hasher.finalize()), before.len()))
}

pub(crate) fn write_private_new(path: &Path, bytes: &[u8]) -> Result<(), AcceptanceError> {
    #[cfg(windows)]
    {
        windows::write_new(path, bytes)
    }
    #[cfg(not(windows))]
    {
        write_new_file(path, bytes)?;
        File::open(sidecar_parent(path)?)?.sync_all()?;
        Ok(())
    }
}

/// Return the exact newly fsynced writer-FD identity; callers must not
/// derive an original creation receipt from a subsequent pathname lookup.
pub(crate) fn write_private_new_with_snapshot(
    path: &Path,
    bytes: &[u8],
) -> Result<std::fs::Metadata, AcceptanceError> {
    #[cfg(windows)]
    {
        windows::write_new_with_snapshot(path, bytes)
    }
    #[cfg(not(windows))]
    {
        let (_file, snapshot) = write_new_file(path, bytes)?;
        File::open(sidecar_parent(path)?)?.sync_all()?;
        Ok(snapshot)
    }
}

fn sidecar_parent(path: &Path) -> Result<&Path, AcceptanceError> {
    path.parent()
        .ok_or_else(|| invalid("sidecar artifact has no parent"))
}

fn write_new_file(path: &Path, bytes: &[u8]) -> Result<(File, std::fs::Metadata), AcceptanceError> {
    let parent = sidecar_parent(path)?;
    verify_secure_directory(parent, "sidecar directory")?;
    let parent_before = std::fs::symlink_metadata(parent)?;
    #[cfg(not(windows))]
    let mut file = {
        let mut options = OpenOptions::new();
        options.create_new(true).read(true).write(true);
        #[cfg(unix)]
        {
            use std::os::unix::fs::OpenOptionsExt;
            options
                .mode(0o600)
                .custom_flags(libc::O_CLOEXEC | libc::O_NOFOLLOW);
        }
        options.open(path)?
    };
    #[cfg(windows)]
    let (mut file, directory) = windows::create_new(path)?;
    file.write_all(bytes)?;
    file.sync_all()?;
    let fd_after = file.metadata()?;
    #[cfg(windows)]
    let windows_after = windows::FileSnapshot::capture(&file, "sidecar artifact")?;
    let path_after = std::fs::metadata(path)?;
    let link_after = std::fs::symlink_metadata(path)?;
    verify_regular_metadata(&link_after, "sidecar artifact")?;
    if link_after.file_type().is_symlink()
        || !same_file_snapshot(&fd_after, &path_after)
        || !same_file_snapshot(&fd_after, &link_after)
    {
        return Err(invalid(
            "sidecar artifact path changed during durable write",
        ));
    }
    #[cfg(windows)]
    windows::verify_unchanged(&file, path, &windows_after, "sidecar artifact")?;
    file.seek(SeekFrom::Start(0))?;
    let mut fd_bytes = Vec::with_capacity(bytes.len());
    file.read_to_end(&mut fd_bytes)?;
    if fd_bytes != bytes {
        return Err(invalid("sidecar artifact differs after durable write"));
    }
    // The original writer descriptor is retained for the creation receipt.
    // A frozen Windows input cannot be opened against our own live writer.
    #[cfg(not(windows))]
    if secure_read(path, bytes.len())? != bytes {
        return Err(invalid("sidecar artifact differs after durable write"));
    }
    #[cfg(windows)]
    windows::verify_unchanged(&file, path, &windows_after, "sidecar artifact")?;
    let parent_after = std::fs::symlink_metadata(parent)?;
    if parent_after.file_type().is_symlink() || !same_file_identity(&parent_before, &parent_after) {
        return Err(invalid("sidecar parent changed during durable write"));
    }
    #[cfg(windows)]
    directory.verify()?;
    Ok((file, fd_after))
}

pub(crate) fn write_private_atomic_replace(
    path: &Path,
    temporary_path: &Path,
    bytes: &[u8],
) -> Result<(), AcceptanceError> {
    let parent = sidecar_parent(path)?;
    if temporary_path.parent() != Some(parent) || temporary_path == path {
        return Err(invalid(
            "atomic sidecar temporary path must be a distinct sibling",
        ));
    }
    verify_secure_directory(parent, "sidecar directory")?;
    #[cfg(windows)]
    let directory = windows::DirectoryGuard::open(parent, true)?;
    if let Ok(metadata) = std::fs::symlink_metadata(path) {
        verify_regular_metadata(&metadata, "replaced sidecar artifact")?;
        #[cfg(windows)]
        windows::verify_path(path, "replaced sidecar artifact")?;
    }
    #[cfg(windows)]
    {
        write_new_file(temporary_path, bytes)?;
        directory.verify()?;
    }
    #[cfg(not(windows))]
    write_private_new(temporary_path, bytes)?;
    let parent_before = std::fs::symlink_metadata(parent)?;
    #[cfg(windows)]
    let rename_result = directory.replace(temporary_path, path);
    #[cfg(not(windows))]
    let rename_result = std::fs::rename(temporary_path, path);
    if rename_result.is_err() {
        let _ = std::fs::remove_file(temporary_path);
    }
    rename_result?;
    #[cfg(windows)]
    directory.verify()?;
    let parent_after = std::fs::symlink_metadata(parent)?;
    if parent_after.file_type().is_symlink() || !same_file_identity(&parent_before, &parent_after) {
        return Err(invalid("sidecar parent changed during atomic replace"));
    }
    let persisted = secure_read(path, bytes.len())?;
    if persisted != bytes {
        return Err(invalid("atomic sidecar artifact differs after persistence"));
    }
    #[cfg(not(windows))]
    File::open(parent)?.sync_all()?;
    Ok(())
}

pub(crate) struct SidecarLock {
    _file: File,
    #[cfg(windows)]
    _directory: windows::DirectoryGuard,
}

impl SidecarLock {
    /// A held OS file lock is not proof that the directory still names the
    /// same inode: an uncooperative writer can unlink/recreate the lock path.
    /// Keep the single-writer assumption fail-closed across long readbacks
    /// and asynchronous effect callbacks, not only during initial open.
    pub(crate) fn verify_current(&self, root: &Path) -> Result<(), AcceptanceError> {
        #[cfg(windows)]
        self._directory.verify()?;
        verify_secure_directory(root, "sidecar directory")?;
        let path = root.join(SIDECAR_LOCK_FILE);
        let held = self._file.metadata()?;
        let at_path = std::fs::metadata(&path)?;
        let link = std::fs::symlink_metadata(&path)?;
        verify_regular_metadata(&held, "sidecar lock")?;
        if link.file_type().is_symlink()
            || !same_file_snapshot(&held, &at_path)
            || !same_file_snapshot(&held, &link)
        {
            return Err(invalid(
                "held sidecar lock no longer names the live lock path",
            ));
        }
        #[cfg(windows)]
        {
            let snapshot = windows::FileSnapshot::capture(&self._file, "sidecar lock")?;
            windows::verify_unchanged(&self._file, &path, &snapshot, "sidecar lock")?;
        }
        Ok(())
    }
}

/// A missing lock path does not mean an owner namespace is new. In particular,
/// the previous writer may still hold a detached inode after an unlink. Before
/// creating a replacement lock, reject recognizable immutable owner state.
/// Call again after acquiring the new lock to fence races with path creation.
/// Whole-root rollback still needs an independently retained witness.
pub(crate) fn reject_recreated_sidecar_for_owner_history(
    root: &Path,
    original_lock_present: bool,
    owned_filenames: &[&str],
    owned_prefixes: &[&str],
) -> Result<(), AcceptanceError> {
    if original_lock_present {
        return Ok(());
    }
    verify_secure_directory(root, "sidecar owner directory")?;
    for entry in std::fs::read_dir(root)? {
        let filename = entry?.file_name();
        let name = filename
            .to_str()
            .ok_or_else(|| invalid("non-UTF8 entry in owner directory"))?;
        if owned_filenames.contains(&name)
            || owned_prefixes
                .iter()
                .any(|prefix| name.starts_with(*prefix))
        {
            return Err(invalid(
                "initialized durable owner lost its original sidecar writer lock",
            ));
        }
    }
    Ok(())
}

pub(crate) fn lock_sidecar(root: &Path) -> Result<SidecarLock, AcceptanceError> {
    open_sidecar_lock(root, /*create*/ true)
}

pub(crate) fn lock_existing_sidecar(root: &Path) -> Result<SidecarLock, AcceptanceError> {
    open_sidecar_lock(root, /*create*/ false)
}

fn open_sidecar_lock(root: &Path, create: bool) -> Result<SidecarLock, AcceptanceError> {
    verify_secure_directory(root, "sidecar directory")?;
    let path = root.join(SIDECAR_LOCK_FILE);
    #[cfg(not(windows))]
    let file = {
        let mut options = OpenOptions::new();
        options.create(create).read(true).write(true);
        #[cfg(unix)]
        {
            use std::os::unix::fs::OpenOptionsExt;
            options
                .mode(0o600)
                .custom_flags(libc::O_CLOEXEC | libc::O_NOFOLLOW);
        }
        options.open(&path).map_err(|error| {
            if !create && error.kind() == std::io::ErrorKind::NotFound {
                invalid("read-only receipt verification requires the existing sidecar lock")
            } else {
                error.into()
            }
        })?
    };
    #[cfg(windows)]
    let (file, directory) = windows::open_lock(root, create)?;
    let fd_metadata = file.metadata()?;
    #[cfg(windows)]
    let windows_before = windows::FileSnapshot::capture(&file, "sidecar lock")?;
    let path_metadata = std::fs::metadata(&path)?;
    let link_metadata = std::fs::symlink_metadata(&path)?;
    verify_regular_metadata(&fd_metadata, "sidecar lock")?;
    if link_metadata.file_type().is_symlink()
        || !same_file_snapshot(&fd_metadata, &path_metadata)
        || !same_file_snapshot(&fd_metadata, &link_metadata)
    {
        return Err(invalid("sidecar lock path changed while it was opened"));
    }
    #[cfg(windows)]
    windows::verify_unchanged(&file, &path, &windows_before, "sidecar lock")?;
    #[cfg(windows)]
    file.try_lock().map_err(|error| match error {
        std::fs::TryLockError::WouldBlock => {
            invalid("another operator-acceptance process holds the sidecar lock")
        }
        std::fs::TryLockError::Error(error) => error.into(),
    })?;
    #[cfg(unix)]
    {
        use std::os::fd::AsRawFd;
        // SAFETY: `flock` receives a live file descriptor and integer flags;
        // it does not dereference application memory.
        if unsafe { libc::flock(file.as_raw_fd(), libc::LOCK_EX | libc::LOCK_NB) } != 0 {
            return Err(invalid(
                "another operator-acceptance process holds the sidecar lock",
            ));
        }
    }
    Ok(SidecarLock {
        _file: file,
        #[cfg(windows)]
        _directory: directory,
    })
}

impl Drop for SidecarLock {
    fn drop(&mut self) {
        #[cfg(unix)]
        {
            use std::os::fd::AsRawFd;
            // SAFETY: `flock` receives the still-live descriptor owned by this
            // guard and does not dereference application memory.
            let _ = unsafe { libc::flock(self._file.as_raw_fd(), libc::LOCK_UN) };
        }
    }
}

pub(crate) fn ensure_disjoint_roots(
    sidecar: &Path,
    qualification: &Path,
    product_audit: &Path,
) -> Result<(), AcceptanceError> {
    if sidecar.starts_with(qualification)
        || qualification.starts_with(sidecar)
        || sidecar.starts_with(product_audit)
        || product_audit.starts_with(sidecar)
    {
        return Err(invalid(
            "sidecar root must be disjoint from both immutable evidence roots",
        ));
    }
    Ok(())
}

fn verify_regular_metadata(
    metadata: &std::fs::Metadata,
    label: &str,
) -> Result<(), AcceptanceError> {
    if !metadata.is_file() {
        return Err(invalid(format!("{label} must be a regular file")));
    }
    #[cfg(unix)]
    {
        use std::os::unix::fs::MetadataExt;
        if metadata.nlink() != 1 {
            return Err(invalid(format!("{label} must have exactly one hard link")));
        }
    }
    verify_private_mode(metadata, label)
}

#[cfg(unix)]
fn verify_private_mode(metadata: &std::fs::Metadata, label: &str) -> Result<(), AcceptanceError> {
    use std::os::unix::fs::MetadataExt;
    use std::os::unix::fs::PermissionsExt;

    if metadata.permissions().mode() & 0o077 != 0 {
        return Err(invalid(format!(
            "{label} must not grant group or other access"
        )));
    }
    // SAFETY: `geteuid` takes no arguments, has no preconditions, and does
    // not expose or mutate memory.
    let effective_uid = unsafe { libc::geteuid() };
    if metadata.uid() != effective_uid {
        return Err(invalid(format!(
            "{label} must be owned by the effective user"
        )));
    }
    Ok(())
}

#[cfg(not(unix))]
fn verify_private_mode(_metadata: &std::fs::Metadata, _label: &str) -> Result<(), AcceptanceError> {
    Ok(())
}

pub(crate) fn same_file_snapshot(before: &std::fs::Metadata, after: &std::fs::Metadata) -> bool {
    #[cfg(unix)]
    {
        use std::os::unix::fs::MetadataExt;
        before.dev() == after.dev()
            && before.ino() == after.ino()
            && before.len() == after.len()
            && before.mtime() == after.mtime()
            && before.mtime_nsec() == after.mtime_nsec()
            && before.ctime() == after.ctime()
            && before.ctime_nsec() == after.ctime_nsec()
            && before.mode() == after.mode()
            && before.nlink() == after.nlink()
    }
    #[cfg(not(unix))]
    {
        before.len() == after.len() && before.modified().ok() == after.modified().ok()
    }
}

fn same_file_identity(before: &std::fs::Metadata, after: &std::fs::Metadata) -> bool {
    #[cfg(unix)]
    {
        use std::os::unix::fs::MetadataExt;
        before.dev() == after.dev() && before.ino() == after.ino()
    }
    #[cfg(not(unix))]
    {
        before.is_dir() == after.is_dir()
    }
}

fn sort_value(value: &mut Value) {
    match value {
        Value::Array(items) => items.iter_mut().for_each(sort_value),
        Value::Object(map) => {
            let mut entries = std::mem::take(map).into_iter().collect::<Vec<_>>();
            entries.sort_by(|(left, _), (right, _)| left.cmp(right));
            for (_, item) in &mut entries {
                sort_value(item);
            }
            map.extend(entries);
        }
        Value::Null | Value::Bool(_) | Value::Number(_) | Value::String(_) => {}
    }
}

fn invalid(message: impl Into<String>) -> AcceptanceError {
    AcceptanceError::Invalid(message.into())
}

#[cfg(test)]
#[path = "durable_lock_tests.rs"]
mod lock_tests;

#[cfg(test)]
#[path = "durable_sync_tests.rs"]
mod tests;
