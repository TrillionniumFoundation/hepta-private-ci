//! Separate origin-aware read on the original complete shared journal.
//! V1 source-pair and RETURN remain unchanged; this view grants no rights.

use super::CellOwnerJournalV1;
use super::MAX_JOURNAL_BYTES;
use super::apply_frame;
use super::genesis::GenesisReceipt;
use super::initial_owner;
use super::next_anchor;
use crate::AnchorWitnessStore;
use crate::CellCheckpointV1;
use crate::CellExecutionError;
use crate::CellGaussianCheckpointV1;
use crate::CellGaussianDispositionV1;
use crate::CellGaussianKernelV1;
use crate::CellGaussianReceiptV1;
use crate::CellOwnerSnapshotV1;
use crate::CellScopeV1;
use crate::CellStateOwnerV1;
use crate::JournalAnchor;
use crate::cell_gaussian_checkpoint::CHECKPOINT_BYTES;
use crate::cell_journal_codec::MAX_FRAME_BYTES;
use crate::cell_journal_codec::gaussian::RETURN_TAG;
use crate::cell_owner::CellPartitionOwnerV1;
use crate::cell_owner::RetainedGaussianLineageV1;
use codex_hepta_types::Digest32;
use std::io::Read;
use std::io::Seek;
use std::io::SeekFrom;

#[path = "cell_gaussian_origin_view.rs"]
mod view;
pub(crate) use view::GaussianOriginObservationV2;
pub(crate) use view::GaussianOriginViewV2;
#[cfg(test)]
pub(crate) use view::GaussianPredecessorObservationV2;
pub(crate) use view::GaussianRetainedStateV2;

const MAX_MATERIAL_BYTES: usize = 2 * (MAX_FRAME_BYTES + CHECKPOINT_BYTES);

impl<W: AnchorWitnessStore> CellOwnerJournalV1<W, CellGaussianKernelV1> {
    pub(crate) fn observe_gaussian_origin_v2(
        &mut self,
        scope: &CellScopeV1,
        expected_checkpoint: Digest32,
    ) -> Result<GaussianOriginViewV2, CellExecutionError> {
        self.require_healthy()?;
        if self.owner.pending_inference(scope)?.is_some()
            || self.owner.pending_gaussian(scope)?.is_some()
        {
            return Err(CellExecutionError::InferencePending);
        }
        let live = self.owner.snapshot(scope)?;
        let checkpoint = live
            .checkpoint
            .as_ref()
            .ok_or(CellExecutionError::OperationConflict)?;
        if checkpoint.digest() != expected_checkpoint || expected_checkpoint.is_zero() {
            return Err(CellExecutionError::CommitConflict);
        }
        self.owner
            .gaussian_lineage(scope)?
            .ok_or(CellExecutionError::JournalCorrupt)?;
        if live.definition_digest
            != self.specs[self.partition_index(scope)?]
                .definition
                .semantic_digest()?
        {
            return Err(CellExecutionError::IncompatibleBundle);
        }
        let predecessor_digest = checkpoint.previous_checkpoint_digest();
        let expected_head = self.head.ok_or(CellExecutionError::JournalCorrupt)?;
        let position = match self.file.stream_position() {
            Ok(position) => position,
            Err(_) => {
                self.healthy = false;
                return Err(CellExecutionError::OwnerUnavailable);
            }
        };
        let scanned = (|| {
            let length = self
                .file
                .metadata()
                .map_err(|_| CellExecutionError::OwnerUnavailable)?
                .len();
            if length != self.length {
                return Err(CellExecutionError::CommitUncertain);
            }
            if !(self.header.len() as u64..=MAX_JOURNAL_BYTES).contains(&length) {
                return Err(CellExecutionError::JournalCorrupt);
            }
            self.file
                .rewind()
                .map_err(|_| CellExecutionError::OwnerUnavailable)?;
            let mut bytes = vec![0; length as usize];
            self.file
                .read_exact(&mut bytes)
                .map_err(|_| CellExecutionError::OwnerUnavailable)?;
            if bytes[..self.header.len()] != self.header {
                return Err(CellExecutionError::JournalCorrupt);
            }
            let mut owner = initial_owner(&self.specs)?;
            let mut offset = self.header.len();
            let mut head = None;
            let mut current = None;
            let mut previous = None;
            let mut material_bytes = 0_usize;
            while offset < bytes.len() {
                let size = bytes
                    .get(offset..offset + 4)
                    .ok_or(CellExecutionError::JournalCorrupt)?;
                let size = u32::from_be_bytes(
                    size.try_into()
                        .map_err(|_| CellExecutionError::JournalCorrupt)?,
                ) as usize;
                if !(1..=MAX_FRAME_BYTES).contains(&size) {
                    return Err(CellExecutionError::JournalCorrupt);
                }
                let end = offset
                    .checked_add(4 + size + 32)
                    .filter(|end| *end <= bytes.len())
                    .ok_or(CellExecutionError::JournalCorrupt)?;
                let payload = &bytes[offset + 4..end - 32];
                let anchor = next_anchor(&self.header, head, payload)?;
                if anchor.sequence > self.max_records as u64 {
                    return Err(CellExecutionError::CapacityExceeded);
                }
                if anchor.checkpoint_digest.as_array() != &bytes[end - 32..end] {
                    return Err(CellExecutionError::JournalCorrupt);
                }
                let pending = if payload.first() == Some(&RETURN_TAG) {
                    owner.pending_gaussian(scope)?
                } else {
                    None
                };
                apply_frame(
                    payload,
                    &self.specs,
                    &mut owner,
                    &super::FrameContext {
                        header: &self.header,
                        previous: head,
                        anchor,
                    },
                    self.genesis.as_ref(),
                )?;
                let origin = if anchor.sequence == 1 {
                    match self.genesis.as_ref().map(|g| &g.receipt) {
                        Some(GenesisReceipt::GaussianUnissued(receipt))
                            if &receipt.source_fence().request.scope == scope =>
                        {
                            Some(GaussianOriginObservationV2::UnissuedMigration {
                                identity: receipt.identity(),
                                proposal: receipt.source_fence().request.proposal_digest,
                                source_fence: receipt.source_fence().clone(),
                            })
                        }
                        Some(
                            GenesisReceipt::Temporal(_)
                            | GenesisReceipt::Phase(_)
                            | GenesisReceipt::Pair(_)
                            | GenesisReceipt::Forecast(_)
                            | GenesisReceipt::GaussianUnissued(_),
                        )
                        | None => None,
                    }
                } else if let Some(pending) = pending {
                    owner
                        .gaussian_receipt(
                            scope,
                            &pending.input.operation_id,
                            pending.semantic_digest,
                        )?
                        .filter(|r| r.disposition() == CellGaussianDispositionV1::Committed)
                        .map(GaussianOriginObservationV2::Returned)
                } else {
                    None
                };
                if let Some(origin) = origin {
                    let state = capture_state(&owner, scope, anchor, origin)?;
                    let digest = state
                        .snapshot
                        .checkpoint
                        .as_ref()
                        .ok_or(CellExecutionError::JournalCorrupt)?
                        .digest();
                    if digest == expected_checkpoint || digest == predecessor_digest {
                        material_bytes = material_bytes
                            .checked_add(payload.len() + CHECKPOINT_BYTES)
                            .filter(|n| *n <= MAX_MATERIAL_BYTES)
                            .ok_or(CellExecutionError::CapacityExceeded)?;
                        let slot = if digest == expected_checkpoint {
                            &mut current
                        } else {
                            &mut previous
                        };
                        if slot.replace(state).is_some() {
                            return Err(CellExecutionError::JournalCorrupt);
                        }
                    }
                }
                head = Some(anchor);
                offset = end;
            }
            if head != Some(expected_head) {
                return Err(CellExecutionError::CommitUncertain);
            }
            self.owner.check_gaussian_origin_replay(&owner, scope)?;
            let current = current.ok_or(CellExecutionError::JournalCorrupt)?;
            if current.snapshot.checkpoint != live.checkpoint
                || current.snapshot.definition_digest != live.definition_digest
                || current.snapshot.source_frontier != live.source_frontier
                || current.snapshot.writer_epoch != live.writer_epoch
                || current.snapshot.revision > live.revision
            {
                return Err(CellExecutionError::JournalCorrupt);
            }
            let genesis = match self.genesis.as_ref().map(|g| &g.receipt) {
                Some(GenesisReceipt::GaussianUnissued(receipt)) => Some(receipt),
                Some(
                    GenesisReceipt::Temporal(_)
                    | GenesisReceipt::Phase(_)
                    | GenesisReceipt::Pair(_)
                    | GenesisReceipt::Forecast(_),
                )
                | None => None,
            };
            if matches!(
                &current.origin,
                GaussianOriginObservationV2::UnissuedMigration { .. }
            ) && material_bytes
                .checked_add(CHECKPOINT_BYTES)
                .is_none_or(|n| n > MAX_MATERIAL_BYTES)
            {
                return Err(CellExecutionError::CapacityExceeded);
            }
            let (current, predecessor) = view::finish(current, previous, genesis)?;
            Ok(GaussianOriginViewV2 {
                header_digest: Digest32::of_bytes(&self.header),
                current_head: expected_head,
                current_snapshot: live,
                current,
                predecessor,
            })
        })();
        if self.file.seek(SeekFrom::Start(position)).is_err() {
            self.healthy = false;
            return Err(CellExecutionError::OwnerUnavailable);
        }
        let observed = match scanned {
            Ok(observed) => observed,
            Err(error) => {
                self.healthy = false;
                return Err(error);
            }
        };
        let final_check = (|| {
            if self
                .file
                .metadata()
                .map_err(|_| CellExecutionError::OwnerUnavailable)?
                .len()
                != self.length
                || self
                    .witness
                    .current()
                    .map_err(|_| CellExecutionError::OwnerUnavailable)?
                    != Some(expected_head)
            {
                return Err(CellExecutionError::CommitUncertain);
            }
            Ok(())
        })();
        if let Err(error) = final_check {
            self.healthy = false;
            return Err(error);
        }
        Ok(observed)
    }
}

fn capture_state(
    owner: &CellPartitionOwnerV1<CellGaussianKernelV1>,
    scope: &CellScopeV1,
    anchor: JournalAnchor,
    origin: GaussianOriginObservationV2,
) -> Result<GaussianRetainedStateV2, CellExecutionError> {
    let state = GaussianRetainedStateV2 {
        anchor,
        snapshot: owner.snapshot(scope)?,
        lineage: owner
            .gaussian_lineage(scope)?
            .ok_or(CellExecutionError::JournalCorrupt)?
            .clone(),
        origin,
    };
    state.check_origin()?;
    Ok(state)
}
