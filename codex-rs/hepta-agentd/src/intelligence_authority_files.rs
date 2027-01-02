//! Bounded authority and recovery reads through their original no-follow handles.
//! Retain descriptor identity through the read, then revalidate the current path.

use std::fs::File;
use std::fs::Metadata;
use std::io;
use std::io::Read;
use std::path::Path;
use std::path::PathBuf;

pub(crate) fn read_bounded(path: &Path, maximum: usize) -> io::Result<Vec<u8>> {
    AuthorityFileRead::open_bounded(path, maximum)?.read()
}

/// The actual runtime reader also supports the existing deterministic
/// replacement/growth regressions through its retained original descriptor.
pub(crate) struct AuthorityFileRead {
    path: PathBuf,
    file: File,
    before: Metadata,
    maximum: usize,
}

impl AuthorityFileRead {
    #[cfg(test)]
    pub(crate) fn open(path: &Path) -> io::Result<Self> {
        Self::open_bounded(path, 64 * 1024)
    }

    fn open_bounded(path: &Path, maximum: usize) -> io::Result<Self> {
        if maximum == 0 || !path.is_absolute() {
            return Err(io::Error::new(
                io::ErrorKind::InvalidInput,
                "bounded absolute file required",
            ));
        }
        let file = open_no_follow(path)?;
        let before = file.metadata()?;
        check_metadata(&before, maximum)?;
        Ok(Self {
            path: path.to_path_buf(),
            file,
            before,
            maximum,
        })
    }

    pub(crate) fn read(mut self) -> io::Result<Vec<u8>> {
        let bytes = read_original_file(&mut self.file, &self.before, self.maximum)?;
        // Reopen through the same no-follow component walk. This handle is
        // compared with the retained reader; it never authorizes another read.
        let located = open_no_follow(&self.path)?.metadata()?;
        check_metadata(&located, self.maximum)?;
        if !same_metadata(&self.before, &located) {
            return Err(invalid("authority path changed while being read"));
        }
        Ok(bytes)
    }
}

pub(crate) fn read_opened_bounded(mut file: File, maximum: usize) -> io::Result<Vec<u8>> {
    let before = file.metadata()?;
    check_metadata(&before, maximum)?;
    read_original_file(&mut file, &before, maximum)
}

fn read_original_file(file: &mut File, before: &Metadata, maximum: usize) -> io::Result<Vec<u8>> {
    let mut bytes = Vec::with_capacity(usize::try_from(before.len()).unwrap_or(maximum));
    file.by_ref()
        .take((maximum as u64).saturating_add(1))
        .read_to_end(&mut bytes)?;
    let after = file.metadata()?;
    check_metadata(&after, maximum)?;
    if bytes.is_empty()
        || bytes.len() > maximum
        || u64::try_from(bytes.len()).unwrap_or(u64::MAX) != before.len()
        || !same_metadata(before, &after)
    {
        return Err(invalid("authority file changed while being read"));
    }
    Ok(bytes)
}

fn check_metadata(metadata: &Metadata, maximum: usize) -> io::Result<()> {
    if maximum == 0 {
        return Err(io::Error::new(
            io::ErrorKind::InvalidInput,
            "zero read bound",
        ));
    }
    if !metadata.is_file() || metadata.len() == 0 || metadata.len() > maximum as u64 {
        return Err(invalid("invalid bounded regular file"));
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
    Ok(())
}

#[cfg(unix)]
fn same_metadata(left: &Metadata, right: &Metadata) -> bool {
    use std::os::unix::fs::MetadataExt;
    let identity = |metadata: &Metadata| {
        (
            metadata.dev(),
            metadata.ino(),
            metadata.mode(),
            metadata.nlink(),
            metadata.uid(),
            metadata.gid(),
            metadata.len(),
            metadata.mtime(),
            metadata.mtime_nsec(),
            metadata.ctime(),
            metadata.ctime_nsec(),
        )
    };
    identity(left) == identity(right)
}

#[cfg(not(unix))]
fn same_metadata(left: &Metadata, right: &Metadata) -> bool {
    left.file_type() == right.file_type()
        && left.len() == right.len()
        && left.permissions().readonly() == right.permissions().readonly()
        && left.modified().ok() == right.modified().ok()
        && left.created().ok() == right.created().ok()
}

fn invalid(message: &'static str) -> io::Error {
    io::Error::new(io::ErrorKind::InvalidData, message)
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
