//! Preserve the existing non-Unix private-directory/ACL behavior. Descriptor
//! ownership and directory-sync durability are qualified by the Unix backend;
//! this fallback does not claim those additional platform guarantees.

use super::invalid;
use std::fs::File;
use std::fs::OpenOptions;
use std::io;
use std::path::Path;
use std::path::PathBuf;
use std::sync::Arc;

pub(super) struct Directory {
    path: PathBuf,
}

impl Directory {
    pub(super) fn open(path: &Path) -> io::Result<Self> {
        let directory = Self {
            path: path.to_path_buf(),
        };
        directory.check()?;
        Ok(Self {
            path: path.canonicalize()?,
        })
    }
    pub(super) fn path(&self) -> &Path {
        &self.path
    }
    pub(super) fn check(&self) -> io::Result<()> {
        let metadata = std::fs::symlink_metadata(&self.path)?;
        if !self.path.is_absolute() || !metadata.is_dir() || metadata.file_type().is_symlink() {
            return Err(invalid());
        }
        Ok(())
    }
    pub(super) fn child(self: &Arc<Self>, name: &str, create: bool) -> io::Result<Self> {
        self.check()?;
        let path = self.path.join(name);
        if create {
            crate::registry::create_private_directory(&path)?;
        }
        Self::open(&path)
    }
    pub(super) fn exists(&self, name: &str) -> io::Result<bool> {
        self.check()?;
        match std::fs::symlink_metadata(self.path.join(name)) {
            Ok(_) => Ok(true),
            Err(error) if error.kind() == io::ErrorKind::NotFound => Ok(false),
            Err(error) => Err(error),
        }
    }
    pub(super) fn names(&self) -> io::Result<Vec<String>> {
        self.check()?;
        std::fs::read_dir(&self.path)?
            .map(|entry| entry?.file_name().into_string().map_err(|_| invalid()))
            .collect()
    }
    pub(super) fn open_file(&self, name: &str, write: bool, create: bool) -> io::Result<File> {
        self.check()?;
        let path = self.path.join(name);
        if !create {
            let metadata = std::fs::symlink_metadata(&path)?;
            if !metadata.is_file() || metadata.file_type().is_symlink() {
                return Err(invalid());
            }
        }
        OpenOptions::new()
            .read(true)
            .write(write)
            .create_new(create)
            .open(path)
    }
    pub(super) fn check_file(
        &self,
        name: &str,
        file: &File,
        bound: u64,
        _allowed_links: u64,
    ) -> io::Result<u64> {
        self.check()?;
        let metadata = std::fs::symlink_metadata(self.path.join(name))?;
        let descriptor = file.metadata()?;
        if !metadata.is_file()
            || metadata.file_type().is_symlink()
            || !descriptor.is_file()
            || metadata.len() > bound
            || descriptor.len() > bound
        {
            return Err(invalid());
        }
        Ok(1)
    }
    pub(super) fn link(&self, source: &str, target: &str) -> io::Result<()> {
        self.check()?;
        std::fs::hard_link(self.path.join(source), self.path.join(target))
    }
    pub(super) fn unlink(&self, name: &str) -> io::Result<()> {
        self.check()?;
        std::fs::remove_file(self.path.join(name))
    }
    pub(super) fn rename(&self, source: &str, target: &str) -> io::Result<()> {
        self.check()?;
        std::fs::rename(self.path.join(source), self.path.join(target))
    }
    pub(super) fn sync(&self) -> io::Result<()> {
        self.check()
    }
}

pub(super) fn same_file(_left: &File, _right: &File) -> io::Result<bool> {
    Err(invalid())
}
