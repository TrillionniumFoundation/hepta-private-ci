//! Bounded reads of authority and recovery files through no-follow handles.
//! No path metadata is used as authority for a later open of another object.

use std::fs::File;
use std::io;
use std::io::Read;
use std::path::Path;

pub(crate) fn read_bounded(path: &Path, maximum: usize) -> io::Result<Vec<u8>> {
    if maximum == 0 || !path.is_absolute() {
        return Err(io::Error::new(
            io::ErrorKind::InvalidInput,
            "bounded absolute file required",
        ));
    }
    let file = open_no_follow(path)?;
    read_opened_bounded(file, maximum)
}

pub(crate) fn read_opened_bounded(file: File, maximum: usize) -> io::Result<Vec<u8>> {
    if maximum == 0 {
        return Err(io::Error::new(
            io::ErrorKind::InvalidInput,
            "zero read bound",
        ));
    }
    let metadata = file.metadata()?;
    if !metadata.is_file() || metadata.len() == 0 || metadata.len() > maximum as u64 {
        return Err(io::Error::new(
            io::ErrorKind::InvalidData,
            "invalid bounded regular file",
        ));
    }
    #[cfg(unix)]
    {
        use std::os::unix::fs::MetadataExt;
        if metadata.mode() & 0o022 != 0 || metadata.nlink() != 1 {
            return Err(io::Error::new(
                io::ErrorKind::PermissionDenied,
                "unsafe file permissions or links",
            ));
        }
    }
    let mut bytes = Vec::with_capacity(usize::try_from(metadata.len()).unwrap_or(maximum));
    file.take((maximum as u64).saturating_add(1))
        .read_to_end(&mut bytes)?;
    if bytes.is_empty() || bytes.len() > maximum {
        return Err(io::Error::new(
            io::ErrorKind::InvalidData,
            "file exceeded read bound",
        ));
    }
    Ok(bytes)
}

#[cfg(unix)]
pub(crate) fn open_directory_no_follow(path: &Path) -> io::Result<File> {
    use rustix::fs::Mode;
    use rustix::fs::OFlags;
    use std::path::Component;
    let mut parts = path.components();
    if parts.next() != Some(Component::RootDir) {
        return Err(io::Error::new(
            io::ErrorKind::InvalidInput,
            "absolute directory required",
        ));
    }
    let flags = OFlags::RDONLY | OFlags::DIRECTORY | OFlags::NOFOLLOW | OFlags::CLOEXEC;
    let mut directory = rustix::fs::open("/", flags, Mode::empty())?;
    for part in parts {
        let Component::Normal(name) = part else {
            return Err(io::Error::new(
                io::ErrorKind::InvalidInput,
                "noncanonical directory",
            ));
        };
        directory = rustix::fs::openat(&directory, name, flags, Mode::empty())?;
    }
    Ok(File::from(directory))
}

#[cfg(unix)]
fn open_no_follow(path: &Path) -> io::Result<File> {
    use rustix::fs::Mode;
    use rustix::fs::OFlags;
    use std::path::Component;

    let mut parts = path.components().peekable();
    if parts.next() != Some(Component::RootDir) {
        return Err(io::Error::new(
            io::ErrorKind::InvalidInput,
            "absolute path required",
        ));
    }
    let directory_flags = OFlags::RDONLY | OFlags::DIRECTORY | OFlags::NOFOLLOW | OFlags::CLOEXEC;
    let mut directory = rustix::fs::open("/", directory_flags, Mode::empty())?;
    while let Some(part) = parts.next() {
        let Component::Normal(name) = part else {
            return Err(io::Error::new(
                io::ErrorKind::InvalidInput,
                "noncanonical file path",
            ));
        };
        if parts.peek().is_none() {
            // NONBLOCK prevents a raced FIFO/device from blocking before fstat.
            let flags = OFlags::RDONLY | OFlags::NOFOLLOW | OFlags::NONBLOCK | OFlags::CLOEXEC;
            return rustix::fs::openat(&directory, name, flags, Mode::empty())
                .map(File::from)
                .map_err(Into::into);
        }
        directory = rustix::fs::openat(&directory, name, directory_flags, Mode::empty())?;
    }
    Err(io::Error::new(
        io::ErrorKind::InvalidInput,
        "file name required",
    ))
}

#[cfg(windows)]
fn open_no_follow(path: &Path) -> io::Result<File> {
    let parent = path
        .parent()
        .ok_or_else(|| io::Error::new(io::ErrorKind::InvalidInput, "authority parent required"))?;
    let name = path
        .file_name()
        .and_then(|name| name.to_str())
        .ok_or_else(|| {
            io::Error::new(
                io::ErrorKind::InvalidInput,
                "literal authority file name required",
            )
        })?;
    let directory = codex_utils_path::open_existing_private_state_directory(parent)?;
    codex_utils_path::open_frozen_private_state_child(&directory, name)
}

#[cfg(not(any(unix, windows)))]
fn open_no_follow(_path: &Path) -> io::Result<File> {
    // A platform-specific handle/reparse-point implementation must be qualified
    // before this security profile can be advertised on that platform.
    Err(io::Error::new(
        io::ErrorKind::Unsupported,
        "no-follow authority file profile unavailable",
    ))
}
