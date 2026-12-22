//! Bounded descriptor reads and durable publication for restart lineage.
//! Final-component checks do not authenticate mutable parent directories.

use std::fs::Metadata;
use std::fs::OpenOptions;
use std::io::ErrorKind;
use std::io::Read;
use std::io::Write;
use std::path::Path;
use std::sync::atomic::Ordering;
use std::time::SystemTime;

use super::DurableRestartLineage;
use super::MAX_RESTART_LINEAGE_BYTES;
use super::RESTART_LINEAGE_FILE;
use super::RestartLineageError;
use super::TEMP_SEQUENCE;

pub(super) fn read(run_root: &Path) -> Result<Option<DurableRestartLineage>, RestartLineageError> {
    let path = run_root.join(RESTART_LINEAGE_FILE);
    let mut options = OpenOptions::new();
    options.read(true);
    #[cfg(unix)]
    {
        use std::os::unix::fs::OpenOptionsExt;
        options.custom_flags(libc::O_NOFOLLOW | libc::O_NONBLOCK | libc::O_CLOEXEC);
    }
    #[cfg(windows)]
    {
        use std::os::windows::fs::OpenOptionsExt;
        use windows_sys::Win32::Storage::FileSystem::FILE_FLAG_OPEN_REPARSE_POINT;
        options.custom_flags(FILE_FLAG_OPEN_REPARSE_POINT);
    }
    let mut file = match options.open(&path) {
        Ok(file) => file,
        Err(error) if error.kind() == ErrorKind::NotFound => return Ok(None),
        Err(error) => return Err(error.into()),
    };
    let opened = file.metadata()?;
    validate_metadata(&opened)?;
    let named = std::fs::symlink_metadata(&path)?;
    validate_metadata(&named)?;
    same_file(&opened, &named)?;
    #[cfg(windows)]
    same_named_file(&options, &path, &file, &opened)?;
    let mut bytes = Vec::new();
    (&mut file)
        .take((MAX_RESTART_LINEAGE_BYTES + 1) as u64)
        .read_to_end(&mut bytes)?;
    if bytes.len() > MAX_RESTART_LINEAGE_BYTES {
        return Err(RestartLineageError::Invalid(
            "restart lineage exceeds its file bound".to_string(),
        ));
    }
    let after = file.metadata()?;
    let named_after = std::fs::symlink_metadata(&path)?;
    validate_metadata(&after)?;
    validate_metadata(&named_after)?;
    same_file(&opened, &after)?;
    same_file(&opened, &named_after)?;
    #[cfg(windows)]
    same_named_file(&options, &path, &file, &opened)?;
    if bytes.len() as u64 != after.len() {
        return Err(RestartLineageError::Invalid(
            "restart lineage changed while being read".to_string(),
        ));
    }
    let lineage: DurableRestartLineage = serde_json::from_slice(&bytes)?;
    lineage.validate()?;
    Ok(Some(lineage))
}

pub(super) fn write(
    run_root: &Path,
    lineage: &DurableRestartLineage,
) -> Result<(), RestartLineageError> {
    lineage.validate()?;
    std::fs::create_dir_all(run_root)?;
    let destination = run_root.join(RESTART_LINEAGE_FILE);
    let sequence = TEMP_SEQUENCE.fetch_add(1, Ordering::Relaxed);
    let nanos = SystemTime::now()
        .duration_since(SystemTime::UNIX_EPOCH)
        .map_err(|_| {
            RestartLineageError::Invalid("system clock is before Unix epoch".to_string())
        })?
        .as_nanos();
    let staging = run_root.join(format!(
        ".{RESTART_LINEAGE_FILE}.{nanos}.{sequence}.tmp"
    ));
    let mut options = OpenOptions::new();
    options.write(true).create_new(true);
    #[cfg(unix)]
    {
        use std::os::unix::fs::OpenOptionsExt;
        options.mode(0o600).custom_flags(libc::O_NOFOLLOW | libc::O_CLOEXEC);
    }
    let mut file = options.open(&staging)?;
    let bytes = serde_json::to_vec(lineage)?;
    if bytes.len() > MAX_RESTART_LINEAGE_BYTES {
        let _ = std::fs::remove_file(&staging);
        return Err(RestartLineageError::Invalid(
            "restart lineage exceeds its file bound".to_string(),
        ));
    }
    if let Err(error) = (|| -> std::io::Result<()> {
        file.write_all(&bytes)?;
        file.sync_all()?;
        crate::durable_publish::publish_at(&staging, &destination, "restart_lineage")
    })() {
        let _ = std::fs::remove_file(&staging);
        return Err(error.into());
    }
    Ok(())
}

fn validate_metadata(metadata: &Metadata) -> Result<(), RestartLineageError> {
    if !metadata.file_type().is_file()
        || metadata.file_type().is_symlink()
        || metadata.len() > MAX_RESTART_LINEAGE_BYTES as u64
    {
        return Err(RestartLineageError::Invalid(
            "restart lineage is not a bounded regular file".to_string(),
        ));
    }
    #[cfg(windows)]
    {
        use std::os::windows::fs::MetadataExt;
        use windows_sys::Win32::Storage::FileSystem::FILE_ATTRIBUTE_REPARSE_POINT;
        if metadata.file_attributes() & FILE_ATTRIBUTE_REPARSE_POINT != 0 {
            return Err(RestartLineageError::Invalid(
                "restart lineage final component is a reparse point".to_string(),
            ));
        }
    }
    #[cfg(unix)]
    {
        use std::os::unix::fs::MetadataExt;
        // SAFETY: geteuid has no arguments and no memory-safety preconditions.
        let owner = unsafe { libc::geteuid() };
        if metadata.uid() != owner || metadata.nlink() != 1 || metadata.mode() & 0o022 != 0 {
            return Err(RestartLineageError::Invalid(
                "restart lineage ownership, links, or permissions are unsafe".to_string(),
            ));
        }
    }
    Ok(())
}

fn same_file(before: &Metadata, after: &Metadata) -> Result<(), RestartLineageError> {
    #[cfg(unix)]
    {
        use std::os::unix::fs::MetadataExt;
        if before.dev() != after.dev()
            || before.ino() != after.ino()
            || before.mtime() != after.mtime()
            || before.mtime_nsec() != after.mtime_nsec()
            || before.ctime() != after.ctime()
            || before.ctime_nsec() != after.ctime_nsec()
        {
            return Err(RestartLineageError::Invalid(
                "restart lineage identity changed during open/read".to_string(),
            ));
        }
    }
    if before.len() != after.len() || before.modified()? != after.modified()? {
        return Err(RestartLineageError::Invalid(
            "restart lineage changed during open/read".to_string(),
        ));
    }
    Ok(())
}

#[cfg(windows)]
fn same_named_file(
    options: &OpenOptions,
    path: &Path,
    file: &std::fs::File,
    before: &Metadata,
) -> Result<(), RestartLineageError> {
    let named = options.open(path)?;
    let metadata = named.metadata()?;
    validate_metadata(&metadata)?;
    same_file(before, &metadata)?;
    if !codex_utils_path::same_file_handles(file, &named)? {
        return Err(RestartLineageError::Invalid(
            "restart lineage file identity changed during open/read".to_string(),
        ));
    }
    Ok(())
}
