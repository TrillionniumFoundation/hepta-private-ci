//! Bounded retained content. Its identity follows the already durable fence.
//! The unissued receipt cannot be returned as a Gaussian observation receipt.

use super::*;
use crate::cell_gaussian_checkpoint::GaussianMigrationCheckpointInputV1;
use crate::cell_journal_codec::MAX_FRAME_BYTES;
use crate::cell_journal_codec::Reader;
use crate::cell_journal_codec::put_digest;
use crate::cell_journal_codec::put_u64;

const PAYLOAD_MAGIC: &[u8; 8] = b"HPTAGU01";
const MAX_FENCE_BYTES: usize = 2_361;

#[derive(Clone, Debug, Eq, PartialEq)]
pub(crate) struct UnissuedGaussianMigrationReceiptV1 {
    pub(super) identity: Digest32,
    pub(super) proposal: Digest32,
    pub(super) source_fence: CellGaussianSourceFenceReceiptV1,
    source_checkpoint: CellGaussianCheckpointV1,
    source_lineage: RetainedGaussianLineageV1,
    pub(super) target_lineage: RetainedGaussianLineageV1,
    pub(super) target_checkpoint: Digest32,
}

impl UnissuedGaussianMigrationReceiptV1 {
    pub(crate) fn identity(&self) -> Digest32 {
        self.identity
    }

    pub(crate) fn lineage(&self) -> &RetainedGaussianLineageV1 {
        &self.target_lineage
    }

    pub(crate) fn source_fence(&self) -> &CellGaussianSourceFenceReceiptV1 {
        &self.source_fence
    }

    pub(crate) fn source_checkpoint(&self) -> &CellGaussianCheckpointV1 {
        &self.source_checkpoint
    }

    pub(crate) fn source_lineage(&self) -> &RetainedGaussianLineageV1 {
        &self.source_lineage
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub(crate) struct UnissuedGaussianMigrationPayloadV1 {
    pub(super) plan: UnissuedGaussianMigrationPlanV1,
    pub(super) checkpoint: CellGaussianCheckpointV1,
    pub(super) receipt: UnissuedGaussianMigrationReceiptV1,
    bytes: Box<[u8]>,
}

impl UnissuedGaussianMigrationPayloadV1 {
    /// The caller is the journal method that just re-entered the original
    /// source and rebuilt the complete plan. No external receipt entry exists.
    pub(super) fn capture_rechecked(
        plan: UnissuedGaussianMigrationPlanV1,
        fence: CellGaussianSourceFenceReceiptV1,
        partition_index: usize,
    ) -> Result<Self, CellExecutionError> {
        if fence.request != plan.fence_request {
            return Err(CellExecutionError::CommitConflict);
        }
        let fence_bytes =
            super::super::gaussian_fence_codec::encode(partition_index, &fence.request)?;
        if fence_bytes.len() > MAX_FENCE_BYTES {
            return Err(CellExecutionError::CapacityExceeded);
        }
        let checkpoint = CellGaussianCheckpointV1::capture_migrated_numeric(
            &GaussianMigrationCheckpointInputV1 {
                target: &plan.target.definition.native,
                target_body: plan.target.definition.bundle_digest,
                proposal: plan.fence_request.proposal_digest,
                source: &plan.source_checkpoint,
                request: &plan.request,
                reply: &plan.reply,
            },
        )?;
        let mut bytes = PAYLOAD_MAGIC.to_vec();
        put_u64(&mut bytes, plan.as_bytes().len() as u64);
        bytes.extend_from_slice(plan.as_bytes());
        put_u64(&mut bytes, fence_bytes.len() as u64);
        bytes.extend_from_slice(&fence_bytes);
        put_u64(&mut bytes, fence.fence_frame_anchor.sequence);
        put_digest(&mut bytes, fence.fence_frame_anchor.checkpoint_digest);
        bytes.extend_from_slice(checkpoint.retained_bytes());
        if bytes.len() > MAX_FRAME_BYTES {
            return Err(CellExecutionError::CapacityExceeded);
        }
        let identity = Digest32::of_bytes(&bytes);
        let target_lineage = plan.source_lineage.after_migration(
            checkpoint.digest(),
            plan.fence_request.migration_operation_id.clone(),
            plan.fence_request.proposal_digest,
            identity,
        )?;
        let receipt = UnissuedGaussianMigrationReceiptV1 {
            identity,
            proposal: plan.fence_request.proposal_digest,
            source_fence: fence,
            source_checkpoint: plan.source_checkpoint.clone(),
            source_lineage: plan.source_lineage.clone(),
            target_lineage,
            target_checkpoint: checkpoint.digest(),
        };
        Ok(Self {
            plan,
            checkpoint,
            receipt,
            bytes: bytes.into_boxed_slice(),
        })
    }

    pub(crate) fn identity(&self) -> Digest32 {
        self.receipt.identity
    }

    pub(crate) fn target(&self) -> &CellJournalPartitionV1<CellGaussianKernelV1> {
        &self.plan.target
    }

    pub(crate) fn checkpoint(&self) -> &CellGaussianCheckpointV1 {
        &self.checkpoint
    }

    pub(crate) fn receipt(&self) -> &UnissuedGaussianMigrationReceiptV1 {
        &self.receipt
    }

    pub(crate) fn source_lineage(&self) -> &RetainedGaussianLineageV1 {
        &self.plan.source_lineage
    }

    pub(crate) fn as_bytes(&self) -> &[u8] {
        &self.bytes
    }
}

/// Only select a bounded plan slice. All fields, including the apparent
/// retained fence/target state, are rebuilt from the live original owner and
/// compared as the whole canonical payload before any use.
pub(super) fn retained_plan(bytes: &[u8]) -> Result<&[u8], CellExecutionError> {
    if bytes.len() > MAX_FRAME_BYTES {
        return Err(CellExecutionError::JournalCorrupt);
    }
    let mut read = Reader(bytes);
    if &read.take::<8>()? != PAYLOAD_MAGIC {
        return Err(CellExecutionError::JournalCorrupt);
    }
    let plan_len = read.count(plan::MAX_PLAN_BYTES)?;
    let (plan, tail) = read
        .0
        .split_at_checked(plan_len)
        .ok_or(CellExecutionError::JournalCorrupt)?;
    read.0 = tail;
    let fence_len = read.count(MAX_FENCE_BYTES)?;
    let (_, tail) = read
        .0
        .split_at_checked(fence_len)
        .ok_or(CellExecutionError::JournalCorrupt)?;
    read.0 = tail;
    read.u64()?;
    read.digest()?;
    if read.0.len() != crate::cell_gaussian_checkpoint::CHECKPOINT_BYTES {
        return Err(CellExecutionError::JournalCorrupt);
    }
    Ok(plan)
}
