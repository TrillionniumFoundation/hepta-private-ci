//! Files opened by the host-selected plasticity bootstrap.
//!
//! Validate the opened handle, not metadata from a separate path lookup. The
//! host still owns enrollment and must keep parent directories and enrolled
//! mutable paths stable; these helpers do not pin an ancestor directory.

use std::fs::File;
use std::io::Read;
use std::path::Path;

use crate::AgentdError;

enum Access {
    ReadOnly,
    ReadWrite,
}

pub(super) fn read_bounded(path: &Path, maximum: u64, label: &str) -> Result<Vec<u8>, AgentdError> {
    let file = open_existing_read(path, label)?;
    let metadata = file.metadata()?;
    if metadata.len() == 0 || metadata.len() > maximum {
        return invalid(&format!("{label} size is outside the allowed bound"));
    }
    let capacity = usize::try_from(metadata.len())
        .map_err(|_| AgentdError::Invalid(format!("{label} is too large")))?;
    let read_limit = maximum
        .checked_add(1)
        .ok_or_else(|| AgentdError::Invalid(format!("{label} read bound is invalid")))?;
    let mut bytes = Vec::with_capacity(capacity);
    let mut reader = file.take(read_limit);
    reader.read_to_end(&mut bytes)?;
    if bytes.len() as u64 != metadata.len() || reader.get_ref().metadata()?.len() != metadata.len()
    {
        return invalid(&format!("{label} changed while being read"));
    }
    Ok(bytes)
}

pub(super) fn open_existing_read(path: &Path, label: &str) -> Result<File, AgentdError> {
    open_existing(path, label, Access::ReadOnly)
}

pub(super) fn open_existing_rw(path: &Path, label: &str) -> Result<File, AgentdError> {
    open_existing(path, label, Access::ReadWrite)
}

fn open_existing(path: &Path, label: &str, access: Access) -> Result<File, AgentdError> {
    if !path.is_absolute() {
        return invalid(&format!("{label} path must be absolute"));
    }
    let file = open_platform(path, access)?;
    if !file.metadata()?.is_file() {
        return invalid(&format!("{label} must be a regular non-symlink file"));
    }
    #[cfg(windows)]
    {
        const FILE_ATTRIBUTE_REPARSE_POINT: u64 = 0x0400;
        let information = winapi_util::file::information(&file)?;
        if information.file_attributes() & FILE_ATTRIBUTE_REPARSE_POINT != 0 {
            return invalid(&format!("{label} must be a regular non-symlink file"));
        }
    }
    Ok(file)
}

#[cfg(unix)]
fn open_platform(path: &Path, access: Access) -> std::io::Result<File> {
    use rustix::fs::Mode;
    use rustix::fs::OFlags;

    let access = match access {
        Access::ReadOnly => OFlags::RDONLY,
        Access::ReadWrite => OFlags::RDWR,
    };
    let descriptor = rustix::fs::open(
        path,
        access | OFlags::NOFOLLOW | OFlags::NONBLOCK | OFlags::CLOEXEC,
        Mode::empty(),
    )
    .map_err(std::io::Error::from)?;
    Ok(File::from(descriptor))
}

#[cfg(windows)]
fn open_platform(path: &Path, access: Access) -> std::io::Result<File> {
    use std::fs::OpenOptions;
    use std::os::windows::fs::OpenOptionsExt;

    const FILE_FLAG_OPEN_REPARSE_POINT: u32 = 0x0020_0000;
    OpenOptions::new()
        .read(true)
        .write(matches!(access, Access::ReadWrite))
        .custom_flags(FILE_FLAG_OPEN_REPARSE_POINT)
        .open(path)
}

#[cfg(not(any(unix, windows)))]
fn open_platform(path: &Path, access: Access) -> std::io::Result<File> {
    use std::fs::OpenOptions;

    // Preserve the existing path check on other targets. They do not have a
    // qualified atomic no-follow implementation in this product.
    let metadata = std::fs::symlink_metadata(path)?;
    if metadata.file_type().is_symlink() || !metadata.is_file() {
        return Err(std::io::Error::new(
            std::io::ErrorKind::InvalidInput,
            "plasticity bootstrap file must not be a symlink",
        ));
    }
    OpenOptions::new()
        .read(true)
        .write(matches!(access, Access::ReadWrite))
        .open(path)
}

fn invalid<T>(message: &str) -> Result<T, AgentdError> {
    Err(AgentdError::Invalid(message.to_string()))
}

#[cfg(test)]
#[path = "plasticity_process_files_tests.rs"]
mod tests;
