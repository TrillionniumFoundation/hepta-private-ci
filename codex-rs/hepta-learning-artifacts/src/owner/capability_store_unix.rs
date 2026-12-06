//! Descriptor-relative operations for the explicit owner-store adapter.

use std::ffi::OsStr;
use std::ffi::OsString;
use std::fs::File;
use std::io;
use std::io::Read;
use std::io::Write;
use std::os::fd::AsFd;
use std::os::fd::BorrowedFd;
use std::os::fd::OwnedFd;
use std::path::Component;
use std::path::Path;
use std::path::PathBuf;

use rustix::fs::Mode;
use rustix::fs::OFlags;
use rustix::fs::fsync;
use rustix::fs::mkdirat;
#[cfg(not(target_os = "linux"))]
use rustix::fs::open;
#[cfg(not(target_os = "linux"))]
use rustix::fs::openat;
#[cfg(target_os = "linux")]
use rustix::fs::openat2;
#[cfg(target_os = "linux")]
use rustix::fs::ResolveFlags;
#[cfg(target_os = "linux")]
use rustix::fs::CWD;

use crate::HostDurabilityError;
use crate::provision_private_root_v1;

use super::OwnerCapabilityStoreProfileV1;
use super::OwnerDurableStoreV1;
use super::OwnerJournalError;
use super::owner_capability_store_profile_v1;

pub struct CapabilityOwnerDurableStoreV1 {
    root_path: PathBuf,
    root: OwnedFd,
}

impl std::fmt::Debug for CapabilityOwnerDurableStoreV1 {
    fn fmt(&self, formatter: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        formatter
            .debug_struct("CapabilityOwnerDurableStoreV1")
            .field("root", &self.root_path)
            .field("profile", &self.profile())
            .finish_non_exhaustive()
    }
}

impl CapabilityOwnerDurableStoreV1 {
    pub fn open(root: impl AsRef<Path>) -> Result<Self, OwnerJournalError> {
        let root_path =
            provision_private_root_v1(root).map_err(OwnerJournalError::Durability)?;
        let root = open_root(&root_path)?;
        let value = Self { root_path, root };
        for relative in [
            "host",
            "host/requests",
            "host/results",
            "host/audit",
            "host/status",
            "host/backups",
        ] {
            value.ensure_directory(Path::new(relative))?;
        }
        Ok(value)
    }

    #[must_use]
    pub const fn profile(&self) -> OwnerCapabilityStoreProfileV1 {
        owner_capability_store_profile_v1()
    }

    fn with_parent<T>(
        &self,
        relative: &Path,
        operation: impl FnOnce(BorrowedFd<'_>, &OsStr) -> Result<T, OwnerJournalError>,
    ) -> Result<T, OwnerJournalError> {
        let mut components = relative_components(relative)?;
        let leaf = components.pop().ok_or(OwnerJournalError::InvalidPath)?;
        let mut current: Option<OwnedFd> = None;
        for component in components {
            let parent = match current.as_ref() {
                Some(directory) => directory.as_fd(),
                None => self.root.as_fd(),
            };
            current = Some(open_directory(parent, &component)?);
        }
        let parent = match current.as_ref() {
            Some(directory) => directory.as_fd(),
            None => self.root.as_fd(),
        };
        operation(parent, &leaf)
    }

    fn ensure_directory_capability(
        &self,
        relative: &Path,
    ) -> Result<(), OwnerJournalError> {
        let components = relative_components(relative)?;
        let mut current: Option<OwnedFd> = None;
        let mut current_path = self.root_path.clone();
        for component in components {
            let parent = match current.as_ref() {
                Some(directory) => directory.as_fd(),
                None => self.root.as_fd(),
            };
            let next = match open_directory(parent, &component) {
                Ok(directory) => {
                    sync_parent(parent, &current_path)?;
                    directory
                },
                Err(OwnerJournalError::Io(error))
                    if error.kind() == io::ErrorKind::NotFound =>
                {
                    match mkdirat(parent, &component, Mode::from_raw_mode(0o700)) {
                        Ok(()) | Err(rustix::io::Errno::EXIST) => {}
                        Err(error) => return Err(errno_to_io(error).into()),
                    }
                    sync_parent(parent, &current_path)?;
                    open_directory(parent, &component)?
                }
                Err(error) => return Err(error),
            };
            current_path.push(&component);
            current = Some(next);
        }
        Ok(())
    }
}

impl OwnerDurableStoreV1 for CapabilityOwnerDurableStoreV1 {
    fn root(&self) -> &Path {
        &self.root_path
    }

    fn ensure_directory(&self, relative: &Path) -> Result<(), OwnerJournalError> {
        self.ensure_directory_capability(relative)
    }

    fn write_new(&self, relative: &Path, bytes: &[u8]) -> Result<(), OwnerJournalError> {
        let logical_parent = self.root_path.join(relative.parent().ok_or(OwnerJournalError::InvalidPath)?);
        self.with_parent(relative, |parent, leaf| {
            let descriptor = match open_beneath(
                parent,
                leaf,
                OFlags::WRONLY
                    | OFlags::CREATE
                    | OFlags::EXCL
                    | OFlags::NOFOLLOW
                    | OFlags::CLOEXEC,
                Mode::from_raw_mode(0o600),
            ) {
                Ok(descriptor) => descriptor,
                Err(OwnerJournalError::Io(error))
                    if error.kind() == io::ErrorKind::AlreadyExists =>
                {
                    return Err(OwnerJournalError::Durability(
                        HostDurabilityError::ExistingTarget,
                    ));
                }
                Err(error) => return Err(error),
            };
            let mut file = File::from(descriptor);
            if !file.metadata()?.is_file() {
                return Err(OwnerJournalError::InvalidPath);
            }
            if let Err(error) = file.write_all(bytes).and_then(|()| file.sync_all()) {
                return Err(OwnerJournalError::Durability(
                    HostDurabilityError::Indeterminate(error),
                ));
            }
            drop(file);
            sync_parent(parent, &logical_parent)
        })
    }

    fn sync_exact(&self, relative: &Path, expected: &[u8]) -> Result<(), OwnerJournalError> {
        let logical_parent = self.root_path.join(relative.parent().ok_or(OwnerJournalError::InvalidPath)?);
        self.with_parent(relative, |parent, leaf| {
            let descriptor = open_beneath(
                parent,
                leaf,
                OFlags::RDWR | OFlags::NOFOLLOW | OFlags::NONBLOCK | OFlags::CLOEXEC,
                Mode::empty(),
            )?;
            let mut file = File::from(descriptor);
            let metadata = file.metadata()?;
            if !metadata.is_file() || metadata.len() != expected.len() as u64 {
                return Err(OwnerJournalError::Corrupt);
            }
            let mut bytes = Vec::with_capacity(expected.len());
            (&mut file)
                .take(expected.len() as u64 + 1)
                .read_to_end(&mut bytes)?;
            if bytes != expected {
                return Err(OwnerJournalError::ReplayConflict);
            }
            file.sync_all().map_err(|error| {
                OwnerJournalError::Durability(HostDurabilityError::Indeterminate(error))
            })?;
            sync_parent(parent, &logical_parent)
        })
    }

    fn read_optional(
        &self,
        relative: &Path,
        maximum_bytes: usize,
    ) -> Result<Option<Vec<u8>>, OwnerJournalError> {
        self.with_parent(relative, |parent, leaf| {
            let descriptor = match open_beneath(
                parent,
                leaf,
                OFlags::RDONLY
                    | OFlags::NOFOLLOW
                    | OFlags::NONBLOCK
                    | OFlags::CLOEXEC,
                Mode::empty(),
            ) {
                Ok(descriptor) => descriptor,
                Err(OwnerJournalError::Io(error))
                    if error.kind() == io::ErrorKind::NotFound =>
                {
                    return Ok(None);
                }
                Err(error) => return Err(error),
            };
            let file = File::from(descriptor);
            let metadata = file.metadata()?;
            if !metadata.is_file() || metadata.len() > maximum_bytes as u64 {
                return Err(OwnerJournalError::Corrupt);
            }
            let mut bytes = Vec::with_capacity(metadata.len() as usize);
            file.take(maximum_bytes as u64 + 1)
                .read_to_end(&mut bytes)?;
            if bytes.len() > maximum_bytes {
                return Err(OwnerJournalError::Corrupt);
            }
            Ok(Some(bytes))
        })
    }
}

#[cfg(target_os = "linux")]
fn open_root(path: &Path) -> Result<OwnedFd, OwnerJournalError> {
    openat2(
        CWD,
        path,
        OFlags::RDONLY | OFlags::DIRECTORY | OFlags::CLOEXEC,
        Mode::empty(),
        ResolveFlags::NO_SYMLINKS | ResolveFlags::NO_MAGICLINKS,
    )
    .map_err(resolve_errno)
}

#[cfg(not(target_os = "linux"))]
fn open_root(path: &Path) -> Result<OwnedFd, OwnerJournalError> {
    open(
        path,
        OFlags::RDONLY | OFlags::DIRECTORY | OFlags::NOFOLLOW | OFlags::CLOEXEC,
        Mode::empty(),
    )
    .map_err(resolve_errno)
}

#[cfg(target_os = "linux")]
fn open_beneath(
    parent: BorrowedFd<'_>,
    name: &OsStr,
    flags: OFlags,
    mode: Mode,
) -> Result<OwnedFd, OwnerJournalError> {
    openat2(
        parent,
        name,
        flags,
        mode,
        ResolveFlags::BENEATH
            | ResolveFlags::NO_SYMLINKS
            | ResolveFlags::NO_MAGICLINKS,
    )
    .map_err(resolve_errno)
}

#[cfg(not(target_os = "linux"))]
fn open_beneath(
    parent: BorrowedFd<'_>,
    name: &OsStr,
    flags: OFlags,
    mode: Mode,
) -> Result<OwnedFd, OwnerJournalError> {
    openat(parent, name, flags, mode).map_err(resolve_errno)
}

fn open_directory(
    parent: BorrowedFd<'_>,
    name: &OsStr,
) -> Result<OwnedFd, OwnerJournalError> {
    open_beneath(
        parent,
        name,
        OFlags::RDONLY | OFlags::DIRECTORY | OFlags::NOFOLLOW | OFlags::CLOEXEC,
        Mode::empty(),
    )
}

fn relative_components(path: &Path) -> Result<Vec<OsString>, OwnerJournalError> {
    if path.as_os_str().is_empty() || path.is_absolute() {
        return Err(OwnerJournalError::InvalidPath);
    }
    path.components()
        .map(|component| match component {
            Component::Normal(value) => Ok(value.to_os_string()),
            Component::CurDir
            | Component::ParentDir
            | Component::RootDir
            | Component::Prefix(_) => Err(OwnerJournalError::InvalidPath),
        })
        .collect()
}

fn resolve_errno(error: rustix::io::Errno) -> OwnerJournalError {
    match error {
        rustix::io::Errno::LOOP
        | rustix::io::Errno::NOTDIR
        | rustix::io::Errno::XDEV => OwnerJournalError::InvalidPath,
        other => OwnerJournalError::Io(errno_to_io(other)),
    }
}

fn sync_parent(parent: BorrowedFd<'_>, _logical_parent: &Path) -> Result<(), OwnerJournalError> {
    #[cfg(test)]
    crate::durability::check_directory_sync_failure(_logical_parent)
        .map_err(OwnerJournalError::Durability)?;
    fsync(parent).map_err(|error| {
        OwnerJournalError::Durability(HostDurabilityError::Indeterminate(errno_to_io(error)))
    })
}

fn errno_to_io(error: rustix::io::Errno) -> io::Error {
    io::Error::from_raw_os_error(error.raw_os_error())
}


#[cfg(test)]
#[path = "capability_store_tests.rs"]
mod tests;
