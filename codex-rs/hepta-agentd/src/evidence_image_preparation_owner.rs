//! Native ownership checks for the existing registered writer lock.
//! Existing directories/files are never re-owned or re-permissioned.

use std::fs::File;
use std::path::Path;

use super::AgentdError;
use super::invalid;

#[cfg(unix)]
pub(super) fn open_directory(path: &Path) -> Result<File, AgentdError> {
    use std::os::unix::fs::MetadataExt;
    use std::os::unix::fs::OpenOptionsExt;

    let before = std::fs::symlink_metadata(path)?;
    if path.canonicalize()? != path
        || !before.is_dir()
        || before.uid() != rustix::process::geteuid().as_raw()
        || before.mode() & 0o077 != 0
    {
        return Err(invalid(
            "registered image directories must be private and owned",
        ));
    }
    let file = std::fs::OpenOptions::new()
        .read(true)
        .custom_flags(libc::O_NOFOLLOW | libc::O_DIRECTORY | libc::O_CLOEXEC)
        .open(path)?;
    let opened = file.metadata()?;
    if (before.dev(), before.ino()) != (opened.dev(), opened.ino()) {
        return Err(invalid("registered image directory changed while opening"));
    }
    Ok(file)
}

#[cfg(windows)]
pub(super) fn open_directory(path: &Path) -> Result<File, AgentdError> {
    Ok(codex_utils_path::open_existing_private_state_directory(
        path,
    )?)
}

#[cfg(not(any(unix, windows)))]
pub(super) fn open_directory(_path: &Path) -> Result<File, AgentdError> {
    Err(invalid(
        "image preparation requires native owner-file identity checks",
    ))
}

pub(super) fn require_directory(file: &File, path: &Path) -> Result<(), AgentdError> {
    let named = open_directory(path)?;
    if !same_file(file, &named)? {
        return Err(invalid("registered image directory identity changed"));
    }
    Ok(())
}

#[cfg(unix)]
pub(super) fn open_writer(_directory: &File, path: &Path) -> Result<File, AgentdError> {
    use std::os::unix::fs::OpenOptionsExt;

    let file = std::fs::OpenOptions::new()
        .create(true)
        .truncate(false)
        .read(true)
        .write(true)
        .mode(0o600)
        .custom_flags(libc::O_NOFOLLOW | libc::O_CLOEXEC)
        .open(path)?;
    require_writer(_directory, &file, path)?;
    Ok(file)
}

#[cfg(windows)]
pub(super) fn open_writer(directory: &File, path: &Path) -> Result<File, AgentdError> {
    Ok(codex_utils_path::open_private_state_child(
        directory,
        name(path)?,
        codex_utils_path::PrivateFileAccess::Create,
    )?)
}

#[cfg(not(any(unix, windows)))]
pub(super) fn open_writer(_directory: &File, _path: &Path) -> Result<File, AgentdError> {
    Err(invalid(
        "image preparation requires native writer-file identity checks",
    ))
}

#[cfg(unix)]
pub(super) fn require_writer(
    _directory: &File,
    file: &File,
    path: &Path,
) -> Result<(), AgentdError> {
    use std::os::unix::fs::MetadataExt;

    let opened = file.metadata()?;
    let named = std::fs::symlink_metadata(path)?;
    for metadata in [&opened, &named] {
        if !metadata.is_file()
            || metadata.nlink() != 1
            || metadata.uid() != rustix::process::geteuid().as_raw()
            || metadata.mode() & 0o022 != 0
        {
            return Err(invalid(
                "original writer lock must be a private physical owner file",
            ));
        }
    }
    if (opened.dev(), opened.ino()) != (named.dev(), named.ino()) {
        return Err(invalid("original writer lock identity changed"));
    }
    Ok(())
}

#[cfg(windows)]
pub(super) fn require_writer(
    directory: &File,
    file: &File,
    path: &Path,
) -> Result<(), AgentdError> {
    let named = codex_utils_path::open_private_state_child(
        directory,
        name(path)?,
        codex_utils_path::PrivateFileAccess::Write,
    )?;
    if !same_file(file, &named)? {
        return Err(invalid("original writer lock identity changed"));
    }
    Ok(())
}

#[cfg(not(any(unix, windows)))]
pub(super) fn require_writer(
    _directory: &File,
    _file: &File,
    _path: &Path,
) -> Result<(), AgentdError> {
    Err(invalid(
        "image preparation requires native writer-file identity checks",
    ))
}

#[cfg(unix)]
fn same_file(left: &File, right: &File) -> Result<bool, AgentdError> {
    use std::os::unix::fs::MetadataExt;
    let left = left.metadata()?;
    let right = right.metadata()?;
    Ok((left.dev(), left.ino()) == (right.dev(), right.ino()))
}

#[cfg(windows)]
fn same_file(left: &File, right: &File) -> Result<bool, AgentdError> {
    Ok(codex_utils_path::same_file_handles(left, right)?)
}

#[cfg(not(any(unix, windows)))]
fn same_file(_left: &File, _right: &File) -> Result<bool, AgentdError> {
    Err(invalid(
        "image preparation requires native file identity checks",
    ))
}

#[cfg(windows)]
fn name(path: &Path) -> Result<&str, AgentdError> {
    path.file_name()
        .and_then(|part| part.to_str())
        .ok_or_else(|| invalid("original writer file needs a normal UTF-8 name"))
}
