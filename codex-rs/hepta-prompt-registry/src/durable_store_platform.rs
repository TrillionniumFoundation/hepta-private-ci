//! Storage I/O for the existing path owner and an explicit opaque Windows owner.
//!
//! The ordinary path factory retains its current platform implementation.
//! Only a genuine PrivateStoreDirectory can select the explicit owner branch.

use super::Access;
use super::DurableRegistryError;
use std::fs::File;
#[cfg(not(windows))]
pub(super) use std::fs::File as Directory;
use std::path::Path;

#[cfg(windows)]
use std::io;
#[cfg(windows)]
use std::io::Read;
#[cfg(windows)]
use std::io::Seek;
#[cfg(windows)]
use std::io::SeekFrom;
#[cfg(windows)]
use std::io::Write;

#[cfg(windows)]
pub(super) enum Directory {
    Path(File),
    Explicit(codex_hepta_contracts::windows_private_owner::OwnerLock),
}

pub(super) struct LockedDirectory {
    pub(super) root: Directory,
    pub(super) initialized: bool,
    pub(super) lock: Option<File>,
}

pub(super) fn lock_directory(path: &Path) -> Result<LockedDirectory, DurableRegistryError> {
    let root = super::prepare_directory(path)?;
    #[cfg(not(windows))]
    let initialized = super::entry_exists(&root, "registry.lock")?;
    #[cfg(windows)]
    let initialized = super::windows::entry_exists(&root, "registry.lock")?;
    #[cfg(not(windows))]
    let lock = super::open_private(&root, "registry.lock", Access::Create)?;
    #[cfg(windows)]
    let lock = super::windows::open_private(&root, "registry.lock", Access::Create)?;
    lock.try_lock()
        .map_err(|_| DurableRegistryError::StateLocked)?;
    #[cfg(windows)]
    let root = Directory::Path(root);
    Ok(LockedDirectory {
        root,
        initialized,
        lock: Some(lock),
    })
}

#[cfg(windows)]
impl LockedDirectory {
    pub(super) fn from_windows(
        input: codex_hepta_contracts::windows_private_owner::PrivateStoreDirectory,
    ) -> Result<Self, DurableRegistryError> {
        use codex_hepta_contracts::windows_private_owner::OwnerLockError;
        use codex_hepta_contracts::windows_private_owner::OwnerLockOrigin;
        let root = input
            .lock_original_marker("registry.lock")
            .map_err(|error| match error {
                OwnerLockError::StateLocked => DurableRegistryError::StateLocked,
                OwnerLockError::Rejected(_) => DurableRegistryError::UnsafeStateDirectory,
            })?;
        let initialized = root.origin() == &OwnerLockOrigin::Existing;
        Ok(Self {
            root: Directory::Explicit(root),
            initialized,
            lock: None,
        })
    }
}

#[cfg(windows)]
pub(super) enum StoreFile<'owner> {
    Path(File),
    Explicit(codex_hepta_contracts::windows_private_owner::OriginalStoreFile<'owner>),
}

#[cfg(windows)]
impl StoreFile<'_> {
    pub(super) fn metadata(&self) -> io::Result<std::fs::Metadata> {
        match self {
            Self::Path(file) => file.metadata(),
            Self::Explicit(file) => file.metadata(),
        }
    }
    pub(super) fn set_len(&self, size: u64) -> io::Result<()> {
        match self {
            Self::Path(file) => file.set_len(size),
            Self::Explicit(file) => file.set_len(size),
        }
    }

    pub(super) fn sync_all(&self) -> io::Result<()> {
        match self {
            Self::Path(file) => file.sync_all(),
            Self::Explicit(file) => file.sync_all(),
        }
    }
}

#[cfg(windows)]
impl Read for StoreFile<'_> {
    fn read(&mut self, bytes: &mut [u8]) -> io::Result<usize> {
        match self {
            Self::Path(file) => file.read(bytes),
            Self::Explicit(file) => file.read(bytes),
        }
    }
}

#[cfg(windows)]
impl Write for StoreFile<'_> {
    fn write(&mut self, bytes: &[u8]) -> io::Result<usize> {
        match self {
            Self::Path(file) => file.write(bytes),
            Self::Explicit(file) => file.write(bytes),
        }
    }

    fn flush(&mut self) -> io::Result<()> {
        match self {
            Self::Path(file) => file.flush(),
            Self::Explicit(file) => file.flush(),
        }
    }
}

#[cfg(windows)]
impl Seek for StoreFile<'_> {
    fn seek(&mut self, position: SeekFrom) -> io::Result<u64> {
        match self {
            Self::Path(file) => file.seek(position),
            Self::Explicit(file) => file.seek(position),
        }
    }
}

#[cfg(windows)]
pub(super) fn open_private<'owner>(
    directory: &'owner Directory,
    name: &str,
    access: Access,
) -> Result<StoreFile<'owner>, DurableRegistryError> {
    use codex_hepta_contracts::windows_private_owner::OriginalFileAccess;
    let owner = match directory {
        Directory::Path(root) => {
            return super::windows::open_private(root, name, access).map(StoreFile::Path);
        }
        Directory::Explicit(owner) => owner,
    };
    let access = match access {
        Access::Read => OriginalFileAccess::Read,
        Access::Create if name == "registry.next" => OriginalFileAccess::Stage,
        Access::Create => OriginalFileAccess::Create,
    };
    owner
        .open_original_file(name, /*maximum*/ 64 * 1024 * 1024, access)
        .map(StoreFile::Explicit)
        .map_err(|_| DurableRegistryError::Unavailable)
}

#[cfg(windows)]
pub(super) fn entry_exists(
    directory: &Directory,
    name: &str,
) -> Result<bool, DurableRegistryError> {
    match directory {
        Directory::Path(root) => super::windows::entry_exists(root, name),
        Directory::Explicit(owner) => owner
            .entry_exists(name)
            .map_err(|_| DurableRegistryError::Unavailable),
    }
}

pub(super) fn sync_directory(directory: &Directory) -> Result<(), DurableRegistryError> {
    #[cfg(not(windows))]
    {
        directory.sync_all().map_err(super::map_precommit_io)
    }
    #[cfg(windows)]
    {
        match directory {
            Directory::Path(root) => root.sync_all().map_err(super::map_precommit_io),
            Directory::Explicit(owner) => owner.sync_all().map_err(|error| match error {
                codex_hepta_contracts::windows_private_owner::ValidationError::Os(error) => {
                    super::map_precommit_io(error)
                }
                _ => DurableRegistryError::UnsafeStateDirectory,
            }),
        }
    }
}

#[cfg(windows)]
pub(super) fn replace_state(
    directory: &Directory,
    stage: &StoreFile<'_>,
) -> Result<(), DurableRegistryError> {
    match (directory, stage) {
        (Directory::Path(root), StoreFile::Path(_)) => super::windows::replace_state(root),
        (Directory::Explicit(_), StoreFile::Explicit(stage)) => stage
            .replace_synced("registry.json")
            .map_err(|error| match error {
                codex_hepta_contracts::windows_private_owner::StageReplaceError::Indeterminate(_) => {
                    DurableRegistryError::IndeterminateDurability
                }
                codex_hepta_contracts::windows_private_owner::StageReplaceError::BeforePublication(_) => {
                    DurableRegistryError::Unavailable
                }
            }),
        _ => Err(DurableRegistryError::UnsafeStateDirectory),
    }
}

#[cfg(windows)]
impl super::DurablePromptRegistry {
    /// Open the existing V3 extent store from a held private namespace.
    /// Current schema, configuration and digest checks precede tail recovery
    /// or migration writes. The existing path factory remains available.
    pub fn open_windows_private(
        directory: codex_hepta_contracts::windows_private_owner::PrivateStoreDirectory,
        maximum_records: usize,
    ) -> Result<Self, DurableRegistryError> {
        let (mut store, stored) =
            super::Store::open_locked(LockedDirectory::from_windows(directory)?, maximum_records)?;
        let registry = match stored {
            Some(super::StoredAny::V2(stored)) => super::restore_v2(stored, maximum_records)?,
            Some(super::StoredAny::V1(stored)) => super::migrate_v1(stored, maximum_records)?,
            None => {
                super::PromptRegistry::new(maximum_records).map_err(DurableRegistryError::Core)?
            }
        };
        if store.payloads.is_initialized() {
            store.payloads.discard_unselected_tail(&store.root)?;
        } else {
            store.persist(&registry)?;
        }
        Ok(Self {
            registry,
            store,
            poisoned: false,
        })
    }
}

#[cfg(all(test, windows))]
#[path = "durable_windows_tests.rs"]
mod tests;
