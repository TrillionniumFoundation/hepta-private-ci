//! Unix planner files stay relative to held, owner-only directory descriptors.
//! The host controls ancestor resolution at open time. Locks coordinate writers
//! with the same credentials; they do not isolate mutually hostile processes.

use std::fs;
use std::fs::File;
use std::io::Read;
use std::io::Write;
use std::os::unix::ffi::OsStrExt;
use std::os::unix::fs::DirBuilderExt;
use std::os::unix::fs::MetadataExt;
use std::path::Path;

use rustix::fs::AtFlags;
use rustix::fs::Dir;
use rustix::fs::Mode;
use rustix::fs::OFlags;

use super::OpenMode;
use super::PlannerStoreError;

pub(super) struct StoreDirectory {
    file: File,
}

impl StoreDirectory {
    pub(super) fn open(path: &Path) -> Result<Self, PlannerStoreError> {
        if !path.try_exists()? {
            fs::DirBuilder::new()
                .recursive(true)
                .mode(0o700)
                .create(path)?;
            if let Some(parent) = path.parent() {
                // Ancestors are selected by the host and may include trusted aliases.
                File::open(parent)?.sync_all()?;
            }
        }
        Self::existing(path)
    }

    fn existing(path: &Path) -> Result<Self, PlannerStoreError> {
        let descriptor = rustix::fs::open(
            path,
            OFlags::RDONLY | OFlags::DIRECTORY | OFlags::NOFOLLOW | OFlags::CLOEXEC,
            Mode::empty(),
        )
        .map_err(std::io::Error::from)?;
        let file = File::from(descriptor);
        validate_directory(&file)?;
        Ok(Self { file })
    }

    pub(super) fn child(&self, name: &str) -> Result<Self, PlannerStoreError> {
        match rustix::fs::mkdirat(&self.file, name, Mode::RWXU) {
            Ok(()) => self.sync()?,
            Err(rustix::io::Errno::EXIST) => (),
            Err(error) => return Err(std::io::Error::from(error).into()),
        }
        let descriptor = rustix::fs::openat(
            &self.file,
            name,
            OFlags::RDONLY | OFlags::DIRECTORY | OFlags::NOFOLLOW | OFlags::CLOEXEC,
            Mode::empty(),
        )
        .map_err(std::io::Error::from)?;
        let file = File::from(descriptor);
        validate_directory(&file)?;
        Ok(Self { file })
    }

    pub(super) fn open_file(
        &self,
        name: impl AsRef<Path>,
        mode: OpenMode,
    ) -> Result<File, PlannerStoreError> {
        let access = match mode {
            OpenMode::Read => OFlags::RDONLY,
            OpenMode::ReadWrite => OFlags::RDWR,
            OpenMode::CreateOrOpen => OFlags::RDWR | OFlags::CREATE,
            OpenMode::CreateNew => OFlags::RDWR | OFlags::CREATE | OFlags::EXCL,
        };
        let descriptor = rustix::fs::openat(
            &self.file,
            name.as_ref(),
            access | OFlags::NOFOLLOW | OFlags::CLOEXEC | OFlags::NONBLOCK,
            Mode::RUSR | Mode::WUSR,
        )
        .map_err(std::io::Error::from)?;
        let file = File::from(descriptor);
        validate_file(&file)?;
        Ok(file)
    }

    pub(super) fn exists(&self, name: impl AsRef<Path>) -> Result<bool, PlannerStoreError> {
        match self.open_file(name, OpenMode::Read) {
            Ok(_) => Ok(true),
            Err(PlannerStoreError::Io(error)) if error.kind() == std::io::ErrorKind::NotFound => {
                Ok(false)
            }
            Err(error) => Err(error),
        }
    }

    pub(super) fn read(
        &self,
        name: impl AsRef<Path>,
        maximum: u64,
    ) -> Result<Vec<u8>, PlannerStoreError> {
        let file = self.open_file(name, OpenMode::Read)?;
        let before = validate_file(&file)?;
        if before.len() > maximum {
            return Err(PlannerStoreError::LimitExceeded);
        }
        let mut bytes = Vec::new();
        (&file)
            .take(maximum.saturating_add(1))
            .read_to_end(&mut bytes)?;
        if bytes.len() as u64 > maximum {
            return Err(PlannerStoreError::LimitExceeded);
        }
        let after = validate_file(&file)?;
        if before.len() != bytes.len() as u64
            || before.len() != after.len()
            || before.mtime() != after.mtime()
            || before.mtime_nsec() != after.mtime_nsec()
            || before.ctime() != after.ctime()
            || before.ctime_nsec() != after.ctime_nsec()
        {
            return Err(PlannerStoreError::Corrupt);
        }
        Ok(bytes)
    }

    pub(super) fn contents_size(
        &self,
        maximum_entries: usize,
    ) -> Result<(usize, u64), PlannerStoreError> {
        let entries = Dir::read_from(&self.file).map_err(std::io::Error::from)?;
        let mut count = 0_usize;
        let mut total = 0_u64;
        for entry in entries {
            let entry = entry.map_err(std::io::Error::from)?;
            let name = entry.file_name().to_bytes();
            if name == b"." || name == b".." {
                continue;
            }
            count = count
                .checked_add(1)
                .ok_or(PlannerStoreError::LimitExceeded)?;
            if count > maximum_entries {
                return Err(PlannerStoreError::LimitExceeded);
            }
            let file = self.open_file(std::ffi::OsStr::from_bytes(name), OpenMode::Read)?;
            total = total
                .checked_add(validate_file(&file)?.len())
                .ok_or(PlannerStoreError::LimitExceeded)?;
        }
        Ok((count, total))
    }

    pub(super) fn create(
        &self,
        name: impl AsRef<Path>,
        bytes: &[u8],
    ) -> Result<(), PlannerStoreError> {
        let name = name.as_ref();
        if self.exists(name)? {
            let current = self.read(name, bytes.len() as u64)?;
            return if current == bytes {
                Ok(())
            } else {
                Err(PlannerStoreError::IdentityConflict)
            };
        }
        self.replace(name, bytes)
    }

    pub(super) fn replace(
        &self,
        name: impl AsRef<Path>,
        bytes: &[u8],
    ) -> Result<(), PlannerStoreError> {
        let name = name.as_ref();
        self.exists(name)?;
        let temporary = name.with_extension("next");
        if self.exists(&temporary)? {
            rustix::fs::unlinkat(&self.file, &temporary, AtFlags::empty())
                .map_err(std::io::Error::from)?;
        }
        let mut file = self.open_file(&temporary, OpenMode::CreateNew)?;
        file.write_all(bytes)?;
        file.sync_all()?;
        drop(file);
        rustix::fs::renameat(&self.file, &temporary, &self.file, name)
            .map_err(std::io::Error::from)?;
        self.sync()
    }

    pub(super) fn sync(&self) -> Result<(), PlannerStoreError> {
        self.file.sync_all()?;
        Ok(())
    }
}

fn validate_directory(file: &File) -> Result<(), PlannerStoreError> {
    let metadata = file.metadata()?;
    if !metadata.is_dir() {
        return Err(PlannerStoreError::Corrupt);
    }
    if metadata.mode() & 0o077 != 0 || metadata.uid() != rustix::process::geteuid().as_raw() {
        return Err(PlannerStoreError::UnsafePermissions);
    }
    Ok(())
}

fn validate_file(file: &File) -> Result<fs::Metadata, PlannerStoreError> {
    let metadata = file.metadata()?;
    if !metadata.is_file() {
        return Err(PlannerStoreError::Corrupt);
    }
    if metadata.mode() & 0o077 != 0
        || metadata.uid() != rustix::process::geteuid().as_raw()
        || metadata.nlink() != 1
    {
        return Err(PlannerStoreError::UnsafePermissions);
    }
    Ok(metadata)
}

pub(crate) fn private_dir(path: &Path) -> Result<(), PlannerStoreError> {
    let _directory = StoreDirectory::open(path)?;
    sync_directory(path)
}

pub(crate) fn sync_directory(path: &Path) -> Result<(), PlannerStoreError> {
    StoreDirectory::existing(path)?.sync()
}

pub(crate) fn read_bounded(path: &Path, maximum: u64) -> Result<Vec<u8>, PlannerStoreError> {
    let parent = path.parent().ok_or(PlannerStoreError::Corrupt)?;
    let name = path.file_name().ok_or(PlannerStoreError::Corrupt)?;
    StoreDirectory::existing(parent)?.read(name, maximum)
}

pub(crate) fn atomic_create(path: &Path, bytes: &[u8]) -> Result<(), PlannerStoreError> {
    let parent = path.parent().ok_or(PlannerStoreError::Corrupt)?;
    let name = path.file_name().ok_or(PlannerStoreError::Corrupt)?;
    StoreDirectory::existing(parent)?.create(name, bytes)
}

#[cfg(test)]
#[path = "planner_store_unix_tests.rs"]
mod tests;
