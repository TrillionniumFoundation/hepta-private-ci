//! Storage I/O for the existing path owner and an explicit opaque Windows owner.
//!
//! The ordinary path factory retains its current platform implementation.
//! Only a genuine PrivateStoreDirectory can select the explicit owner branch.

use super::Access;
use super::FinalUseError;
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
    Explicit(crate::windows_private_owner::OwnerLock),
}

pub(super) struct LockedDirectory {
    pub(super) root: Directory,
    pub(super) initialized: bool,
    pub(super) lock: Option<File>,
}

pub(super) fn lock_directory(path: &Path) -> Result<LockedDirectory, FinalUseError> {
    let root = super::prepare_directory(path)?;
    #[cfg(not(windows))]
    let initialized = super::entry_exists(&root, "authority.lock")?;
    #[cfg(windows)]
    let initialized = super::windows::entry_exists(&root, "authority.lock")?;
    #[cfg(not(windows))]
    let lock = super::open_private(&root, "authority.lock", Access::Create)?;
    #[cfg(windows)]
    let lock = super::windows::open_private(&root, "authority.lock", Access::Create)?;
    lock.try_lock().map_err(|_| FinalUseError::StateLocked)?;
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
        input: crate::windows_private_owner::PrivateStoreDirectory,
    ) -> Result<Self, FinalUseError> {
        use crate::windows_private_owner::OwnerLockError;
        use crate::windows_private_owner::OwnerLockOrigin;
        let root = input
            .lock_original_marker("authority.lock")
            .map_err(|error| match error {
                OwnerLockError::StateLocked => FinalUseError::StateLocked,
                OwnerLockError::Rejected(_) => FinalUseError::UnsafeStateDirectory,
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
    Explicit(crate::windows_private_owner::OriginalStoreFile<'owner>),
}

#[cfg(windows)]
impl StoreFile<'_> {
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
) -> Result<StoreFile<'owner>, FinalUseError> {
    use crate::windows_private_owner::OriginalFileAccess;
    let owner = match directory {
        Directory::Path(root) => {
            return super::windows::open_private(root, name, access).map(StoreFile::Path);
        }
        Directory::Explicit(owner) => owner,
    };
    let access = match access {
        Access::Read => OriginalFileAccess::Read,
        Access::Write => OriginalFileAccess::Write,
        Access::Create => OriginalFileAccess::Stage,
    };
    owner
        .open_original_file(name, /*maximum*/ 64 * 1024 * 1024, access)
        .map(StoreFile::Explicit)
        .map_err(|_| FinalUseError::Unavailable)
}

#[cfg(windows)]
pub(super) fn entry_exists(directory: &Directory, name: &str) -> Result<bool, FinalUseError> {
    match directory {
        Directory::Path(root) => super::windows::entry_exists(root, name),
        Directory::Explicit(owner) => owner
            .entry_exists(name)
            .map_err(|_| FinalUseError::Unavailable),
    }
}

#[cfg(windows)]
impl super::Store {
    /// Revalidate the same explicit owner, including its sticky refusal state.
    /// False selects the unchanged ordinary path branch; it grants no authority.
    pub(in crate::final_use) fn revalidate_explicit_windows_owner(
        &self,
    ) -> Result<bool, FinalUseError> {
        match &self.root {
            Directory::Path(_) => Ok(false),
            Directory::Explicit(owner) => {
                owner
                    .revalidate_shared()
                    .map_err(|_| FinalUseError::Unavailable)?;
                Ok(true)
            }
        }
    }
}

pub(super) fn sync_directory(directory: &Directory) -> Result<(), FinalUseError> {
    #[cfg(not(windows))]
    {
        directory.sync_all().map_err(|_| FinalUseError::Unavailable)
    }
    #[cfg(windows)]
    {
        match directory {
            Directory::Path(root) => root.sync_all().map_err(|_| FinalUseError::Unavailable),
            Directory::Explicit(owner) => owner.sync_all().map_err(|_| FinalUseError::Unavailable),
        }
    }
}

#[cfg(windows)]
pub(super) fn replace_state(
    directory: &Directory,
    stage: &StoreFile<'_>,
) -> Result<(), FinalUseError> {
    match (directory, stage) {
        (Directory::Path(root), StoreFile::Path(_)) => super::windows::replace_state(root),
        (Directory::Explicit(_), StoreFile::Explicit(stage)) => stage
            .replace_synced("authority.json")
            .map_err(|_| FinalUseError::Unavailable),
        _ => Err(FinalUseError::UnsafeStateDirectory),
    }
}

#[cfg(windows)]
pub(super) fn replace_claims(
    directory: &Directory,
    stage: &StoreFile<'_>,
) -> Result<(), FinalUseError> {
    match (directory, stage) {
        (Directory::Path(root), StoreFile::Path(_)) => super::windows::replace_claims(root),
        (Directory::Explicit(_), StoreFile::Explicit(stage)) => stage
            .replace_synced("authority.claims")
            .map_err(|_| FinalUseError::Unavailable),
        _ => Err(FinalUseError::UnsafeStateDirectory),
    }
}

#[cfg(windows)]
pub(super) fn validate_windows_prewrite(
    state: &super::State,
    initial: &super::FinalUseRevocations,
    signer_id: &str,
    profile: super::FinalUseAuthenticationProfile,
    frontier: Option<&dyn crate::AuthorityFrontierStore<super::super::FinalUseFrontier>>,
) -> Result<(), FinalUseError> {
    // The existing path constructor keeps its original validation order.
    // Only the explicit capability constructor supplies this independent frontier.
    let Some(frontier) = frontier else {
        return Ok(());
    };
    if &state.head != initial {
        return Err(FinalUseError::InvalidTrust);
    }
    let trusted = frontier
        .load(signer_id)
        .map_err(super::super::map_trust_error)?;
    if trusted != super::super::frontier_for_state_with_profile(state, profile) {
        return Err(FinalUseError::AntiRollbackViolation);
    }
    Ok(())
}
