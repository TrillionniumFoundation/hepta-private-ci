//! The exact trace bootstrap feeds the ordinary population step/recovery path.

use super::*;
use crate::CellParentFenceReceiptV1;
use crate::CellTemporalSplitChildV1;
use crate::CellTemporalSplitFenceRequestV1;
use crate::CellTemporalSplitGenesisV1;
use crate::CellTemporalSplitReceiptV1;
use crate::MAX_CELL_SPLIT_CHILDREN_V1;
use crate::TemporalTraceConfigV2;

fn versions(
    specs: &[CellJournalPartitionV1<TemporalTraceConfigV2>],
) -> Result<Vec<(StableId, Digest32)>, CellExecutionError> {
    if !(2..=MAX_CELL_SPLIT_CHILDREN_V1).contains(&specs.len()) {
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

impl<W: AnchorWitnessStore> CellPopulationRunV1<W, TemporalTraceConfigV2> {
    /// Persist one parent fence through this run's original witnessed journal.
    /// This does not create targets, adopt a version or change a route.
    pub fn fence_split_genesis(
        &mut self,
        request: CellTemporalSplitFenceRequestV1,
    ) -> Result<(CellTemporalSplitGenesisV1, CellParentFenceReceiptV1), CellExecutionError> {
        self.partition_index(&request.scope)?;
        self.journal.fence_split_genesis(request)
    }

    /// Read the original fence while checking this run's current witness.
    pub fn parent_fence_receipt(
        &self,
        scope: &CellScopeV1,
    ) -> Result<Option<CellParentFenceReceiptV1>, CellExecutionError> {
        self.partition_index(scope)?;
        self.journal.parent_fence_receipt(scope)
    }

    /// Prepare only from this actual owner's current witnessed decision state.
    /// The parent remains writable; this is a frozen shadow, not a cutover fence.
    pub fn prepare_split_genesis(
        &self,
        scope: &CellScopeV1,
        source_operation: &StableId,
        source_request_digest: Digest32,
        migration_operation: StableId,
        children: Vec<CellTemporalSplitChildV1>,
    ) -> Result<CellTemporalSplitGenesisV1, CellExecutionError> {
        self.partition_index(scope)?;
        self.journal.prepare_split_genesis(
            scope,
            source_operation,
            source_request_digest,
            migration_operation,
            children,
        )
    }

    /// Install all children together, then consume them through the existing
    /// prepare/inference/decision/commit implementation of `step`.
    pub fn open_with_split_genesis(
        file: File,
        witness: W,
        genesis: CellTemporalSplitGenesisV1,
        max_records: usize,
    ) -> Result<Self, CellExecutionError> {
        let specs = genesis.targets.clone();
        let versions = versions(&specs)?;
        let journal =
            CellOwnerJournalV1::open_with_split_genesis(file, witness, genesis, max_records)?;
        Ok(Self {
            specs,
            versions,
            journal,
        })
    }

    /// Rebuild from retained bytes and the independent witness. The host must
    /// authenticate these originals and preserve the original monotonic clock;
    /// the identity digest alone is not source or runtime authority.
    pub fn reopen_with_split_genesis(
        file: File,
        witness: W,
        source: CellJournalPartitionV1<TemporalTraceConfigV2>,
        specs: Vec<CellJournalPartitionV1<TemporalTraceConfigV2>>,
        identity: Digest32,
        max_records: usize,
    ) -> Result<Self, CellExecutionError> {
        let versions = versions(&specs)?;
        let journal = CellOwnerJournalV1::reopen_with_split_genesis(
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

    /// Read-only validation of the exact original source model/shape and the
    /// local coordinate order. Uses the existing owner after fresh or cold
    /// genesis open; no caller observation can create a matching journal.
    /// A subsequent current write still needs the ordinary epoch/frontier gate.
    pub fn check_split_projection(
        &self,
        target: &CellJournalPartitionV1<TemporalTraceConfigV2>,
        source_model: Digest32,
        source_width: usize,
        indices: &[usize],
    ) -> Result<Digest32, CellExecutionError> {
        self.partition_index(&target.scope)?;
        self.journal.check_split_projection(target, source_model, source_width, indices)
    }

    pub fn split_genesis_receipt(&self) -> Result<CellTemporalSplitReceiptV1, CellExecutionError> {
        self.journal.split_genesis_receipt()
    }
}
