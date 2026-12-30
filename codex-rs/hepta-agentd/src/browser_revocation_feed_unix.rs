//! Unix private-file reads anchored to the original directory descriptor.

use super::BrowserRevocationFeedError;
use super::MAX_FEED_BYTES;
use rustix::fs::Mode;
use rustix::fs::OFlags;
use std::ffi::OsString;
use std::fs::File;
use std::fs::Metadata;
use std::io;
use std::io::Read;
use std::os::unix::fs::MetadataExt;
use std::path::Component;
use std::path::Path;
use std::path::PathBuf;

pub(super) struct Source {
    parent: PathBuf,
    name: OsString,
    directory: File,
    identity: (u64, u64),
}

struct OpenedFeed {
    file: File,
    before: Snapshot,
    directory_before: Snapshot,
}

#[derive(Eq, PartialEq)]
struct Snapshot {
    device: u64,
    inode: u64,
    mode: u32,
    uid: u32,
    gid: u32,
    links: u64,
    length: u64,
    modified: (i64, i64),
    changed: (i64, i64),
}

impl Snapshot {
    fn from_metadata(metadata: &Metadata) -> Self {
        Self {
            device: metadata.dev(),
            inode: metadata.ino(),
            mode: metadata.mode(),
            uid: metadata.uid(),
            gid: metadata.gid(),
            links: metadata.nlink(),
            length: metadata.len(),
            modified: (metadata.mtime(), metadata.mtime_nsec()),
            changed: (metadata.ctime(), metadata.ctime_nsec()),
        }
    }
}

impl Source {
    pub(super) fn open(path: PathBuf) -> Result<Self, BrowserRevocationFeedError> {
        if !path.is_absolute() {
            return Err(BrowserRevocationFeedError::Invalid(
                "feed path must be absolute",
            ));
        }
        let name = path
            .file_name()
            .ok_or(BrowserRevocationFeedError::Invalid(
                "feed requires one file name",
            ))?
            .to_os_string();
        let parent = path
            .parent()
            .ok_or(BrowserRevocationFeedError::Invalid(
                "feed requires a parent",
            ))?
            .to_path_buf();
        let directory = open_directory(&parent)?;
        let metadata = directory.metadata()?;
        Ok(Self {
            parent,
            name,
            directory,
            identity: (metadata.dev(), metadata.ino()),
        })
    }

    pub(super) fn read(&self) -> Result<Vec<u8>, BrowserRevocationFeedError> {
        let mut opened = self.open_snapshot()?;
        self.read_snapshot(&mut opened)
    }

    fn require_original_directory(&self) -> Result<(), BrowserRevocationFeedError> {
        let current = open_directory(&self.parent)?;
        let metadata = current.metadata()?;
        if (metadata.dev(), metadata.ino()) != self.identity {
            return Err(BrowserRevocationFeedError::Invalid(
                "feed parent was replaced",
            ));
        }
        Ok(())
    }

    fn open_snapshot(&self) -> Result<OpenedFeed, BrowserRevocationFeedError> {
        self.require_original_directory()?;
        let directory_before = directory_snapshot(&self.directory)?;
        // NONBLOCK prevents a substituted FIFO from waiting for a writer.
        // NOFOLLOW applies to the actual relative open, not a prior path stat.
        let file: File = rustix::fs::openat(
            &self.directory,
            self.name.as_os_str(),
            OFlags::RDONLY | OFlags::NOFOLLOW | OFlags::NONBLOCK | OFlags::CLOEXEC,
            Mode::empty(),
        )
        .map_err(io::Error::from)?
        .into();
        let before = file_snapshot(&file)?;
        Ok(OpenedFeed {
            file,
            before,
            directory_before,
        })
    }

    fn read_snapshot(
        &self,
        opened: &mut OpenedFeed,
    ) -> Result<Vec<u8>, BrowserRevocationFeedError> {
        // Revalidate the exact handle immediately before reading it. Even if a
        // trusted writer grows the file after this check, take enforces the cap.
        if file_snapshot(&opened.file)? != opened.before {
            return Err(BrowserRevocationFeedError::Invalid(
                "feed changed before reading",
            ));
        }
        let bytes = read_bounded(&mut opened.file)?;
        if u64::try_from(bytes.len()).ok() != Some(opened.before.length)
            || file_snapshot(&opened.file)? != opened.before
            || directory_snapshot(&self.directory)? != opened.directory_before
        {
            return Err(BrowserRevocationFeedError::Invalid(
                "feed changed during bounded reading",
            ));
        }
        self.require_original_directory()?;
        Ok(bytes)
    }
}

fn open_directory(path: &Path) -> Result<File, BrowserRevocationFeedError> {
    if !path.is_absolute() {
        return Err(BrowserRevocationFeedError::Invalid(
            "feed parent must be absolute",
        ));
    }
    let flags = OFlags::RDONLY | OFlags::DIRECTORY | OFlags::NOFOLLOW | OFlags::CLOEXEC;
    let mut directory: File = rustix::fs::open("/", flags, Mode::empty())
        .map_err(io::Error::from)?
        .into();
    // Walk every component by handle. Canonicalizing first could follow a
    // symlink and would not protect a subsequent path-based open.
    for component in path.components() {
        match component {
            Component::RootDir => {}
            Component::Normal(name) => {
                directory = rustix::fs::openat(&directory, name, flags, Mode::empty())
                    .map_err(io::Error::from)?
                    .into();
            }
            Component::Prefix(_) | Component::CurDir | Component::ParentDir => {
                return Err(BrowserRevocationFeedError::Invalid(
                    "feed parent requires an absolute normal path",
                ));
            }
        }
    }
    directory_snapshot(&directory)?;
    Ok(directory)
}

fn directory_snapshot(file: &File) -> Result<Snapshot, BrowserRevocationFeedError> {
    let metadata = file.metadata()?;
    if !metadata.is_dir()
        || metadata.uid() != rustix::process::geteuid().as_raw()
        || metadata.mode() & 0o077 != 0
    {
        return Err(BrowserRevocationFeedError::Invalid(
            "feed parent is not private and owner-owned",
        ));
    }
    Ok(Snapshot::from_metadata(&metadata))
}

fn file_snapshot(file: &File) -> Result<Snapshot, BrowserRevocationFeedError> {
    let metadata = file.metadata()?;
    if !metadata.is_file()
        || metadata.uid() != rustix::process::geteuid().as_raw()
        || metadata.mode() & 0o077 != 0
        || metadata.nlink() != 1
        || metadata.len() == 0
        || metadata.len() > MAX_FEED_BYTES
    {
        return Err(BrowserRevocationFeedError::Invalid(
            "feed must be a private owner-owned one-link bounded regular file",
        ));
    }
    Ok(Snapshot::from_metadata(&metadata))
}

fn read_bounded(reader: impl Read) -> io::Result<Vec<u8>> {
    let mut bytes = Vec::new();
    reader.take(MAX_FEED_BYTES + 1).read_to_end(&mut bytes)?;
    Ok(bytes)
}

#[cfg(test)]
#[path = "browser_revocation_feed_unix_tests.rs"]
mod tests;
