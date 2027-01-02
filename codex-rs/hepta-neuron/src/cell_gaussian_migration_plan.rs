//! Canonical unissued content, always reconstructed from the original owner.
//! No public DTO, current selection, clock-domain or worker permit is decoded.

use super::*;
use crate::cell_journal_codec::put_digest;
use crate::cell_journal_codec::put_id;
use crate::cell_journal_codec::put_u64;

pub(super) const MAX_PLAN_BYTES: usize = 65_536;

pub(super) struct ReplayedMigrationSourceV1 {
    pub scope: CellScopeV1,
    pub operation: StableId,
    pub semantic: Digest32,
    pub binding: CellGaussianSourceFenceBindingV1,
    pub checkpoint: CellGaussianCheckpointV1,
    pub lineage: RetainedGaussianLineageV1,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub(crate) struct UnissuedGaussianMigrationPlanV1 {
    pub(super) fence_request: CellGaussianSourceFenceRequestV1,
    pub(super) target: CellJournalPartitionV1<CellGaussianKernelV1>,
    pub(super) source_checkpoint: CellGaussianCheckpointV1,
    pub(super) source_lineage: RetainedGaussianLineageV1,
    pub(super) request: GaussianPriorMigrationRequestV1,
    pub(super) reply: GaussianPriorMigrationReplyV1,
    bytes: Box<[u8]>,
}

impl UnissuedGaussianMigrationPlanV1 {
    pub(super) fn capture(
        source: ReplayedMigrationSourceV1,
        target: CellJournalPartitionV1<CellGaussianKernelV1>,
        migration_operation: StableId,
        request: GaussianPriorMigrationRequestV1,
        reply: GaussianPriorMigrationReplyV1,
    ) -> Result<Self, CellExecutionError> {
        if source.operation.as_str().len() > 1024
            || migration_operation.as_str().len() > 1024
            || migration_operation == source.operation
        {
            return Err(CellExecutionError::InvalidInput);
        }
        source.lineage.check_checkpoint(&source.checkpoint)?;
        source.lineage.checked_next_edits()?;
        reply
            .verify_request(&request)
            .map_err(|_| CellExecutionError::ModelBindingMismatch)?;
        let lineage = source.lineage.binding_bytes()?;
        let mut bytes = b"HPTAGP01".to_vec();
        // This V1 is unissued material. There is deliberately no boolean that
        // can upgrade it to an authorization or a qualified numeric result.
        put_id(&mut bytes, &source.operation);
        put_id(&mut bytes, &migration_operation);
        for digest in [
            source.scope.digest(),
            source.semantic,
            source.binding.journal_header_digest,
            source.binding.observed_anchor.checkpoint_digest,
            source.binding.definition_digest,
            source.binding.source_frontier,
            source.binding.checkpoint_digest,
            Digest32::of_bytes(&super::super::header(std::slice::from_ref(&target))?),
        ] {
            put_digest(&mut bytes, digest);
        }
        for number in [
            source.binding.observed_anchor.sequence,
            source.binding.writer_epoch,
            source.binding.revision,
            lineage.len() as u64,
        ] {
            put_u64(&mut bytes, number);
        }
        bytes.extend_from_slice(&lineage);
        bytes.extend_from_slice(source.checkpoint.retained_bytes());
        bytes.extend_from_slice(request.as_bytes());
        bytes.extend_from_slice(reply.as_bytes());
        if bytes.len() > MAX_PLAN_BYTES {
            return Err(CellExecutionError::CapacityExceeded);
        }
        let fence_request = CellGaussianSourceFenceRequestV1 {
            scope: source.scope,
            source_operation_id: source.operation,
            source_semantic_digest: source.semantic,
            migration_operation_id: migration_operation,
            expected_source: source.binding,
            proposal_digest: Digest32::of_bytes(&bytes),
        };
        fence_request.validate()?;
        Ok(Self {
            fence_request,
            target,
            source_checkpoint: source.checkpoint,
            source_lineage: source.lineage,
            request,
            reply,
            bytes: bytes.into_boxed_slice(),
        })
    }

    pub(crate) fn as_bytes(&self) -> &[u8] {
        &self.bytes
    }

    /// A source-only fence request. Even its successful durable ACK grants no
    /// right to install or activate this unissued target.
    pub(crate) fn source_fence_request(&self) -> &CellGaussianSourceFenceRequestV1 {
        &self.fence_request
    }
}

pub(super) fn retained_reply(
    bytes: &[u8],
    request: &GaussianPriorMigrationRequestV1,
) -> Result<GaussianPriorMigrationReplyV1, CellExecutionError> {
    let start = bytes
        .len()
        .checked_sub(GAUSSIAN_PRIOR_MIGRATION_OUTPUT_BYTES_V1)
        .filter(|_| bytes.len() <= MAX_PLAN_BYTES)
        .ok_or(CellExecutionError::JournalCorrupt)?;
    request
        .decode_output(&bytes[start..])
        .map_err(|_| CellExecutionError::JournalCorrupt)
}
