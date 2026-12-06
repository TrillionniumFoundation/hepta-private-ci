//! Explicit directory-capability adapter for the owner request journal.
//!
//! Initial private-root provisioning retains its existing trusted-ancestor
//! contract. After that bootstrap, Linux operations retain the opened root and
//! resolve children with openat2(BENEATH | NO_SYMLINKS | NO_MAGICLINKS).
//! File verification and synchronization share an opened file; namespace sync
//! uses the retained containing directory descriptor, not a reopened pathname.
//!
//! This adapter does not replace the current FsOwnerDurableStoreV1 default.
//! The profile reports the platform mechanism, not physical power-loss tests
//! or runtime kernel availability. Other Unix targets retain the original
//! openat/NOFOLLOW fallback and its explicitly unqualified profile.

#[cfg(not(unix))]
use std::fmt;
#[cfg(not(unix))]
use std::path::Path;

#[cfg(not(unix))]
use super::transaction::FsOwnerDurableStoreV1 as LexicalFsOwnerDurableStoreV1;
use super::transaction::OwnerDurableStoreV1;
use super::transaction::OwnerJournalError;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum OwnerCapabilityStoreProfileV1 {
    LinuxOpenat2,
    UnixOpenatNoFollowUnqualified,
    Unsupported,
}

impl OwnerCapabilityStoreProfileV1 {
    #[must_use]
    pub const fn production_qualified(self) -> bool {
        matches!(self, Self::LinuxOpenat2)
    }
}

#[must_use]
pub const fn owner_capability_store_profile_v1() -> OwnerCapabilityStoreProfileV1 {
    #[cfg(target_os = "linux")]
    {
        OwnerCapabilityStoreProfileV1::LinuxOpenat2
    }
    #[cfg(all(unix, not(target_os = "linux")))]
    {
        OwnerCapabilityStoreProfileV1::UnixOpenatNoFollowUnqualified
    }
    #[cfg(not(unix))]
    {
        OwnerCapabilityStoreProfileV1::Unsupported
    }
}

#[cfg(unix)]
#[path = "capability_store_unix.rs"]
mod unix;

#[cfg(unix)]
pub use unix::CapabilityOwnerDurableStoreV1;

#[cfg(not(unix))]
pub struct CapabilityOwnerDurableStoreV1 {
    inner: LexicalFsOwnerDurableStoreV1,
}

#[cfg(not(unix))]
impl fmt::Debug for CapabilityOwnerDurableStoreV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter
            .debug_struct("CapabilityOwnerDurableStoreV1")
            .field("inner", &self.inner)
            .field("profile", &self.profile())
            .finish()
    }
}

#[cfg(not(unix))]
impl CapabilityOwnerDurableStoreV1 {
    pub fn open(root: impl AsRef<Path>) -> Result<Self, OwnerJournalError> {
        Ok(Self {
            inner: LexicalFsOwnerDurableStoreV1::open(root)?,
        })
    }

    #[must_use]
    pub const fn profile(&self) -> OwnerCapabilityStoreProfileV1 {
        owner_capability_store_profile_v1()
    }
}

#[cfg(not(unix))]
impl OwnerDurableStoreV1 for CapabilityOwnerDurableStoreV1 {
    fn root(&self) -> &Path {
        self.inner.root()
    }

    fn ensure_directory(&self, relative: &Path) -> Result<(), OwnerJournalError> {
        self.inner.ensure_directory(relative)
    }

    fn write_new(&self, relative: &Path, bytes: &[u8]) -> Result<(), OwnerJournalError> {
        self.inner.write_new(relative, bytes)
    }

    fn sync_exact(&self, relative: &Path, expected: &[u8]) -> Result<(), OwnerJournalError> {
        self.inner.sync_exact(relative, expected)
    }

    fn read_optional(
        &self,
        relative: &Path,
        maximum_bytes: usize,
    ) -> Result<Option<Vec<u8>>, OwnerJournalError> {
        self.inner.read_optional(relative, maximum_bytes)
    }
}
