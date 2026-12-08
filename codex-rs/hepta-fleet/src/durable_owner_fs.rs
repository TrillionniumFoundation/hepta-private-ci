//! Descriptor-bound private storage for the one fleet owner transaction.
//!
//! A published inode normally has one link. The sole permitted second link
//! is its own, exact same-inode staging entry left between link and unlink.
//! Recovery removes that entry while the owner lock is held, then syncs both
//! the inode and directory before acknowledging any receipt.

#[cfg(unix)]
#[path = "durable_owner_fs_unix.rs"]
mod platform;
#[cfg(not(unix))]
#[path = "durable_owner_fs_other.rs"]
mod platform;

use std::fs::File;
use std::io;
use std::io::Read;
use std::io::Write;
use std::path::Path;
use std::sync::Arc;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;

static PUBLICATION_SEQUENCE: AtomicU64 = AtomicU64::new(1);

#[derive(Clone)]
pub(super) struct PrivateDirectory(Arc<platform::Directory>);

pub(super) struct BoundFile {
    pub(super) file: File,
    directory: PrivateDirectory,
    name: String,
    bound: u64,
}

pub(super) struct PublicationError {
    pub(super) published: bool,
    pub(super) source: io::Error,
}

impl PrivateDirectory {
    pub(super) fn open(path: &Path) -> io::Result<Self> {
        Ok(Self(Arc::new(platform::Directory::open(path)?)))
    }

    pub(super) fn path(&self) -> &Path {
        self.0.path()
    }

    pub(super) fn check(&self) -> io::Result<()> {
        self.0.check()
    }

    pub(super) fn child(&self, name: &str) -> io::Result<Self> {
        valid_name(name)?;
        Ok(Self(Arc::new(self.0.child(name, false)?)))
    }

    pub(super) fn create_child(&self, name: &str) -> io::Result<Self> {
        valid_name(name)?;
        let child = Self(Arc::new(self.0.child(name, true)?));
        self.sync()?;
        Ok(child)
    }

    pub(super) fn existing_or_create_child(&self, name: &str) -> io::Result<Self> {
        match self.create_child(name) {
            Ok(child) => Ok(child),
            Err(error) if error.kind() == io::ErrorKind::AlreadyExists => self.child(name),
            Err(error) => Err(error),
        }
    }

    pub(super) fn exists(&self, name: &str) -> io::Result<bool> {
        valid_name(name)?;
        self.0.exists(name)
    }

    pub(super) fn names(&self) -> io::Result<Vec<String>> {
        self.0.names()
    }

    pub(super) fn sync(&self) -> io::Result<()> {
        self.0.sync()
    }

    pub(super) fn create_file(&self, name: &str) -> io::Result<BoundFile> {
        valid_name(name)?;
        let file = self.0.open_file(name, true, true)?;
        let bound = BoundFile {
            file,
            directory: self.clone(),
            name: name.to_owned(),
            bound: u64::MAX,
        };
        bound.check()?;
        Ok(bound)
    }

    /// Lock files never accept multiple links or perform publication recovery.
    pub(super) fn open_lock(&self, name: &str) -> io::Result<BoundFile> {
        self.open_file(name, true, 4_096, false)
    }

    pub(super) fn open_published(&self, name: &str, bound: u64) -> io::Result<BoundFile> {
        self.open_file(name, false, bound, true)
    }

    fn open_file(
        &self,
        name: &str,
        write: bool,
        bound: u64,
        recover: bool,
    ) -> io::Result<BoundFile> {
        valid_name(name)?;
        let file = self.0.open_file(name, write, false)?;
        let links = self
            .0
            .check_file(name, &file, bound, if recover { 2 } else { 1 })?;
        if links == 2 {
            self.recover_staging_link(name, &file, bound)?;
        }
        let file = BoundFile {
            file,
            directory: self.clone(),
            name: name.to_owned(),
            bound,
        };
        file.check()?;
        Ok(file)
    }

    fn recover_staging_link(&self, name: &str, file: &File, bound: u64) -> io::Result<()> {
        let prefix = format!(".{name}.staging-");
        let mut matching = None;
        for candidate in self.names()? {
            let Some(suffix) = candidate
                .strip_prefix(&prefix)
                .and_then(|name| name.strip_suffix(".tmp"))
            else {
                continue;
            };
            let Some((pid, sequence)) = suffix.split_once('-') else {
                continue;
            };
            if ![pid, sequence]
                .iter()
                .all(|part| !part.is_empty() && part.bytes().all(|byte| byte.is_ascii_digit()))
            {
                continue;
            }
            let staged = self.0.open_file(&candidate, false, false)?;
            if platform::same_file(file, &staged)? {
                self.0.check_file(&candidate, &staged, bound, 2)?;
                if matching.replace(candidate).is_some() {
                    return Err(invalid());
                }
            }
        }
        let temporary = matching.ok_or_else(invalid)?;
        // This is our publication's second directory entry, not an arbitrary
        // extra hardlink or a same-named file in a replaced directory.
        self.0.check_file(name, file, bound, 2)?;
        self.0.unlink(&temporary)?;
        self.0.check_file(name, file, bound, 1)?;
        file.sync_all()?;
        self.sync()
    }

    pub(super) fn read(&self, name: &str, bound: u64) -> io::Result<Vec<u8>> {
        self.open_published(name, bound)?.read()
    }

    pub(super) fn remove_published(&self, name: &str, bound: u64) -> io::Result<()> {
        let file = self.open_published(name, bound)?;
        file.check()?;
        self.0.unlink(name)?;
        self.check()
    }

    pub(super) fn publish_new(
        &self,
        name: &str,
        bytes: &[u8],
        after_link: impl FnOnce() -> io::Result<()>,
    ) -> Result<(), PublicationError> {
        let mut published = false;
        let result = (|| {
            valid_name(name)?;
            let temporary = staging_name(name);
            let mut staged = self.create_file(&temporary)?;
            staged.file.write_all(bytes)?;
            staged.sync()?;
            self.0.link(&temporary, name)?;
            published = true;
            self.check()?;
            // The fixture may die here. Recovery recognizes only this exact
            // published inode's own staging link; it does not delete debris.
            after_link()?;
            self.0
                .check_file(&temporary, &staged.file, bytes.len() as u64, 2)?;
            self.0
                .check_file(name, &staged.file, bytes.len() as u64, 2)?;
            self.0.unlink(&temporary)?;
            self.0
                .check_file(name, &staged.file, bytes.len() as u64, 1)?;
            self.sync()
        })();
        result.map_err(|source| PublicationError { published, source })
    }

    pub(super) fn replace(&self, name: &str, bytes: &[u8], bound: u64) -> io::Result<()> {
        let previous = self.open_published(name, bound)?;
        let temporary = staging_name(name);
        let mut staged = self.create_file(&temporary)?;
        staged.file.write_all(bytes)?;
        staged.sync()?;
        previous.check()?;
        self.0.rename(&temporary, name)?;
        self.0.check_file(name, &staged.file, bound, 1)?;
        self.sync()
    }
}

impl BoundFile {
    pub(super) fn check(&self) -> io::Result<()> {
        self.directory
            .0
            .check_file(&self.name, &self.file, self.bound, 1)
            .map(|_| ())
    }

    pub(super) fn sync(&self) -> io::Result<()> {
        self.check()?;
        self.file.sync_all()?;
        self.check()
    }

    fn read(&self) -> io::Result<Vec<u8>> {
        self.check()?;
        let mut bytes = Vec::new();
        (&self.file)
            .take(self.bound.saturating_add(1))
            .read_to_end(&mut bytes)?;
        if bytes.len() as u64 > self.bound {
            return Err(invalid());
        }
        self.check()?;
        Ok(bytes)
    }
}

fn staging_name(name: &str) -> String {
    format!(
        ".{name}.staging-{}-{}.tmp",
        std::process::id(),
        PUBLICATION_SEQUENCE.fetch_add(1, Ordering::Relaxed)
    )
}

fn valid_name(name: &str) -> io::Result<()> {
    if name.is_empty()
        || name == "."
        || name == ".."
        || name
            .chars()
            .any(|character| matches!(character, '/' | '\\' | '\0'))
    {
        return Err(invalid());
    }
    Ok(())
}

fn invalid() -> io::Error {
    io::Error::new(
        io::ErrorKind::InvalidData,
        "unbound or non-private fleet storage",
    )
}
