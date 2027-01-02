//! Forecast-only differentiation on the existing typed owner. The first frame
//! retains full state; ordinary CJ03 records and strict Phase clone stay intact.

use super::genesis::GenesisReceipt;
use super::genesis::JournalGenesis;
use super::genesis::read_retained_payload;
use super::*;
use crate::CellCheckpointV1;
use crate::CellPhaseCloneReceiptV1;
use crate::CellPhaseForecastGenesisV1;
use crate::CellPhaseForecastReceiptV1;
use crate::phase_belief_cell::warm_clone::Kernel;

impl JournalGenesis<Kernel> {
    fn validated_forecast(
        genesis: &CellPhaseForecastGenesisV1,
    ) -> Result<Self, CellExecutionError> {
        let decoded = genesis.validate()?;
        let lineage = decoded.lineage;
        let genesis_digest = genesis.identity();
        let header = genesis::header(&genesis.targets, genesis_digest)?;
        let receipt = CellPhaseForecastReceiptV1 {
            lineage: CellPhaseCloneReceiptV1 {
                genesis_digest,
                operation_id: lineage.operation_id,
                source_operation_id: lineage.source_operation_id,
                source_request_digest: lineage.source_request_digest,
                source_journal_header_digest: lineage.source_header_digest,
                source_frame_anchor: lineage.source_anchor,
                source_checkpoint_digest: lineage.source_checkpoint,
                genesis_frame_anchor: next_anchor(&header, None, &genesis.payload)?,
                child_checkpoint_digests: lineage
                    .checkpoints
                    .iter()
                    .map(CellCheckpointV1::digest)
                    .collect(),
            },
            filter_digest: decoded.filter_digest,
            horizons_micros: decoded.horizons_micros,
            objective_digests: decoded.objective_digests,
        };
        Ok(Self {
            payload: genesis.payload.clone(),
            checkpoints: lineage.checkpoints,
            receipt: GenesisReceipt::Forecast(receipt),
        })
    }
}

impl<W: AnchorWitnessStore> CellOwnerJournalV1<W, Kernel> {
    /// Retain the live witnessed posterior for two canonical future-sign targets.
    /// Numerical runtime, filtering, clock and other bounds must stay compatible.
    /// This leaves the parent writable and grants no bundle publication rights.
    pub fn prepare_phase_forecast_genesis(
        &self,
        scope: &CellScopeV1,
        source_operation: &StableId,
        source_request_digest: Digest32,
        forecast_operation: StableId,
        targets: Vec<CellJournalPartitionV1<Kernel>>,
    ) -> Result<CellPhaseForecastGenesisV1, CellExecutionError> {
        self.require_writable(scope)?;
        let observed = self.witnessed_checkpoint(scope, source_operation, source_request_digest)?;
        CellPhaseForecastGenesisV1::prepare(
            self.specs[self.partition_index(scope)?].clone(),
            observed,
            forecast_operation,
            targets,
        )
    }

    /// Witness a separate forecast genesis; no child inference has happened yet.
    pub fn open_with_phase_forecast_genesis(
        file: File,
        witness: W,
        genesis: CellPhaseForecastGenesisV1,
        max_records: usize,
    ) -> Result<Self, CellExecutionError> {
        check_journal_limits(&genesis.targets, max_records)?;
        let bootstrap = JournalGenesis::validated_forecast(&genesis)?;
        Self::open_with_bootstrap(
            JournalFile::Unlocked(file),
            witness,
            genesis.targets,
            max_records,
            Some(bootstrap),
        )
    }

    /// Reopen only the retained first frame under its original exact definitions
    /// and identity. The independent witness is checked by normal recovery.
    pub fn reopen_with_phase_forecast_genesis(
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
        let genesis = CellPhaseForecastGenesisV1 {
            source,
            targets,
            payload,
        };
        let bootstrap = JournalGenesis::validated_forecast(&genesis)?;
        Self::open_with_bootstrap(
            JournalFile::Locked(file),
            witness,
            genesis.targets,
            max_records,
            Some(bootstrap),
        )
    }

    /// Return the original target/lineage observation after a current witness check.
    pub fn phase_forecast_genesis_receipt(
        &self,
    ) -> Result<CellPhaseForecastReceiptV1, CellExecutionError> {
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
                GenesisReceipt::Forecast(receipt) => Some(receipt.clone()),
                GenesisReceipt::Phase(_)
                | GenesisReceipt::Temporal(_)
                | GenesisReceipt::Pair(_)
                | GenesisReceipt::GaussianUnissued(_) => None,
            })
            .ok_or(CellExecutionError::OperationConflict)
    }
}
