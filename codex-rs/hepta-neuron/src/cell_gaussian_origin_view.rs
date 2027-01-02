//! Typed historical relationships, not adoption or dispatch capabilities.
//! Observation predecessor and migration source have different meanings.

use super::*;
use crate::CellGaussianSourceFenceReceiptV1;
use crate::cell_journal::gaussian_migration::UnissuedGaussianMigrationReceiptV1;
use crate::cell_owner::GaussianOriginV1;

#[derive(Clone, Debug, Eq, PartialEq)]
pub(crate) enum GaussianOriginObservationV2 {
    Returned(CellGaussianReceiptV1),
    UnissuedMigration {
        identity: Digest32,
        proposal: Digest32,
        source_fence: CellGaussianSourceFenceReceiptV1,
    },
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub(crate) struct GaussianRetainedStateV2 {
    pub anchor: JournalAnchor,
    pub snapshot: CellOwnerSnapshotV1<CellGaussianKernelV1>,
    pub lineage: RetainedGaussianLineageV1,
    pub origin: GaussianOriginObservationV2,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub(crate) enum GaussianPredecessorObservationV2 {
    Seed,
    Observation(Box<GaussianRetainedStateV2>),
    MigrationSource {
        checkpoint: Box<CellGaussianCheckpointV1>,
        lineage: RetainedGaussianLineageV1,
    },
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub(crate) struct GaussianOriginViewV2 {
    pub header_digest: Digest32,
    pub current_head: JournalAnchor,
    pub current_snapshot: CellOwnerSnapshotV1<CellGaussianKernelV1>,
    pub current: GaussianRetainedStateV2,
    pub predecessor: GaussianPredecessorObservationV2,
}

impl GaussianRetainedStateV2 {
    fn checkpoint(&self) -> Result<&CellGaussianCheckpointV1, CellExecutionError> {
        self.snapshot
            .checkpoint
            .as_ref()
            .ok_or(CellExecutionError::JournalCorrupt)
    }

    pub(super) fn check_origin(&self) -> Result<(), CellExecutionError> {
        let checkpoint = self.checkpoint()?;
        self.lineage.check_checkpoint(checkpoint)?;
        match (&self.origin, self.lineage.origin()) {
            (
                GaussianOriginObservationV2::Returned(receipt),
                GaussianOriginV1::Returned {
                    operation,
                    semantic,
                    predecessor,
                },
            ) if receipt.disposition() == CellGaussianDispositionV1::Committed
                && receipt.operation_id() == operation
                && receipt.semantic_digest() == *semantic
                && receipt.checkpoint_before == *predecessor
                && receipt.checkpoint_after() == checkpoint.digest()
                && checkpoint.previous_checkpoint_digest() == *predecessor =>
            {
                Ok(())
            }
            (
                GaussianOriginObservationV2::UnissuedMigration {
                    identity,
                    proposal,
                    source_fence,
                },
                GaussianOriginV1::Migrated {
                    operation,
                    proposal: retained,
                    genesis,
                    predecessor,
                },
            ) if operation == &source_fence.request.migration_operation_id
                && proposal == retained
                && identity == genesis
                && *proposal == source_fence.request.proposal_digest
                && *predecessor == source_fence.request.expected_source.checkpoint_digest
                && checkpoint.previous_checkpoint_digest() == *predecessor
                && self.anchor.sequence == 1 =>
            {
                Ok(())
            }
            (
                GaussianOriginObservationV2::Returned(_),
                GaussianOriginV1::Returned { .. } | GaussianOriginV1::Migrated { .. },
            )
            | (
                GaussianOriginObservationV2::UnissuedMigration { .. },
                GaussianOriginV1::Returned { .. } | GaussianOriginV1::Migrated { .. },
            ) => Err(CellExecutionError::JournalCorrupt),
        }
    }
}

pub(super) fn finish(
    current: GaussianRetainedStateV2,
    previous: Option<GaussianRetainedStateV2>,
    genesis: Option<&UnissuedGaussianMigrationReceiptV1>,
) -> Result<(GaussianRetainedStateV2, GaussianPredecessorObservationV2), CellExecutionError> {
    current.check_origin()?;
    let checkpoint = current.checkpoint()?;
    let predecessor = match &current.origin {
        GaussianOriginObservationV2::Returned(_)
            if checkpoint.previous_checkpoint_digest().is_zero() =>
        {
            if checkpoint.sequence() != 1
                || checkpoint.numeric_frame().cursor() != 0
                || previous.is_some()
            {
                return Err(CellExecutionError::JournalCorrupt);
            }
            GaussianPredecessorObservationV2::Seed
        }
        GaussianOriginObservationV2::Returned(_) => {
            let previous = previous.ok_or(CellExecutionError::JournalCorrupt)?;
            previous.check_origin()?;
            let old = previous.checkpoint()?;
            if old.digest() != checkpoint.previous_checkpoint_digest()
                || old.sequence().checked_add(1) != Some(checkpoint.sequence())
                || old.numeric_frame().cursor().checked_add(1)
                    != Some(checkpoint.numeric_frame().cursor())
                || old.numeric_frame().generation() != checkpoint.numeric_frame().generation()
                || old.complete_model_digest() != checkpoint.complete_model_digest()
                || old.monotonic_micros() >= checkpoint.monotonic_micros()
                || previous.anchor.sequence >= current.anchor.sequence
                || previous.snapshot.definition_digest != current.snapshot.definition_digest
                || previous.snapshot.source_frontier != current.snapshot.source_frontier
                || previous.snapshot.writer_epoch != current.snapshot.writer_epoch
                || previous.lineage.edits() != current.lineage.edits()
                || previous.lineage.root_checkpoint() != current.lineage.root_checkpoint()
            {
                return Err(CellExecutionError::JournalCorrupt);
            }
            GaussianPredecessorObservationV2::Observation(Box::new(previous))
        }
        GaussianOriginObservationV2::UnissuedMigration {
            identity,
            proposal,
            source_fence,
        } => {
            let genesis = genesis.ok_or(CellExecutionError::JournalCorrupt)?;
            let old = genesis.source_checkpoint();
            genesis.source_lineage().check_checkpoint(old)?;
            if previous.is_some()
                || genesis.identity() != *identity
                || genesis.source_fence() != source_fence
                || genesis.lineage() != &current.lineage
                || *proposal != source_fence.request.proposal_digest
                || old.digest() != checkpoint.previous_checkpoint_digest()
                || old.sequence() != checkpoint.sequence()
                || old.numeric_frame().cursor() != checkpoint.numeric_frame().cursor()
                || old.numeric_frame().as_bytes()[64..72]
                    != checkpoint.numeric_frame().as_bytes()[64..72]
                || old.monotonic_micros() != checkpoint.monotonic_micros()
                || old.numeric_frame().generation().checked_add(1)
                    != Some(checkpoint.numeric_frame().generation())
                || genesis.source_lineage().checked_next_edits()? != current.lineage.edits()
                || genesis.source_lineage().root_checkpoint() != current.lineage.root_checkpoint()
            {
                return Err(CellExecutionError::JournalCorrupt);
            }
            GaussianPredecessorObservationV2::MigrationSource {
                checkpoint: Box::new(old.clone()),
                lineage: genesis.source_lineage().clone(),
            }
        }
    };
    Ok((current, predecessor))
}
