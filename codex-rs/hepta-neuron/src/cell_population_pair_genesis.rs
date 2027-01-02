//! Pair shadow children feed the original population step and recovery path.
//! Genesis preserves one shared past; it is not a new action or budget receipt.

use super::*;
use crate::CellPhasePairCloneGenesisV1;
use crate::CellPhasePairCloneReceiptV1;
use crate::phase_pair_program::exact_clone::Kernel;

fn versions(
    specs: &[CellJournalPartitionV1<Kernel>],
) -> Result<Vec<(StableId, Digest32)>, CellExecutionError> {
    if specs.len() != 2 {
        return Err(CellExecutionError::CapacityExceeded);
    }
    specs
        .iter()
        .map(|spec| {
            Ok((
                spec.scope.cell_id.clone(),
                spec.definition.semantic_digest()?,
            ))
        })
        .collect()
}

impl<W: AnchorWitnessStore> CellPopulationRunV1<W, Kernel> {
    /// Freeze exactly two compatible children from this run's live, witnessed
    /// parent. The original journal validates the source operation, complete
    /// targets and inherited joint/Program state. The parent stays writable.
    pub fn prepare_phase_pair_clone_genesis(
        &self,
        scope: &CellScopeV1,
        source_operation: &StableId,
        source_request_digest: Digest32,
        clone_operation: StableId,
        targets: Vec<CellJournalPartitionV1<Kernel>>,
    ) -> Result<CellPhasePairCloneGenesisV1, CellExecutionError> {
        self.partition_index(scope)?;
        self.journal.prepare_phase_pair_clone_genesis(
            scope,
            source_operation,
            source_request_digest,
            clone_operation,
            targets,
        )
    }

    /// Install the original source-owned genesis and complete frozen child table.
    /// Later child steps use this same run's existing admission/commit machinery.
    /// Inherited checkpoints do not fabricate a child decision receipt.
    pub fn open_with_phase_pair_clone_genesis(
        file: File,
        witness: W,
        genesis: CellPhasePairCloneGenesisV1,
        max_records: usize,
    ) -> Result<Self, CellExecutionError> {
        let specs = genesis.targets.clone();
        let versions = versions(&specs)?;
        let journal = CellOwnerJournalV1::open_with_phase_pair_clone_genesis(
            file,
            witness,
            genesis,
            max_records,
        )?;
        Ok(Self {
            specs,
            versions,
            journal,
        })
    }

    /// Reopen retained child bytes using the host's exact original source,
    /// target definitions and genesis identity, plus the independent witness.
    /// This never re-queries the parent, refreshes time or selects new weights.
    pub fn reopen_with_phase_pair_clone_genesis(
        file: File,
        witness: W,
        source: CellJournalPartitionV1<Kernel>,
        specs: Vec<CellJournalPartitionV1<Kernel>>,
        identity: Digest32,
        max_records: usize,
    ) -> Result<Self, CellExecutionError> {
        let versions = versions(&specs)?;
        let journal = CellOwnerJournalV1::reopen_with_phase_pair_clone_genesis(
            file,
            witness,
            source,
            specs.clone(),
            identity,
            max_records,
        )?;
        Ok(Self {
            specs,
            versions,
            journal,
        })
    }

    /// Read lineage at this owner's current independent witness. This is neither
    /// a parent cutover fence nor authority to count inherited work again.
    pub fn phase_pair_clone_genesis_receipt(
        &self,
    ) -> Result<CellPhasePairCloneReceiptV1, CellExecutionError> {
        self.journal.phase_pair_clone_genesis_receipt()
    }
}
