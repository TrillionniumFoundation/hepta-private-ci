use super::IntelligenceAuthorityRollbackErrorV1;
use super::MAX_ROLLBACK_RECORD_BYTES;
use super::OpenMode;
use super::RollbackRecordV1;
use std::fs::File;
use std::io::Write;
use std::path::Path;

pub(super) fn io_error(error: std::io::Error) -> IntelligenceAuthorityRollbackErrorV1 {
    IntelligenceAuthorityRollbackErrorV1::Io(error.to_string())
}

#[cfg(unix)]
pub(super) fn open_private_directory(
    path: &Path,
) -> Result<File, IntelligenceAuthorityRollbackErrorV1> {
    use std::os::unix::fs::PermissionsExt;
    let directory =
        crate::intelligence_authority_files::open_directory_no_follow(path).map_err(io_error)?;
    if directory.metadata().map_err(io_error)?.permissions().mode() & 0o077 != 0 {
        return Err(IntelligenceAuthorityRollbackErrorV1::Invalid(
            "host rollback directory must be private",
        ));
    }
    Ok(directory)
}

#[cfg(not(any(unix, windows)))]
pub(super) fn open_private_directory(
    _path: &Path,
) -> Result<File, IntelligenceAuthorityRollbackErrorV1> {
    Err(IntelligenceAuthorityRollbackErrorV1::Invalid(
        "anchored rollback profile unavailable",
    ))
}

#[cfg(unix)]
pub(super) fn open_lock(
    directory: &File,
    name: &std::ffi::OsStr,
    mode: OpenMode,
) -> Result<File, IntelligenceAuthorityRollbackErrorV1> {
    use rustix::fs::Mode;
    use rustix::fs::OFlags;
    use std::os::unix::fs::MetadataExt;
    let fd = rustix::fs::openat(
        directory,
        name,
        OFlags::RDWR
            | OFlags::NOFOLLOW
            | OFlags::NONBLOCK
            | OFlags::CLOEXEC
            | match mode {
                OpenMode::Provision => OFlags::CREATE | OFlags::EXCL,
                OpenMode::Existing => OFlags::empty(),
            },
        Mode::from_raw_mode(/*st_mode*/ 0o600),
    )
    .map_err(|e| io_error(e.into()))?;
    let file = File::from(fd);
    let metadata = file.metadata().map_err(io_error)?;
    if !metadata.is_file() || metadata.nlink() != 1 || metadata.mode() & 0o077 != 0 {
        return Err(IntelligenceAuthorityRollbackErrorV1::Invalid(
            "unsafe rollback lock",
        ));
    }
    Ok(file)
}

#[cfg(not(any(unix, windows)))]
pub(super) fn open_lock(
    _directory: &File,
    _name: &std::ffi::OsStr,
    _mode: OpenMode,
) -> Result<File, IntelligenceAuthorityRollbackErrorV1> {
    Err(IntelligenceAuthorityRollbackErrorV1::Invalid(
        "anchored rollback profile unavailable",
    ))
}

#[cfg(unix)]
pub(super) fn read_record(
    directory: &File,
    name: &std::ffi::OsStr,
) -> Result<Option<RollbackRecordV1>, IntelligenceAuthorityRollbackErrorV1> {
    use rustix::fs::Mode;
    use rustix::fs::OFlags;
    let fd = match rustix::fs::openat(
        directory,
        name,
        OFlags::RDONLY | OFlags::NOFOLLOW | OFlags::NONBLOCK | OFlags::CLOEXEC,
        Mode::empty(),
    ) {
        Ok(fd) => fd,
        Err(rustix::io::Errno::NOENT) => return Ok(None),
        Err(error) => return Err(io_error(error.into())),
    };
    let bytes = crate::intelligence_authority_files::read_opened_bounded(
        File::from(fd),
        MAX_ROLLBACK_RECORD_BYTES,
    )
    .map_err(io_error)?;
    serde_json::from_slice(&bytes)
        .map(Some)
        .map_err(|error| IntelligenceAuthorityRollbackErrorV1::Json(error.to_string()))
}

#[cfg(not(any(unix, windows)))]
pub(super) fn read_record(
    _directory: &File,
    _name: &std::ffi::OsStr,
) -> Result<Option<RollbackRecordV1>, IntelligenceAuthorityRollbackErrorV1> {
    Err(IntelligenceAuthorityRollbackErrorV1::Invalid(
        "anchored rollback profile unavailable",
    ))
}

#[cfg(unix)]
pub(super) fn persist_record(
    directory: &File,
    name: &std::ffi::OsStr,
    record: &RollbackRecordV1,
) -> Result<(), IntelligenceAuthorityRollbackErrorV1> {
    use rustix::fs::AtFlags;
    use rustix::fs::Mode;
    use rustix::fs::OFlags;
    use std::sync::atomic::AtomicU64;
    use std::sync::atomic::Ordering;
    static SERIAL: AtomicU64 = AtomicU64::new(/*v*/ 0);
    let bytes = serde_json::to_vec(record)
        .map_err(|error| IntelligenceAuthorityRollbackErrorV1::Json(error.to_string()))?;
    if bytes.is_empty() || bytes.len() > MAX_ROLLBACK_RECORD_BYTES {
        return Err(IntelligenceAuthorityRollbackErrorV1::Invalid(
            "rollback record size",
        ));
    }
    let serial = SERIAL
        .fetch_update(Ordering::Relaxed, Ordering::Relaxed, |value| {
            value.checked_add(1)
        })
        .map_err(|_| {
            IntelligenceAuthorityRollbackErrorV1::Invalid("rollback temporary sequence exhausted")
        })?;
    let mut temporary = name.to_os_string();
    temporary.push(format!(".tmp-{}-{serial}", std::process::id()));
    let fd = rustix::fs::openat(
        directory,
        temporary.as_os_str(),
        OFlags::WRONLY | OFlags::CREATE | OFlags::EXCL | OFlags::NOFOLLOW | OFlags::CLOEXEC,
        Mode::from_raw_mode(/*st_mode*/ 0o600),
    )
    .map_err(|e| io_error(e.into()))?;
    let mut file = File::from(fd);
    let result = (|| -> Result<(), IntelligenceAuthorityRollbackErrorV1> {
        file.write_all(&bytes)
            .and_then(|_| file.sync_all())
            .map_err(io_error)?;
        rustix::fs::renameat(directory, temporary.as_os_str(), directory, name)
            .map_err(|e| io_error(e.into()))?;
        directory.sync_all().map_err(io_error)
    })();
    if result.is_err() {
        // Only the exact temporary created by this call may be removed.
        let _ = rustix::fs::unlinkat(directory, temporary.as_os_str(), AtFlags::empty());
    }
    result
}

#[cfg(not(any(unix, windows)))]
pub(super) fn persist_record(
    _directory: &File,
    _name: &std::ffi::OsStr,
    _record: &RollbackRecordV1,
) -> Result<(), IntelligenceAuthorityRollbackErrorV1> {
    Err(IntelligenceAuthorityRollbackErrorV1::Invalid(
        "anchored rollback profile unavailable",
    ))
}

#[cfg(windows)]
pub(super) fn open_private_directory(
    path: &Path,
) -> Result<File, IntelligenceAuthorityRollbackErrorV1> {
    codex_utils_path::open_existing_private_state_directory_for_sync(path).map_err(io_error)
}

#[cfg(windows)]
pub(super) fn open_lock(
    directory: &File,
    name: &std::ffi::OsStr,
    mode: OpenMode,
) -> Result<File, IntelligenceAuthorityRollbackErrorV1> {
    let name = literal_name(name)?;
    match mode {
        OpenMode::Provision => codex_utils_path::create_new_private_state_child(directory, name),
        OpenMode::Existing => codex_utils_path::open_private_state_child(
            directory,
            name,
            codex_utils_path::PrivateFileAccess::Write,
        ),
    }
    .map_err(io_error)
}

#[cfg(windows)]
pub(super) fn read_record(
    directory: &File,
    name: &std::ffi::OsStr,
) -> Result<Option<RollbackRecordV1>, IntelligenceAuthorityRollbackErrorV1> {
    let file =
        match codex_utils_path::open_frozen_private_state_child(directory, literal_name(name)?) {
            Ok(file) => file,
            Err(error) if error.kind() == std::io::ErrorKind::NotFound => return Ok(None),
            Err(error) => return Err(io_error(error)),
        };
    let bytes =
        crate::intelligence_authority_files::read_opened_bounded(file, MAX_ROLLBACK_RECORD_BYTES)
            .map_err(io_error)?;
    serde_json::from_slice(&bytes)
        .map(Some)
        .map_err(|error| IntelligenceAuthorityRollbackErrorV1::Json(error.to_string()))
}

#[cfg(windows)]
pub(super) fn persist_record(
    directory: &File,
    name: &std::ffi::OsStr,
    record: &RollbackRecordV1,
) -> Result<(), IntelligenceAuthorityRollbackErrorV1> {
    use std::sync::atomic::AtomicU64;
    use std::sync::atomic::Ordering;
    static SERIAL: AtomicU64 = AtomicU64::new(/*v*/ 0);
    let bytes = serde_json::to_vec(record)
        .map_err(|error| IntelligenceAuthorityRollbackErrorV1::Json(error.to_string()))?;
    if bytes.is_empty() || bytes.len() > MAX_ROLLBACK_RECORD_BYTES {
        return Err(IntelligenceAuthorityRollbackErrorV1::Invalid(
            "rollback record size",
        ));
    }
    let serial = SERIAL
        .fetch_update(Ordering::Relaxed, Ordering::Relaxed, |value| {
            value.checked_add(1)
        })
        .map_err(|_| {
            IntelligenceAuthorityRollbackErrorV1::Invalid("rollback temporary sequence exhausted")
        })?;
    let mut temporary = name.to_os_string();
    temporary.push(format!(".tmp-{}-{serial}", std::process::id()));
    {
        let mut file =
            codex_utils_path::create_new_private_state_child(directory, literal_name(&temporary)?)
                .map_err(io_error)?;
        file.write_all(&bytes)
            .and_then(|_| file.sync_all())
            .map_err(io_error)?;
    }
    // Both names are interpreted by the existing retained-directory implementation.
    // On any failure the guard fences this generation. Do not unlink by a rebuilt path.
    codex_utils_path::replace_private_state_child(
        directory,
        literal_name(&temporary)?,
        literal_name(name)?,
    )
    .map_err(io_error)?;
    directory.sync_all().map_err(io_error)
}

#[cfg(windows)]
fn literal_name(name: &std::ffi::OsStr) -> Result<&str, IntelligenceAuthorityRollbackErrorV1> {
    name.to_str()
        .ok_or(IntelligenceAuthorityRollbackErrorV1::Invalid(
            "literal rollback file name required",
        ))
}
