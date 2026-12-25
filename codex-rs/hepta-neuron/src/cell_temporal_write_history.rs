//! Follow the two registers through MEM commits. Register revisions advance
//! even on reads. A writer is identified by the native transition, not by
//! equality of the value or by the operation at the end of the observation.

use super::*;
use crate::CellMemActionV1;
use crate::CellMemReceiptV1;
use crate::CellMemSnapshotV1;
use crate::CellMemStepInputV1;

/// Journal facts only. A consumed write can have zero or negative utility.
/// No permission to update a model or acknowledge an external effect.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellTemporalMemLineageV1 {
    pub evidence: CellTemporalMemUseV1,
    pub write: CellMemReceiptV1,
    pub write_admission_anchor: JournalAnchor,
    pub write_anchor: JournalAnchor,
    pub commit_anchor: JournalAnchor,
}

#[derive(Clone)]
pub(super) struct Origin {
    pub(super) admitted: JournalAnchor,
    pub(super) committed: JournalAnchor,
    pub(super) receipt: CellMemReceiptV1,
}

#[derive(Default)]
pub(super) struct Writers {
    pending: Option<(JournalAnchor, Digest32)>,
    slots: [Option<Origin>; 2],
}

impl Writers {
    pub(super) fn observe(
        &mut self,
        anchor: JournalAnchor,
        store: &CellMemStoreV1,
        partition: &CellMemJournalPartitionV1,
    ) -> Result<(), CellExecutionError> {
        // CJ06 has exactly one MEM partition. Only admission creates a
        // reservation, and only the matching commit consumes it. A reset
        // leaves old receipts in place and must not refresh their anchors.
        if store.reservations() != 0 {
            if self.pending.is_none() {
                let request = store
                    .pending(&partition.scope)?
                    .ok_or(CellExecutionError::CommitConflict)?;
                self.pending = Some((anchor, request.digest()));
            }
            return Ok(());
        }
        let Some((admitted, digest)) = self.pending.take() else {
            return Ok(());
        };
        let receipt = store.last_committed(&partition.scope)?;
        if receipt.operation_digest != digest {
            return Err(CellExecutionError::CommitConflict);
        }
        let before = receipt.before.checkpoint.registers()?;
        let after = receipt.after.checkpoint.registers()?;
        for (index, value) in after.iter().enumerate() {
            if !value.present {
                self.slots[index] = None;
            } else if !before[index].present || before[index].memory_epoch != value.memory_epoch {
                let request = CellMemStepInputV1 {
                    operation_id: receipt.operation_id.clone(),
                    snapshot: receipt.before.clone(),
                    macro_sequence: receipt.after.checkpoint.macro_sequence(),
                    action: CellMemActionV1::Write(value.value_q24),
                };
                if request.digest() != receipt.operation_digest {
                    return Err(CellExecutionError::CommitConflict);
                }
                self.slots[index] = Some(Origin {
                    admitted,
                    committed: anchor,
                    receipt: receipt.clone(),
                });
            }
        }
        Ok(())
    }

    pub(super) fn origin(
        &self,
        slot: CellTemporalMemSlotV1,
        observed: &CellMemSnapshotV1,
    ) -> Result<Origin, CellExecutionError> {
        let index = match slot {
            CellTemporalMemSlotV1::First => 0,
            CellTemporalMemSlotV1::Latest => 1,
        };
        let origin = self.slots[index]
            .as_ref()
            .ok_or(CellExecutionError::CommitConflict)?;
        let state = &origin.receipt.after;
        let new = state.checkpoint.registers()?[index];
        let current = observed.checkpoint.registers()?[index];
        if state.scope != observed.scope
            || state.definition_digest != observed.definition_digest
            || state.source_frontier != observed.source_frontier
            || state.writer_epoch != observed.writer_epoch
            || state.revision > observed.revision
            || !current.present
            || !new.present
            || new.generation != current.generation
            || new.memory_epoch != current.memory_epoch
            || new.value_q24 != current.value_q24
        {
            return Err(CellExecutionError::CommitConflict);
        }
        Ok(origin.clone())
    }
}
