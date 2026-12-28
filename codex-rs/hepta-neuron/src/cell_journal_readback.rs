//! Read-only access to a completely acknowledged Cell journal.

use std::fs::File;
use std::sync::Arc;

use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use super::CellJournalPartitionV1;
use super::CurrentGeneration;
use super::check_generation_current;
use super::check_journal_limits;
use super::guarded_header;
use super::replay_journal;
use crate::AnchorWitnessStore;
use crate::CellDecisionReceiptV1;
use crate::CellExecutionError;
use crate::CellGenerationCurrentV1;
use crate::CellGenerationOwnerBindingV1;
use crate::CellInferenceAdmissionV1;
use crate::CellKernelV1;
use crate::CellOwnerSnapshotV1;
use crate::CellScopeV1;
use crate::CellStateOwnerV1;
use crate::JournalAnchor;
use crate::SparseConfig;
use crate::cell_owner::CellPartitionOwnerV1;
use crate::journal_lock::LockedFile;

/// An immutable observation of the state at the original witness's head.
/// Neither the view nor returned data authorizes inference or mutation.
pub struct CellOwnerJournalReadbackV1<W: AnchorWitnessStore, K: CellKernelV1 = SparseConfig> {
    _file: LockedFile,
    owner: CellPartitionOwnerV1<K>,
    witness: W,
    head: JournalAnchor,
    current: CurrentGeneration,
}

impl<W: AnchorWitnessStore, K: CellKernelV1> CellOwnerJournalReadbackV1<W, K> {
    /// Open an existing regular file with an authenticated, independent witness
    /// supplied by its host. A shared lock excludes the journal writer. Empty
    /// journals and incomplete or unwitnessed tails require the original owner;
    /// this view never creates, repairs or advances anything.
    pub fn open(
        file: File,
        witness: W,
        specs: Vec<CellJournalPartitionV1<K>>,
        max_records: usize,
    ) -> Result<Self, CellExecutionError> {
        Self::open_inner(file, witness, specs, max_records, /*current*/ None)
    }

    /// Observe only the complete original ACK cut under the published owner.
    /// Shared-lock, no-repair and no-CAS behavior is identical to ordinary open.
    pub fn open_guarded(
        file: File,
        witness: W,
        specs: Vec<CellJournalPartitionV1<K>>,
        max_records: usize,
        binding: CellGenerationOwnerBindingV1,
        current: Arc<dyn CellGenerationCurrentV1>,
    ) -> Result<Self, CellExecutionError> {
        Self::open_inner(file, witness, specs, max_records, Some((current, binding)))
    }

    fn open_inner(
        file: File,
        witness: W,
        specs: Vec<CellJournalPartitionV1<K>>,
        max_records: usize,
        current: CurrentGeneration,
    ) -> Result<Self, CellExecutionError> {
        check_journal_limits(&specs, max_records)?;
        let header = guarded_header(&specs, max_records, &current)?;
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
            &super::profile::Profile::BASIC,
        )?;
        if !replayed.complete || replayed.head != Some(head) {
            return Err(if current.is_some() {
                CellExecutionError::AcknowledgedHistoryMissing
            } else {
                CellExecutionError::CommitUncertain
            });
        }
        let readback = Self {
            _file: file,
            owner: replayed.owner,
            witness,
            head,
            current,
        };
        readback.require_current()?;
        Ok(readback)
    }

    pub fn snapshot(
        &self,
        scope: &CellScopeV1,
    ) -> Result<CellOwnerSnapshotV1<K>, CellExecutionError> {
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
    ) -> Result<Option<CellInferenceAdmissionV1<K>>, CellExecutionError> {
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
        check_generation_current(&self.current)
    }
}
