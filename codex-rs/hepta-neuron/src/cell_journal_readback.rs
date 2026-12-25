//! Read-only access to a completely acknowledged Cell journal.

use std::fs::File;

use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use super::CellJournalPartitionV1;
use super::check_journal_limits;
use super::header;
use super::replay_journal;
use crate::AnchorWitnessStore;
use crate::CellDecisionReceiptV1;
use crate::CellExecutionError;
use crate::CellInferenceAdmissionV1;
use crate::CellOwnerSnapshotV1;
use crate::CellScopeV1;
use crate::CellStateOwnerV1;
use crate::JournalAnchor;
use crate::cell_owner::CellPartitionOwnerV1;
use crate::journal_lock::LockedFile;

/// An immutable observation of the state at the original witness's head.
/// Neither the view nor returned data authorizes inference or mutation.
pub struct CellOwnerJournalReadbackV1<W: AnchorWitnessStore> {
    _file: LockedFile,
    owner: CellPartitionOwnerV1,
    witness: W,
    head: JournalAnchor,
}

impl<W: AnchorWitnessStore> CellOwnerJournalReadbackV1<W> {
    /// Open an existing regular file with an authenticated, independent witness
    /// supplied by its host. A shared lock excludes the journal writer. Empty
    /// journals and incomplete or unwitnessed tails require the original owner;
    /// this view never creates, repairs or advances anything.
    pub fn open(
        file: File,
        witness: W,
        specs: Vec<CellJournalPartitionV1>,
        max_records: usize,
    ) -> Result<Self, CellExecutionError> {
        check_journal_limits(&specs, max_records)?;
        let header = header(&specs)?;
        let mut file =
            LockedFile::acquire_shared(file).map_err(|_| CellExecutionError::OwnerUnavailable)?;
        let head = witness
            .current()
            .map_err(|_| CellExecutionError::OwnerUnavailable)?
            .ok_or(CellExecutionError::AcknowledgedHistoryMissing)?;
        // This V1 view accepts CJ03 only. Mixed CJ04 requires its complete owner
        // and exact heterogeneous table; it must not silently expose a subset.
        let replayed = replay_journal(
            &mut file,
            &header,
            &specs,
            &[],
            max_records,
            Some(head),
            /*split_descriptor*/ None,
        )?;
        if !replayed.complete || replayed.head != Some(head) {
            return Err(CellExecutionError::CommitUncertain);
        }
        let readback = Self {
            _file: file,
            owner: replayed.owner,
            witness,
            head,
        };
        readback.require_current()?;
        Ok(readback)
    }

    pub fn snapshot(&self, scope: &CellScopeV1) -> Result<CellOwnerSnapshotV1, CellExecutionError> {
        let snapshot = self.owner.snapshot(scope)?;
        self.require_current()?;
        Ok(snapshot)
    }

    pub fn lookup(
        &self,
        scope: &CellScopeV1,
        operation_id: &StableId,
        semantic_request_digest: Digest32,
    ) -> Result<Option<CellDecisionReceiptV1>, CellExecutionError> {
        let receipt = self
            .owner
            .lookup(scope, operation_id, semantic_request_digest)?;
        self.require_current()?;
        Ok(receipt)
    }

    pub fn pending_inference(
        &self,
        scope: &CellScopeV1,
    ) -> Result<Option<CellInferenceAdmissionV1>, CellExecutionError> {
        let pending = self.owner.pending_inference(scope)?;
        self.require_current()?;
        Ok(pending)
    }

    fn require_current(&self) -> Result<(), CellExecutionError> {
        if self
            .witness
            .current()
            .map_err(|_| CellExecutionError::OwnerUnavailable)?
            != Some(self.head)
        {
            return Err(CellExecutionError::CommitUncertain);
        }
        Ok(())
    }
}
