//! Files opened by the host-selected plasticity bootstrap.
//!
//! Validate the opened handle. Unix opens walk every directory component through
//! an already opened no-follow directory handle. Enrollment and stable mutable
//! paths over the owner's lifetime remain host obligations; these are not a
//! physical rollback-domain qualification.

use std::fs::File;
use std::io::Read;
use std::path::Component;
use std::path::Path;
use std::path::PathBuf;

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
    validate_path(path).map_err(|error| AgentdError::Invalid(format!("{label}: {error}")))?;
    let file = open_platform(path, access)?;
    if !file.metadata()?.is_file() {
        return invalid(&format!("{label} must be a regular non-symlink file"));
    }
    #[cfg(windows)]
    {
        const FILE_ATTRIBUTE_REPARSE_POINT: u64 = 0x0400;
        let information = winapi_util::file::information(&file)?;
        if information.file_attributes() & FILE_ATTRIBUTE_REPARSE_POINT != 0
            || information.number_of_links() != 1
        {
            return invalid(&format!("{label} must be a regular non-symlink file"));
        }
    }
    Ok(file)
}

#[cfg(unix)]
fn open_platform(path: &Path, access: Access) -> std::io::Result<File> {
    use std::os::unix::fs::MetadataExt;

    use rustix::fs::AtFlags;
    use rustix::fs::Mode;
    use rustix::fs::OFlags;

    let (directory, name) = open_parent(path)?;
    let access = match access {
        Access::ReadOnly => OFlags::RDONLY,
        Access::ReadWrite => OFlags::RDWR,
    };
    let descriptor = rustix::fs::openat(
        &directory,
        name.as_os_str(),
        access | OFlags::NOFOLLOW | OFlags::NONBLOCK | OFlags::CLOEXEC,
        Mode::empty(),
    )
    .map_err(std::io::Error::from)?;
    let file = File::from(descriptor);
    let metadata = file.metadata()?;
    let identity = rustix::fs::fstat(&file).map_err(std::io::Error::from)?;
    let entry = rustix::fs::statat(&directory, name.as_os_str(), AtFlags::SYMLINK_NOFOLLOW)
        .map_err(std::io::Error::from)?;
    if !metadata.is_file()
        || metadata.nlink() != 1
        || identity.st_dev != entry.st_dev
        || identity.st_ino != entry.st_ino
    {
        return Err(std::io::Error::new(
            std::io::ErrorKind::InvalidData,
            "plasticity input must retain one regular file identity",
        ));
    }
    Ok(file)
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

pub(super) fn validate_path(path: &Path) -> std::io::Result<()> {
    let normalized = path.components().collect::<PathBuf>();
    if !path.is_absolute()
        || path.file_name().is_none()
        || path.parent().is_none()
        || normalized.as_os_str() != path.as_os_str()
        || path
            .components()
            .any(|component| matches!(component, Component::CurDir | Component::ParentDir))
    {
        return Err(std::io::Error::new(
            std::io::ErrorKind::InvalidInput,
            "plasticity path must name an absolute normalized file",
        ));
    }
    Ok(())
}

#[cfg(unix)]
pub(super) fn open_parent(path: &Path) -> std::io::Result<(File, std::ffi::OsString)> {
    use rustix::fs::Mode;
    use rustix::fs::OFlags;

    validate_path(path)?;
    let parent = path.parent().ok_or_else(|| {
        std::io::Error::new(
            std::io::ErrorKind::InvalidInput,
            "plasticity parent is absent",
        )
    })?;
    let name = path.file_name().ok_or_else(|| {
        std::io::Error::new(
            std::io::ErrorKind::InvalidInput,
            "plasticity file name is absent",
        )
    })?;
    let flags = OFlags::RDONLY | OFlags::DIRECTORY | OFlags::NOFOLLOW | OFlags::CLOEXEC;
    let mut directory = File::from(
        rustix::fs::open(Path::new("/"), flags, Mode::empty()).map_err(std::io::Error::from)?,
    );
    for component in parent.components() {
        match component {
            Component::RootDir => {}
            Component::Normal(component) => {
                directory = File::from(
                    rustix::fs::openat(&directory, component, flags, Mode::empty())
                        .map_err(std::io::Error::from)?,
                );
            }
            Component::CurDir | Component::ParentDir | Component::Prefix(_) => {
                return Err(std::io::Error::new(
                    std::io::ErrorKind::InvalidInput,
                    "plasticity parent must be absolute and normalized",
                ));
            }
        }
    }
    Ok((directory, name.to_os_string()))
}

fn invalid<T>(message: &str) -> Result<T, AgentdError> {
    Err(AgentdError::Invalid(message.to_string()))
}

#[cfg(test)]
#[path = "plasticity_process_files_tests.rs"]
mod tests;
