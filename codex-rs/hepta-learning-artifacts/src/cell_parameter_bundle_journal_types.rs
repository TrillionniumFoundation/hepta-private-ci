//! Identity and host witness contract for the bundle-only durable journal.
//! These values carry no selection, source, state-mutation or effect authority.

use crate::ArtifactStorageError;
use crate::CellParameterBundleErrorV1;
use codex_hepta_types::Digest32;
use std::error::Error;
use std::fmt;

pub(crate) const MAX_RECORDS: usize = 4_096;
pub(crate) const MAX_FRAME_BYTES: usize = 32 * 1024;
pub(crate) const MAX_JOURNAL_BYTES: u64 = 64 * 1024 * 1024;
pub(crate) const HEADER_BYTES: usize = 72;

/// Original host storage identity, not a grant or an authenticated CURRENT.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct CellBundleJournalIdentityV1 {
    pub scope_digest: Digest32,
    pub storage_binding: Digest32,
}

impl CellBundleJournalIdentityV1 {
    pub(crate) fn validate(self) -> Result<(), CellBundleJournalErrorV1> {
        if self.scope_digest.is_zero() || self.storage_binding.is_zero() {
            return Err(CellBundleJournalErrorV1::Identity);
        }
        Ok(())
    }

    pub(crate) fn header(self, magic: &[u8; 8]) -> Vec<u8> {
        let mut bytes = magic.to_vec();
        bytes.extend_from_slice(self.scope_digest.as_array());
        bytes.extend_from_slice(self.storage_binding.as_array());
        bytes
    }
}

/// Exact append position. The independent host witness must retain its CURRENT.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct CellBundleJournalAnchorV1 {
    pub sequence: u64,
    pub frame_digest: Digest32,
    pub owner_head_digest: Digest32,
}

impl CellBundleJournalAnchorV1 {
    pub(crate) fn validate(self, previous: Option<Self>) -> Result<(), CellBundleJournalErrorV1> {
        if self.sequence != previous.map_or(1, |p| p.sequence.saturating_add(1))
            || self.sequence > MAX_RECORDS as u64
            || self.frame_digest.is_zero()
            || self.owner_head_digest.is_zero()
        {
            return Err(CellBundleJournalErrorV1::Corrupt);
        }
        Ok(())
    }

    pub(crate) fn bytes(self) -> Vec<u8> {
        let mut bytes = self.sequence.to_be_bytes().to_vec();
        bytes.extend_from_slice(self.frame_digest.as_array());
        bytes.extend_from_slice(self.owner_head_digest.as_array());
        bytes
    }
}

/// Host-owned independent durable witness. Implementations must bind the exact
/// identity, serialize CAS, durably retain a successful successor and fail closed
/// on uncertainty. Supplying this trait is a host trust decision; public digests
/// do not create that capability. No implementation may silently reset history.
pub trait CellBundleJournalWitnessV1 {
    fn identity(&self) -> CellBundleJournalIdentityV1;
    fn current(&self) -> Result<Option<CellBundleJournalAnchorV1>, CellBundleJournalErrorV1>;
    fn compare_and_swap(
        &mut self,
        expected: Option<CellBundleJournalAnchorV1>,
        next: CellBundleJournalAnchorV1,
    ) -> Result<(), CellBundleJournalErrorV1>;
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum CellBundleJournalErrorV1 {
    Identity,
    Capacity,
    Corrupt,
    WitnessConflict,
    AcknowledgedHistoryMissing,
    RecoveryRequired,
    Owner(CellParameterBundleErrorV1),
    Storage(ArtifactStorageError),
    /// Bytes or witness may already be durable. Reopen/readback, never retry
    /// another operation or report rollback from this error alone.
    CommitUncertain(Box<CellBundleJournalErrorV1>),
}

impl fmt::Display for CellBundleJournalErrorV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}
impl Error for CellBundleJournalErrorV1 {
    fn source(&self) -> Option<&(dyn Error + 'static)> {
        match self {
            Self::Owner(error) => Some(error),
            Self::Storage(error) => Some(error),
            Self::CommitUncertain(error) => Some(error.as_ref()),
            Self::Identity
            | Self::Capacity
            | Self::Corrupt
            | Self::WitnessConflict
            | Self::AcknowledgedHistoryMissing
            | Self::RecoveryRequired => None,
        }
    }
}
impl From<CellParameterBundleErrorV1> for CellBundleJournalErrorV1 {
    fn from(error: CellParameterBundleErrorV1) -> Self {
        Self::Owner(error)
    }
}
impl From<ArtifactStorageError> for CellBundleJournalErrorV1 {
    fn from(error: ArtifactStorageError) -> Self {
        Self::Storage(error)
    }
}
impl From<std::io::Error> for CellBundleJournalErrorV1 {
    fn from(error: std::io::Error) -> Self {
        Self::Storage(error.into())
    }
}

pub(crate) fn check_limit(max_records: usize) -> Result<(), CellBundleJournalErrorV1> {
    if !(1..=MAX_RECORDS).contains(&max_records) {
        return Err(CellBundleJournalErrorV1::Capacity);
    }
    Ok(())
}
