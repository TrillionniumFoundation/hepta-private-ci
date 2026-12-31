//! Exact numerical carry for a validated, witnessed readout-transfer genesis.
//! Crate-private: no arbitrary public checkpoint setter or digest-only adoption.

use super::*;
use crate::CellJournalPartitionV1;
use crate::HcsnReadoutKernelV1;

impl HcsnLeasedCheckpointV1 {
    pub(crate) fn validate_readout_source<K: HcsnReadoutKernelV1>(
        &self,
        source: &CellJournalPartitionV1<K>,
    ) -> Result<(), CellExecutionError> {
        self.validate(source.definition.native.leased_config())?;
        self.monotonic_micros.checked_add(1).ok_or(CellExecutionError::CapacityExceeded)?;
        let sequence = self.sequence.checked_add(1).ok_or(CellExecutionError::CapacityExceeded)?;
        source.definition.native.validate_frontier(&CellKernelFrontierV1 {
            scope: source.scope.digest(),
            objective: self.objective,
            body: source.definition.bundle_digest,
            sequence,
            monotonic_micros: self.monotonic_micros,
        }, Some(self))
    }

    pub(crate) fn carry_readout_state<K: HcsnReadoutKernelV1>(
        &self,
        source: &CellJournalPartitionV1<K>,
        target: &CellJournalPartitionV1<K>,
        genesis_binding: Digest32,
    ) -> Result<Self, CellExecutionError> {
        self.validate_readout_source(source)?;
        crate::hcsn_readout_transfer::validate_readout_definitions(source, target)?;
        if genesis_binding.is_zero() {
            return Err(CellExecutionError::InvalidInput);
        }
        let bytes = self.bounded_encoded_bytes() as u64;
        if bytes > target.definition.runtime.resource_envelope.checkpoint_bytes
            || bytes > target.definition.max_resident_bytes
        {
            return Err(CellExecutionError::CapacityExceeded);
        }
        // This is not a numerical event. The source's numerical predecessor,
        // sequence, cursor and both clocks remain exact. The cross-generation
        // parent edge is the separately validated genesis record, whose digest
        // is this checkpoint's input binding. Next ordinary events chain from
        // this derived checkpoint through the unchanged kernel and journal.
        let mut carried = Self {
            config: target.definition.native.leased_config().digest(),
            scope: target.scope.digest(),
            objective: self.objective,
            body: target.definition.bundle_digest,
            predecessor: self.predecessor,
            input: genesis_binding,
            sequence: self.sequence,
            monotonic_micros: self.monotonic_micros,
            origin_micros: self.origin_micros,
            state: self.state.clone(),
            digest: Digest32::ZERO,
        };
        carried.digest = carried.calculate_digest();
        carried.validate_readout_source(target)?;
        Ok(carried)
    }
}
