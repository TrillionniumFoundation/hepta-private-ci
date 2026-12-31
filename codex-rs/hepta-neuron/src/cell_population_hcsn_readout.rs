//! Explicit successor lease consuming the same typed Cell population lifecycle.

use super::*;
use crate::CellHcsnReadoutFenceRequestV1;
use crate::CellHcsnReadoutGenesisV1;
use crate::CellHcsnReadoutPlanV1;
use crate::CellHcsnReadoutReceiptV1;
use crate::CellParentFenceReceiptV1;
use crate::HcsnReadoutKernelV1;

impl<W: AnchorWitnessStore, K: HcsnReadoutKernelV1> CellPopulationRunV1<W, K> {
    pub fn prepare_readout_genesis(
        &self,
        scope: &CellScopeV1,
        source_operation: &StableId,
        source_request_digest: Digest32,
        migration_operation: StableId,
        target: CellJournalPartitionV1<K>,
    ) -> Result<CellHcsnReadoutPlanV1<K>, CellExecutionError> {
        self.partition_index(scope)?;
        self.journal.prepare_readout_genesis(scope, source_operation, source_request_digest,
            migration_operation, target)
    }

    /// The original parent becomes fenced, including after a cold reopen.
    /// No route is selected and no target is opened as a side effect.
    pub fn fence_readout_genesis(
        &mut self,
        request: CellHcsnReadoutFenceRequestV1<K>,
    ) -> Result<CellHcsnReadoutGenesisV1<K>, CellExecutionError> {
        self.partition_index(&request.scope)?;
        self.journal.fence_readout_genesis(request)
    }

    pub fn readout_parent_fence_receipt(
        &self,
        scope: &CellScopeV1,
    ) -> Result<Option<CellParentFenceReceiptV1>, CellExecutionError> {
        self.partition_index(scope)?;
        self.journal.parent_fence_receipt(scope)
    }

    /// New lease, same full state and numerical history. Host-selected artifacts,
    /// authorization, source admission and original clock epoch remain required.
    /// On recovery use the original files/witness and genesis reconstructed from
    /// the actual fenced parent, never a fresh file with a caller-supplied state.
    pub fn open_with_readout_genesis(
        file: File,
        witness: W,
        genesis: CellHcsnReadoutGenesisV1<K>,
        max_records: usize,
    ) -> Result<Self, CellExecutionError> {
        let specs = vec![genesis.target().clone()];
        let versions = vec![(specs[0].scope.cell_id.clone(), specs[0].definition.semantic_digest()?)];
        let journal = CellOwnerJournalV1::open_with_readout_genesis(file, witness, genesis, max_records)?;
        Ok(Self { specs, versions, journal })
    }

    pub fn readout_genesis_receipt(&self) -> Result<CellHcsnReadoutReceiptV1, CellExecutionError> {
        self.journal.readout_genesis_receipt()
    }
}
