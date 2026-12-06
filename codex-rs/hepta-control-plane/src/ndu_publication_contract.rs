//! Local, unsigned Control publication observation contracts.
//!
//! These data and error types do not open a journal, validate an original
//! owner, grant authority, or perform a physical Cell Split.

use codex_hepta_types::Digest32;
use codex_hepta_types::NduSnapshotRefV1;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum NduPublicationErrorV1 {
    Invalid,
    Stale,
    /// A durable route Prepare exists but physical runtime effect/Commit is
    /// not conclusively resolved. Never replay or bootstrap a fresh owner.
    Indeterminate,
    UnsafePath,
    Unsupported,
    WriterUnavailable,
    Corrupt,
    Capacity,
    Poisoned,
    Io(std::io::ErrorKind),
}
impl From<std::io::Error> for NduPublicationErrorV1 {
    fn from(error: std::io::Error) -> Self {
        Self::Io(error.kind())
    }
}
impl std::fmt::Display for NduPublicationErrorV1 {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        write!(f, "{self:?}")
    }
}
impl std::error::Error for NduPublicationErrorV1 {}

/// Bounded, original-inode, read-only Control WAL observation for an independent
/// Observer. All fields are LOCAL and UNSIGNED; even an exact frontier is not a
/// Final-use token, original CNS runtime receipt, rollback witness, or license
/// to perform a physical Cell Split.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct NduPublicationLocalFrontierV1 {
    pub snapshot: NduSnapshotRefV1,
    pub checkpoint: Digest32,
    pub sequence: u64,
    pub head: Digest32,
    pub wal_bytes: u64,
    pub wal_device: u64,
    pub wal_inode: u64,
    pub marker_device: u64,
    pub marker_inode: u64,
    pub original_cns_receipt_binding: Option<Digest32>,
}

/// Local, unsigned observation of the original Control WAL's last durable
/// Begin. This is useful to an independently controlled recovery Observer,
/// but it is NOT an original CNS effect receipt, a signature, a Final-use
/// grant, evidence that cutover succeeded, or authority to append Commit.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct NduPublicationPendingBeginV1 {
    pub predecessor_semantic_digest: Digest32,
    pub previous_checkpoint: Digest32,
    pub successor_semantic_digest: Digest32,
    pub migrated_checkpoint: Digest32,
    pub sequence: u64,
    pub head: Digest32,
    pub wal_bytes: u64,
    pub wal_device: u64,
    pub wal_inode: u64,
    pub marker_device: u64,
    pub marker_inode: u64,
}

