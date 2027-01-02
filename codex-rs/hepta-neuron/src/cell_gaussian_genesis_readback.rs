//! Read-only cold recovery of unissued, source-bound migration content.
//! Same raw clock words do not prove a shared host boot or clock authority.

use super::super::gaussian_genesis::read_unissued_payload;
use super::super::gaussian_genesis::unissued_bootstrap;
use super::super::gaussian_migration::UnissuedGaussianMigrationReceiptV1;
use super::*;
use crate::CellGaussianKernelV1;
use crate::CellOwnerJournalV1;

impl<W: AnchorWitnessStore> CellOwnerJournalReadbackV1<W, CellGaussianKernelV1> {
    /// Recover existing bytes only. The source remains the original exclusive
    /// journal; no DTO supplies its fence, lineage, current epoch or E.
    ///
    /// There is deliberately no matching public writable opener. A test-only
    /// original bootstrap exercises persistence, but every unissued replay
    /// installs a posture that refuses all old writable paths.
    pub(crate) fn read_unissued_gaussian_genesis<S: AnchorWitnessStore>(
        file: File,
        witness: W,
        source: &mut CellOwnerJournalV1<S, CellGaussianKernelV1>,
        target: CellJournalPartitionV1<CellGaussianKernelV1>,
        identity: Digest32,
        max_records: usize,
    ) -> Result<Self, CellExecutionError> {
        let targets = vec![target.clone()];
        check_journal_limits(&targets, max_records)?;
        let mut file =
            LockedFile::acquire_shared(file).map_err(|_| CellExecutionError::OwnerUnavailable)?;
        let raw = read_unissued_payload(&mut file, &witness, &targets, identity, max_records)?;
        let payload = source.decode_unissued_gaussian_migration(target, &raw)?;
        if payload.identity() != identity {
            return Err(CellExecutionError::JournalCorrupt);
        }
        let bootstrap = unissued_bootstrap(&payload)?;
        let header = genesis::header(&targets, identity)?;
        let readback =
            Self::from_locked(file, witness, targets, header, max_records, Some(bootstrap))?;
        let scope = &payload.target().scope;
        if source.gaussian_source_fence_receipt(scope)?.as_ref()
            != Some(payload.receipt().source_fence())
            || source.owner.gaussian_lineage(scope)? != Some(payload.source_lineage())
        {
            return Err(CellExecutionError::CommitUncertain);
        }
        readback.require_current()?;
        Ok(readback)
    }

    /// An observation of unissued storage, never an adoption acknowledgement.
    pub(crate) fn unissued_gaussian_genesis_receipt(
        &self,
    ) -> Result<UnissuedGaussianMigrationReceiptV1, CellExecutionError> {
        self.require_current()?;
        match self.genesis_receipt.as_ref() {
            Some(genesis::GenesisReceipt::GaussianUnissued(receipt)) => {
                let snapshot = self.owner.snapshot(&receipt.source_fence().request.scope)?;
                let checkpoint = snapshot
                    .checkpoint
                    .as_ref()
                    .ok_or(CellExecutionError::JournalCorrupt)?;
                receipt.lineage().check_migration_checkpoint(checkpoint)?;
                if self.owner.gaussian_lineage(&snapshot.scope)? != Some(receipt.lineage()) {
                    return Err(CellExecutionError::JournalCorrupt);
                }
                let receipt = receipt.clone();
                self.require_current()?;
                Ok(receipt)
            }
            Some(
                genesis::GenesisReceipt::Temporal(_)
                | genesis::GenesisReceipt::Phase(_)
                | genesis::GenesisReceipt::Pair(_)
                | genesis::GenesisReceipt::Forecast(_),
            )
            | None => Err(CellExecutionError::OperationConflict),
        }
    }
}
