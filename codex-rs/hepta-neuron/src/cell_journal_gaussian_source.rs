//! Live Gaussian source material from the original locked CJ03 journal.
//! A full replay authenticates two complete checkpoints, not a caller's state.

use std::io::Read;
use std::io::Seek;
use std::io::SeekFrom;

use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use super::CellOwnerJournalV1;
use super::MAX_JOURNAL_BYTES;
use super::apply_frame;
use super::initial_owner;
use super::next_anchor;
use crate::AnchorWitnessStore;
use crate::CellCheckpointV1;
use crate::CellExecutionError;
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

// Two original return payloads and two complete 19,512-byte checkpoints.
// This bounds source material, not total replay heap or process cost.
const MAX_OUTPUT_MATERIAL_BYTES: usize = 2 * (MAX_FRAME_BYTES + CHECKPOINT_BYTES);

/// A complete committed Gaussian checkpoint at its original journal frame.
/// The snapshot's revision/epoch belong to this historical commit.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellGaussianCommittedCheckpointV1 {
    pub commit_frame_anchor: JournalAnchor,
    pub partition_snapshot: CellOwnerSnapshotV1<CellGaussianKernelV1>,
    pub receipt: CellGaussianReceiptV1,
}

/// Live-owner observation with the exact full-checkpoint predecessor.
/// Seed has no predecessor. Shared-journal adjacency and revision subtraction
/// never identify the numerical predecessor. These public values grant no
/// continuing freshness, parent-fence, migration, adoption or effect authority.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellWitnessedGaussianSourcePairV1 {
    pub journal_header_digest: Digest32,
    pub observed_current_head: JournalAnchor,
    pub current_writer_epoch: u64,
    pub current_revision: u64,
    pub current: CellGaussianCommittedCheckpointV1,
    pub predecessor: Option<CellGaussianCommittedCheckpointV1>,
}

impl<W: AnchorWitnessStore> CellOwnerJournalV1<W, CellGaussianKernelV1> {
    /// Export the requested current committed state and its linked t-1 state.
    /// Scans the whole bounded journal, including all subsequent frames, through
    /// the unchanged independent witness. Pending work in this partition rejects;
    /// other partitions' pending work is still replayed and preserved.
    ///
    /// Restores the file cursor on every scan exit. Malformed/stale requests do
    /// not fence; storage, replay or witness inconsistency does. No write, fsync,
    /// CAS, repair, worker dispatch or native replay occurs.
    pub fn witnessed_gaussian_source_pair(
        &mut self,
        scope: &CellScopeV1,
        operation: &StableId,
        semantic_digest: Digest32,
    ) -> Result<CellWitnessedGaussianSourcePairV1, CellExecutionError> {
        self.require_healthy()?;
        if self.owner.pending_inference(scope)?.is_some()
            || self.owner.pending_gaussian(scope)?.is_some()
        {
            return Err(CellExecutionError::InferencePending);
        }
        let live = self.owner.snapshot(scope)?;
        let live_lineage = self.owner.gaussian_lineage(scope)?.cloned();
        let spec = &self.specs[self.partition_index(scope)?];
        if live.definition_digest != spec.definition.semantic_digest()? {
            return Err(CellExecutionError::IncompatibleBundle);
        }
        let checkpoint = live
            .checkpoint
            .as_ref()
            .ok_or(CellExecutionError::OperationConflict)?;
        let current_digest = checkpoint.digest();
        let predecessor_digest = checkpoint.previous_checkpoint_digest();
        let expected_receipt = self
            .owner
            .gaussian_receipt(scope, operation, semantic_digest)?
            .ok_or(CellExecutionError::OperationConflict)?;
        if expected_receipt.disposition() != CellGaussianDispositionV1::Committed
            || expected_receipt.checkpoint_after() != current_digest
            || expected_receipt.checkpoint_before != predecessor_digest
        {
            return Err(CellExecutionError::OperationConflict);
        }
        let expected_head = self.head.ok_or(CellExecutionError::OperationConflict)?;
        let position = match self.file.stream_position() {
            Ok(position) => position,
            Err(_) => {
                self.healthy = false;
                return Err(CellExecutionError::OwnerUnavailable);
            }
        };
        let replayed = (|| {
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
            let mut predecessor = None;
            let mut material_bytes = 0_usize;
            while offset < bytes.len() {
                let size_bytes = bytes
                    .get(offset..offset + 4)
                    .ok_or(CellExecutionError::JournalCorrupt)?;
                let size = u32::from_be_bytes(
                    size_bytes
                        .try_into()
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
                let admission = if payload.first() == Some(&RETURN_TAG) {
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
                if let Some(admission) = admission
                    && let Some(receipt) = owner.gaussian_receipt(
                        scope,
                        &admission.input.operation_id,
                        admission.semantic_digest,
                    )?
                    && receipt.disposition() == CellGaussianDispositionV1::Committed
                {
                    let snapshot = owner.snapshot(scope)?;
                    let checkpoint = snapshot
                        .checkpoint
                        .as_ref()
                        .ok_or(CellExecutionError::JournalCorrupt)?;
                    let digest = checkpoint.digest();
                    if digest == current_digest || digest == predecessor_digest {
                        if admission.snapshot.revision.checked_add(1) != Some(snapshot.revision)
                            || receipt.checkpoint_after() != digest
                            || receipt.checkpoint_before != checkpoint.previous_checkpoint_digest()
                        {
                            return Err(CellExecutionError::JournalCorrupt);
                        }
                        material_bytes = material_bytes
                            .checked_add(payload.len() + checkpoint.bounded_encoded_bytes())
                            .filter(|bytes| *bytes <= MAX_OUTPUT_MATERIAL_BYTES)
                            .ok_or(CellExecutionError::CapacityExceeded)?;
                        let retained = CellGaussianCommittedCheckpointV1 {
                            commit_frame_anchor: anchor,
                            partition_snapshot: snapshot,
                            receipt,
                        };
                        let slot = if digest == current_digest {
                            &mut current
                        } else {
                            &mut predecessor
                        };
                        if slot.replace(retained).is_some() {
                            return Err(CellExecutionError::JournalCorrupt);
                        }
                    }
                }
                head = Some(anchor);
                offset = end;
            }
            if head != Some(expected_head)
                || owner.snapshot(scope)? != live
                || owner.gaussian_lineage(scope)? != live_lineage.as_ref()
                || owner.pending_inference(scope)?.is_some()
                || owner.pending_gaussian(scope)?.is_some()
            {
                return Err(CellExecutionError::CommitUncertain);
            }
            let current = current.ok_or(CellExecutionError::JournalCorrupt)?;
            if current.receipt != expected_receipt
                || current.partition_snapshot.checkpoint != live.checkpoint
                || current.partition_snapshot.definition_digest != live.definition_digest
                || current.partition_snapshot.source_frontier != live.source_frontier
                || current.partition_snapshot.writer_epoch != live.writer_epoch
                || current.partition_snapshot.revision > live.revision
            {
                return Err(CellExecutionError::JournalCorrupt);
            }
            match predecessor.as_ref() {
                None if predecessor_digest.is_zero()
                    && checkpoint.sequence() == 1
                    && checkpoint.numeric_frame().cursor() == 0 => {}
                Some(previous) => {
                    let previous_checkpoint = previous
                        .partition_snapshot
                        .checkpoint
                        .as_ref()
                        .ok_or(CellExecutionError::JournalCorrupt)?;
                    if previous_checkpoint.digest() != predecessor_digest
                        || previous_checkpoint.sequence().checked_add(1)
                            != Some(checkpoint.sequence())
                        || previous_checkpoint.numeric_frame().cursor().checked_add(1)
                            != Some(checkpoint.numeric_frame().cursor())
                        || previous_checkpoint.complete_model_digest()
                            != checkpoint.complete_model_digest()
                        || previous.partition_snapshot.definition_digest != live.definition_digest
                        || previous.partition_snapshot.source_frontier != live.source_frontier
                        || previous.partition_snapshot.writer_epoch != live.writer_epoch
                        || previous.commit_frame_anchor.sequence
                            >= current.commit_frame_anchor.sequence
                    {
                        return Err(CellExecutionError::JournalCorrupt);
                    }
                }
                None => return Err(CellExecutionError::JournalCorrupt),
            }
            Ok((current, predecessor))
        })();
        if self.file.seek(SeekFrom::Start(position)).is_err() {
            self.healthy = false;
            return Err(CellExecutionError::OwnerUnavailable);
        }
        let (current, predecessor) = match replayed {
            Ok(pair) => pair,
            Err(error) => {
                self.healthy = false;
                return Err(error);
            }
        };
        let final_observation = (|| {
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
        if let Err(error) = final_observation {
            self.healthy = false;
            return Err(error);
        }
        Ok(CellWitnessedGaussianSourcePairV1 {
            journal_header_digest: Digest32::of_bytes(&self.header),
            observed_current_head: expected_head,
            current_writer_epoch: live.writer_epoch,
            current_revision: live.revision,
            current,
            predecessor,
        })
    }
}
