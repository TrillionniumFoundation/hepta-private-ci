//! Full-byte revalidation is restricted to the immutable primitive clock floor.
//! The generic API retains every historical Deserialize and Eq check.
use super::E;
use super::File;
use super::FileAuthorityFrontierStoreV1;

pub(super) enum HistoryRevalidation {
    FullRecords,
    ClockBytes,
}

impl FileAuthorityFrontierStoreV1<u64> {
    /// Create a clock floor with a private copy of all acknowledged file bytes.
    ///
    /// Every check still reads the entire original file, checks original owner,
    /// identity, mode, links and length before/after, and rejects in-place damage.
    /// The unchanged file format remains readable by the generic constructor.
    /// Only u64 qualifies: generic F can have mutable Clone or stateful Deserialize.
    ///
    /// Retained logical history is bounded by the original 16 MiB file limit.
    /// Vec capacity, allocator overhead and the transient complete read can add
    /// memory; this is not a process RSS cap. Total history scanning remains
    /// quadratic across growing histories. No clock or durability bound changes.
    pub fn create_clock(directory: File, owner_id: String, initial: u64) -> Result<Self, E> {
        Self::create_revalidated(
            directory,
            owner_id,
            initial,
            HistoryRevalidation::ClockBytes,
        )
    }

    /// Open an existing clock floor and verify every frame before caching it.
    ///
    /// The cache comes from the same bytes that were fully parsed. Both original
    /// sync acknowledgments still precede opening success. Absence, incomplete
    /// history and uncertain persistence retain the original refusal behavior.
    pub fn open_clock(directory: File, owner_id: String) -> Result<Self, E> {
        Self::open_revalidated(directory, owner_id, HistoryRevalidation::ClockBytes)
    }
}
