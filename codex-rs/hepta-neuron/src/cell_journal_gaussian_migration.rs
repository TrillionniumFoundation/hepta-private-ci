//! Source-owned, explicitly unissued prior-migration material.
//! No active target opener, worker execution or clock/selection issuer exists.

use super::CellJournalPartitionV1;
use super::CellOwnerJournalV1;
use crate::AnchorWitnessStore;
use crate::CellCheckpointV1;
use crate::CellDefinitionV1;
use crate::CellExecutionError;
use crate::CellGaussianCheckpointV1;
use crate::CellGaussianKernelV1;
use crate::CellGaussianSourceFenceBindingV1;
use crate::CellGaussianSourceFenceReceiptV1;
use crate::CellGaussianSourceFenceRequestV1;
use crate::CellOwnerSnapshotV1;
use crate::CellScopeV1;
use crate::CellStateOwnerV1;
use crate::GAUSSIAN_PRIOR_MIGRATION_OUTPUT_BYTES_V1;
use crate::GaussianPriorMigrationReplyV1;
use crate::GaussianPriorMigrationRequestV1;
use crate::cell_owner::RetainedGaussianLineageV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

#[path = "cell_gaussian_migration_payload.rs"]
mod payload;
#[path = "cell_gaussian_migration_plan.rs"]
mod plan;
pub(crate) use payload::UnissuedGaussianMigrationPayloadV1;
pub(crate) use payload::UnissuedGaussianMigrationReceiptV1;
pub(crate) use plan::UnissuedGaussianMigrationPlanV1;

impl<W: AnchorWitnessStore> CellOwnerJournalV1<W, CellGaussianKernelV1> {
    /// Reads the whole original suffix and its current witness. The reply is
    /// bound content only, deliberately not an admitted arithmetic result.
    pub(crate) fn prepare_unissued_gaussian_migration(
        &mut self,
        scope: &CellScopeV1,
        source_operation: &StableId,
        source_semantic: Digest32,
        migration_operation: StableId,
        target: CellJournalPartitionV1<CellGaussianKernelV1>,
        reply: &GaussianPriorMigrationReplyV1,
    ) -> Result<UnissuedGaussianMigrationPlanV1, CellExecutionError> {
        let binding =
            self.gaussian_source_fence_binding(scope, source_operation, source_semantic)?;
        let (source, request) = self.replayed_migration_source(
            scope,
            source_operation,
            source_semantic,
            binding,
            &target,
        )?;
        let result = UnissuedGaussianMigrationPlanV1::capture(
            source,
            target,
            migration_operation,
            request,
            reply.clone(),
        )?;
        self.require_gaussian_current()?;
        Ok(result)
    }

    /// Rebuild the plan from this original owner after its durable fence.
    /// A cloned request/receipt or equal checkpoint alone is insufficient.
    pub(crate) fn retain_unissued_gaussian_migration(
        &mut self,
        plan: &UnissuedGaussianMigrationPlanV1,
    ) -> Result<UnissuedGaussianMigrationPayloadV1, CellExecutionError> {
        let fence = self
            .gaussian_source_fence_receipt(&plan.fence_request.scope)?
            .ok_or(CellExecutionError::PartitionFenced)?;
        if fence.request != plan.fence_request {
            return Err(CellExecutionError::CommitConflict);
        }
        let (source, request) = self.replayed_migration_source(
            &fence.request.scope,
            &fence.request.source_operation_id,
            fence.request.source_semantic_digest,
            fence.request.expected_source,
            &plan.target,
        )?;
        let rebuilt = UnissuedGaussianMigrationPlanV1::capture(
            source,
            plan.target.clone(),
            fence.request.migration_operation_id.clone(),
            request,
            plan.reply.clone(),
        )?;
        if &rebuilt != plan {
            return Err(CellExecutionError::CommitConflict);
        }
        let index = self.partition_index(&fence.request.scope)?;
        let result =
            UnissuedGaussianMigrationPayloadV1::capture_rechecked(rebuilt, fence.clone(), index)?;
        if self
            .gaussian_source_fence_receipt(&fence.request.scope)?
            .as_ref()
            != Some(&fence)
        {
            return Err(CellExecutionError::CommitUncertain);
        }
        Ok(result)
    }

    /// Existing bytes never supply E, source state or a fence capability.
    /// No writes/repair/native call occur, even on a malformed retained frame.
    pub(crate) fn decode_unissued_gaussian_migration(
        &mut self,
        target: CellJournalPartitionV1<CellGaussianKernelV1>,
        bytes: &[u8],
    ) -> Result<UnissuedGaussianMigrationPayloadV1, CellExecutionError> {
        let retained = payload::retained_plan(bytes)?;
        let fence = self
            .gaussian_source_fence_receipt(&target.scope)?
            .ok_or(CellExecutionError::PartitionFenced)?;
        let (source, request) = self.replayed_migration_source(
            &fence.request.scope,
            &fence.request.source_operation_id,
            fence.request.source_semantic_digest,
            fence.request.expected_source,
            &target,
        )?;
        let reply = plan::retained_reply(retained, &request)?;
        let plan = UnissuedGaussianMigrationPlanV1::capture(
            source,
            target,
            fence.request.migration_operation_id.clone(),
            request,
            reply,
        )?;
        if plan.as_bytes() != retained || plan.fence_request != fence.request {
            return Err(CellExecutionError::JournalCorrupt);
        }
        let result = self.retain_unissued_gaussian_migration(&plan)?;
        if result.as_bytes() != bytes {
            return Err(CellExecutionError::JournalCorrupt);
        }
        Ok(result)
    }

    fn replayed_migration_source(
        &mut self,
        scope: &CellScopeV1,
        operation: &StableId,
        semantic: Digest32,
        binding: CellGaussianSourceFenceBindingV1,
        target: &CellJournalPartitionV1<CellGaussianKernelV1>,
    ) -> Result<
        (
            plan::ReplayedMigrationSourceV1,
            GaussianPriorMigrationRequestV1,
        ),
        CellExecutionError,
    > {
        let observed = self.witnessed_gaussian_source_pair(scope, operation, semantic)?;
        let snapshot = self.owner.snapshot(scope)?;
        let source = &self.specs[self.partition_index(scope)?];
        let checkpoint = snapshot
            .checkpoint
            .as_ref()
            .ok_or(CellExecutionError::OperationConflict)?;
        let lineage = self
            .owner
            .gaussian_lineage(scope)?
            .ok_or(CellExecutionError::JournalCorrupt)?
            .clone();
        if binding.journal_header_digest != observed.journal_header_digest
            || binding.definition_digest != snapshot.definition_digest
            || binding.source_frontier != snapshot.source_frontier
            || binding.writer_epoch != snapshot.writer_epoch
            || binding.revision != snapshot.revision
            || binding.checkpoint_digest != checkpoint.digest()
        {
            return Err(CellExecutionError::CommitConflict);
        }
        validate_target(&source.definition, &snapshot, target)?;
        let request = GaussianPriorMigrationRequestV1::capture_numeric(
            source.definition.native.model(),
            target.definition.native.model(),
            checkpoint.numeric_frame(),
            checkpoint.monotonic_micros(),
            target.definition.native.generation().get(),
        )
        .map_err(|_| CellExecutionError::ModelBindingMismatch)?;
        let source = plan::ReplayedMigrationSourceV1 {
            scope: scope.clone(),
            operation: operation.clone(),
            semantic,
            binding,
            checkpoint: checkpoint.clone(),
            lineage,
        };
        Ok((source, request))
    }
}

fn validate_target(
    source: &CellDefinitionV1<CellGaussianKernelV1>,
    current: &CellOwnerSnapshotV1<CellGaussianKernelV1>,
    target: &CellJournalPartitionV1<CellGaussianKernelV1>,
) -> Result<(), CellExecutionError> {
    if target.scope != current.scope
        || target.source_frontier != current.source_frontier
        || current.writer_epoch.checked_add(1) != Some(target.writer_epoch)
    {
        return Err(CellExecutionError::ScopeMismatch);
    }
    source
        .native
        .check_prior_successor(&target.definition.native)?;
    target.definition.semantic_digest()?;
    let mut expected = source.clone();
    expected.bundle_digest = target.definition.bundle_digest;
    expected.native = target.definition.native.clone();
    expected.runtime.generation = target.definition.native.generation();
    expected.runtime.calibration.generation = target.definition.native.generation();
    expected.runtime.head_digest = target.definition.native.complete_model_digest();
    expected.runtime.weights_digest = target.definition.native.complete_model_digest();
    expected.runtime.native_config_digest = target.definition.native.digest();
    if expected != target.definition {
        return Err(CellExecutionError::IncompatibleBundle);
    }
    Ok(())
}
