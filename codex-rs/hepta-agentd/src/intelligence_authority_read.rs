//! Bounded reads of one currently observed authority file.

use std::fs::File;
use std::fs::Metadata;
use std::io;
use std::io::Read;
use std::path::Path;
use std::path::PathBuf;

use super::MAX_INTELLIGENCE_AUTHORITY_FILE_BYTES;

pub(super) fn read_authority_bytes(path: &Path) -> io::Result<Vec<u8>> {
    AuthorityFileRead::open(path)?.read()
}

/// Retain the admitted descriptor through the bounded read and pathname check.
pub(super) struct AuthorityFileRead {
    path: PathBuf,
    file: File,
    before: Metadata,
}

impl AuthorityFileRead {
    pub(super) fn open(path: &Path) -> io::Result<Self> {
        let before = checked_path_metadata(path)?;
        let file = open_authority_file(path)?;
        let opened = file.metadata()?;
        check_metadata(&opened)?;
        if !same_metadata(&before, &opened) {
            return Err(invalid("authority pathname and opened descriptor differ"));
        }
        Ok(Self {
            path: path.to_path_buf(),
            file,
            before,
        })
    }

    pub(super) fn read(mut self) -> io::Result<Vec<u8>> {
        let mut bytes = Vec::new();
        self.file
            .by_ref()
            .take(MAX_INTELLIGENCE_AUTHORITY_FILE_BYTES + 1)
            .read_to_end(&mut bytes)?;
        let opened_after = self.file.metadata()?;
        let path_after = checked_path_metadata(&self.path)?;
        check_metadata(&opened_after)?;
        if u64::try_from(bytes.len()).unwrap_or(u64::MAX) != self.before.len()
            || !same_metadata(&self.before, &opened_after)
            || !same_metadata(&self.before, &path_after)
        {
            return Err(invalid("authority file changed while being read"));
        }
        Ok(bytes)
    }
}

fn checked_path_metadata(path: &Path) -> io::Result<Metadata> {
    #[cfg(unix)]
    let metadata = std::fs::symlink_metadata(path)?;
    #[cfg(not(unix))]
    let metadata = std::fs::metadata(path)?;
    check_metadata(&metadata)?;
    Ok(metadata)
}

fn check_metadata(metadata: &Metadata) -> io::Result<()> {
    if !metadata.is_file()
        || metadata.len() == 0
        || metadata.len() > MAX_INTELLIGENCE_AUTHORITY_FILE_BYTES
    {
        return Err(invalid(
            "authority input must be a nonempty bounded regular file",
        ));
    }
    #[cfg(unix)]
    {
        use std::os::unix::fs::PermissionsExt;
        if metadata.permissions().mode() & 0o022 != 0 {
            return Err(invalid("authority input must not be writable by others"));
        }
    }
    Ok(())
}

#[cfg(unix)]
fn open_authority_file(path: &Path) -> io::Result<File> {
    Ok(rustix::fs::open(
        path,
        rustix::fs::OFlags::RDONLY
            | rustix::fs::OFlags::NOFOLLOW
            | rustix::fs::OFlags::CLOEXEC
            | rustix::fs::OFlags::NONBLOCK,
        rustix::fs::Mode::empty(),
    )?
    .into())
}

#[cfg(not(unix))]
fn open_authority_file(path: &Path) -> io::Result<File> {
    File::open(path)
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
