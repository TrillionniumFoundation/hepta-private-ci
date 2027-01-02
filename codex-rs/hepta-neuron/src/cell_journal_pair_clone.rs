//! Source-owned same-model Pair shadow cloning through the existing typed
//! genesis mode. Ordinary CJ03 records and Temporal constructors are unchanged.

use super::genesis::GenesisReceipt;
use super::genesis::JournalGenesis;
use super::genesis::read_retained_payload;
use super::*;
use crate::CellCheckpointV1;
use crate::CellPhasePairCloneGenesisV1;
use crate::CellPhasePairCloneReceiptV1;
use crate::phase_pair_program::exact_clone::Kernel;

impl JournalGenesis<Kernel> {
    fn validated_pair(genesis: &CellPhasePairCloneGenesisV1) -> Result<Self, CellExecutionError> {
        let decoded = genesis.validate()?;
        let genesis_digest = genesis.identity();
        let header = genesis::header(&genesis.targets, genesis_digest)?;
        let receipt = CellPhasePairCloneReceiptV1 {
            genesis_digest,
            operation_id: decoded.operation_id,
            source_operation_id: decoded.source_operation_id,
            source_request_digest: decoded.source_request_digest,
            source_journal_header_digest: decoded.source_header_digest,
            source_frame_anchor: decoded.source_anchor,
            source_checkpoint_digest: decoded.source_checkpoint,
            genesis_frame_anchor: next_anchor(&header, None, &genesis.payload)?,
            child_checkpoint_digests: decoded
                .checkpoints
                .iter()
                .map(CellCheckpointV1::digest)
                .collect(),
        };
        Ok(Self {
            payload: genesis.payload.clone(),
            checkpoints: decoded.checkpoints,
            receipt: GenesisReceipt::Pair(receipt),
        })
    }
}

impl<W: AnchorWitnessStore> CellOwnerJournalV1<W, Kernel> {
    /// Freeze this live owner's current witnessed joint and Program state into exactly two
    /// compatible child scopes. This does not fence the parent or authorize a
    /// parameter-bundle publication. Children keep its physical clock epoch.
    pub fn prepare_phase_pair_clone_genesis(
        &self,
        scope: &CellScopeV1,
        source_operation: &StableId,
        source_request_digest: Digest32,
        clone_operation: StableId,
        targets: Vec<CellJournalPartitionV1<Kernel>>,
    ) -> Result<CellPhasePairCloneGenesisV1, CellExecutionError> {
        self.require_writable(scope)?;
        let observed = self.witnessed_checkpoint(scope, source_operation, source_request_digest)?;
        CellPhasePairCloneGenesisV1::prepare(
            self.specs[self.partition_index(scope)?].clone(),
            observed,
            clone_operation,
            targets,
        )
    }

    /// Witness the complete first frame for both new partitions. Reopening an
    /// exact existing identity replays it; a different identity cannot replace it.
    pub fn open_with_phase_pair_clone_genesis(
        file: File,
        witness: W,
        genesis: CellPhasePairCloneGenesisV1,
        max_records: usize,
    ) -> Result<Self, CellExecutionError> {
        check_journal_limits(&genesis.targets, max_records)?;
        let bootstrap = JournalGenesis::validated_pair(&genesis)?;
        Self::open_with_bootstrap(
            JournalFile::Unlocked(file),
            witness,
            genesis.targets,
            max_records,
            Some(bootstrap),
        )
    }

    /// Decode retained full joint F64 bits and integer Program state using the host-retained source/target
    /// definitions and identity. Recovery checks the independent child witness;
    /// it does not re-query the parent or renew its freshness. This is not a
    /// public snapshot import API.
    pub fn reopen_with_phase_pair_clone_genesis(
        file: File,
        witness: W,
        source: CellJournalPartitionV1<Kernel>,
        targets: Vec<CellJournalPartitionV1<Kernel>>,
        identity: Digest32,
        max_records: usize,
    ) -> Result<Self, CellExecutionError> {
        check_journal_limits(&targets, max_records)?;
        let mut file =
            LockedFile::acquire(file).map_err(|_| CellExecutionError::OwnerUnavailable)?;
        let payload = read_retained_payload(&mut file, &witness, &targets, identity, max_records)?;
        let genesis = CellPhasePairCloneGenesisV1 {
            source,
            targets,
            payload,
        };
        let bootstrap = JournalGenesis::validated_pair(&genesis)?;
        Self::open_with_bootstrap(
            JournalFile::Locked(file),
            witness,
            genesis.targets,
            max_records,
            Some(bootstrap),
        )
    }

    /// Observe lineage after checking the current independent witness. No child
    /// inference receipt exists until a normal step commits on that partition.
    /// The common past is one history, not duplicated executed work or budget.
    pub fn phase_pair_clone_genesis_receipt(
        &self,
    ) -> Result<CellPhasePairCloneReceiptV1, CellExecutionError> {
        self.require_healthy()?;
        if self
            .witness
            .current()
            .map_err(|_| CellExecutionError::OwnerUnavailable)?
            != self.head
        {
            return Err(CellExecutionError::CommitUncertain);
        }
        self.genesis
            .as_ref()
            .and_then(|g| match &g.receipt {
                GenesisReceipt::Pair(receipt) => Some(receipt.clone()),
                GenesisReceipt::Temporal(_)
                | GenesisReceipt::Phase(_)
                | GenesisReceipt::Forecast(_)
                | GenesisReceipt::GaussianUnissued(_) => None,
            })
            .ok_or(CellExecutionError::OperationConflict)
    }
}
