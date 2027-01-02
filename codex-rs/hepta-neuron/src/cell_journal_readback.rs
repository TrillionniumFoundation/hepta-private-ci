//! Read-only access to a completely acknowledged Cell journal.

use std::fs::File;
use std::sync::Arc;

use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use super::CellJournalPartitionV1;
use super::check_guarded_partition;
use super::check_journal_limits;
use super::genesis;
use super::guarded_header;
use super::header;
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
use crate::CellTemporalSplitReceiptV1;
use crate::JournalAnchor;
use crate::SparseConfig;
use crate::TemporalTraceConfigV2;
use crate::cell_owner::CellPartitionOwnerV1;
use crate::journal_lock::LockedFile;

/// An immutable observation of the state at the original witness's head.
/// Neither the view nor returned data authorizes inference or mutation.
/// Replay uses the original typed kernel and defaults to the legacy Sparse
/// implementation. Ordinary open requires CJ03; split-genesis journals require
/// the explicit source-bound reopen operation.
pub struct CellOwnerJournalReadbackV1<W: AnchorWitnessStore, K: CellKernelV1 = SparseConfig> {
    _file: LockedFile,
    owner: CellPartitionOwnerV1<K>,
    witness: W,
    head: JournalAnchor,
    genesis_receipt: Option<genesis::GenesisReceipt>,
    current: Option<(
        Arc<dyn CellGenerationCurrentV1>,
        CellGenerationOwnerBindingV1,
    )>,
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

    /// Read an exactly acknowledged guarded journal while retaining the
    /// current shared lock and fresh independent witness check on every read.
    pub fn open_guarded(
        file: File,
        witness: W,
        specs: Vec<CellJournalPartitionV1<K>>,
        max_records: usize,
        binding: CellGenerationOwnerBindingV1,
        current: Arc<dyn CellGenerationCurrentV1>,
    ) -> Result<Self, CellExecutionError> {
        check_guarded_partition(&specs, &binding)?;
        current
            .check_current(&binding)
            .map_err(|_| CellExecutionError::OwnerUnavailable)?;
        Self::open_inner(file, witness, specs, max_records, Some((current, binding)))
    }

    fn open_inner(
        file: File,
        witness: W,
        specs: Vec<CellJournalPartitionV1<K>>,
        max_records: usize,
        current: Option<(
            Arc<dyn CellGenerationCurrentV1>,
            CellGenerationOwnerBindingV1,
        )>,
    ) -> Result<Self, CellExecutionError> {
        check_journal_limits(&specs, max_records)?;
        let header = if let Some((guard, binding)) = &current {
            guard
                .check_current(binding)
                .map_err(|_| CellExecutionError::OwnerUnavailable)?;
            guarded_header(&specs, max_records, binding)?
        } else {
            header(&specs)?
        };
        let file =
            LockedFile::acquire_shared(file).map_err(|_| CellExecutionError::OwnerUnavailable)?;
        Self::from_locked_with_current(
            file,
            witness,
            specs,
            header,
            max_records,
            /*genesis*/ None,
            current,
        )
    }

    fn from_locked(
        file: LockedFile,
        witness: W,
        specs: Vec<CellJournalPartitionV1<K>>,
        header: Vec<u8>,
        max_records: usize,
        genesis: Option<genesis::JournalGenesis<K>>,
    ) -> Result<Self, CellExecutionError> {
        Self::from_locked_with_current(
            file,
            witness,
            specs,
            header,
            max_records,
            genesis,
            /*current*/ None,
        )
    }

    fn from_locked_with_current(
        mut file: LockedFile,
        witness: W,
        specs: Vec<CellJournalPartitionV1<K>>,
        header: Vec<u8>,
        max_records: usize,
        genesis: Option<genesis::JournalGenesis<K>>,
        current: Option<(
            Arc<dyn CellGenerationCurrentV1>,
            CellGenerationOwnerBindingV1,
        )>,
    ) -> Result<Self, CellExecutionError> {
        if genesis.is_some() && current.is_some() {
            return Err(CellExecutionError::ScopeMismatch);
        }
        let head = witness
            .current()
            .map_err(|_| CellExecutionError::OwnerUnavailable)?
            .ok_or(CellExecutionError::AcknowledgedHistoryMissing)?;
        let replayed = replay_journal(
            &mut file,
            &header,
            &specs,
            max_records,
            Some(head),
            genesis.as_ref(),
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
            genesis_receipt: genesis.map(|bootstrap| bootstrap.receipt),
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
        if let Some((current, binding)) = &self.current {
            current
                .check_current(binding)
                .map_err(|_| CellExecutionError::OwnerUnavailable)?;
        }
        Ok(())
    }
}

impl<W: AnchorWitnessStore> CellOwnerJournalReadbackV1<W, TemporalTraceConfigV2> {
    /// Observe a complete witnessed split journal through a shared lock.
    /// The host supplies authenticated original source/target definitions and
    /// the retained genesis identity. No caller-provided checkpoint is accepted.
    /// Missing or unwitnessed bytes require the original writer's recovery.
    pub fn reopen_with_split_genesis(
        file: File,
        witness: W,
        source: CellJournalPartitionV1<TemporalTraceConfigV2>,
        targets: Vec<CellJournalPartitionV1<TemporalTraceConfigV2>>,
        identity: Digest32,
        max_records: usize,
    ) -> Result<Self, CellExecutionError> {
        check_journal_limits(&targets, max_records)?;
        let mut file =
            LockedFile::acquire_shared(file).map_err(|_| CellExecutionError::OwnerUnavailable)?;
        if witness
            .current()
            .map_err(|_| CellExecutionError::OwnerUnavailable)?
            .is_none()
        {
            return Err(CellExecutionError::AcknowledgedHistoryMissing);
        }
        let retained = genesis::read_retained_genesis(
            &mut file,
            &witness,
            source,
            targets,
            identity,
            max_records,
        )?;
        let bootstrap = genesis::JournalGenesis::validated(&retained)?;
        let header = genesis::header(&retained.targets, identity)?;
        Self::from_locked(
            file,
            witness,
            retained.targets,
            header,
            max_records,
            Some(bootstrap),
        )
    }

    /// Return the original genesis frame observation while checking the current
    /// independent witness. This is not a new migration or activation receipt.
    pub fn split_genesis_receipt(&self) -> Result<CellTemporalSplitReceiptV1, CellExecutionError> {
        self.require_current()?;
        self.genesis_receipt
            .as_ref()
            .and_then(|receipt| match receipt {
                genesis::GenesisReceipt::Temporal(receipt) => Some(receipt.clone()),
                genesis::GenesisReceipt::Phase(_)
                | genesis::GenesisReceipt::Forecast(_)
                | genesis::GenesisReceipt::Pair(_) => None,
            })
            .ok_or(CellExecutionError::OperationConflict)
    }
}
