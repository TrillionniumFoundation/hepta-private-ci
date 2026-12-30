//! Test-only borrowing of the existing population owner; no new file handle.

use super::*;

impl<W: AnchorWitnessStore, K: CellKernelV1> CellPopulationRunV1<W, K> {
    pub(crate) fn journal_for_split_tests(&mut self) -> &mut CellOwnerJournalV1<W, K> {
        &mut self.journal
    }
}
