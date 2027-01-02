//! Freeze a current Gaussian source for an explicitly separate fresh target.
//! Host artifact/withdrawal checks, target opening and routing remain external.

use super::*;
use crate::CellCheckpointV1;
use crate::CellGaussianFenceSourceV1;
use crate::CellGaussianFreshSeedBindingV1;
use crate::CellGaussianFreshSeedPlanV1;
use crate::CellGaussianFreshSeedTargetV1;
use crate::CellGaussianKernelV1;
use crate::CellGaussianSourceFenceReceiptV1;
use crate::CellGaussianSourceFenceRequestV1;
use crate::cell_gaussian_fence::GaussianSourceFenceRecordV1;

fn plan(
    observed: CellWitnessedGaussianCheckpointV1,
    migration_operation_id: StableId,
    target: CellGaussianFreshSeedTargetV1,
) -> Result<CellGaussianFreshSeedPlanV1, CellExecutionError> {
    let snapshot = &observed.partition_snapshot;
    let checkpoint = snapshot
        .checkpoint
        .as_ref()
        .ok_or(CellExecutionError::CommitConflict)?;
    let spec = &target.partition;
    if migration_operation_id.as_str().len() > 1024
        || observed.receipt.operation_id().as_str().len() > 1024
        || target.objective_digest.is_zero()
        || spec.scope == snapshot.scope
        || spec.scope.agent_id != snapshot.scope.agent_id
        || spec.scope.principal_digest != snapshot.scope.principal_digest
    {
        return Err(CellExecutionError::InvalidInput);
    }
    // Reuse the existing complete-definition admission checks without opening
    // a target journal or installing any source checkpoint.
    let mut validator = CellPartitionOwnerV1::new(1, 1)?;
    validator.admit(
        spec.scope.clone(),
        &spec.definition,
        spec.source_frontier,
        spec.writer_epoch,
    )?;
    let record = GaussianSourceFenceRecordV1 {
        migration_operation_id,
        source: CellGaussianFenceSourceV1 {
            operation_id: observed.receipt.operation_id().clone(),
            request_digest: observed.receipt.semantic_digest(),
            journal_header_digest: observed.journal_header_digest,
            observed_anchor: observed.shared_frame_anchor,
            scope_digest: snapshot.scope.digest(),
            definition_digest: snapshot.definition_digest,
            source_frontier: snapshot.source_frontier,
            writer_epoch: snapshot.writer_epoch,
            revision: snapshot.revision,
            checkpoint_digest: checkpoint.digest(),
            complete_model_digest: checkpoint.complete_model_digest(),
        },
        target: CellGaussianFreshSeedBindingV1 {
            scope_digest: spec.scope.digest(),
            definition_digest: spec.definition.semantic_digest()?,
            complete_model_digest: spec.definition.native.complete_model_digest(),
            source_frontier: spec.source_frontier,
            writer_epoch: spec.writer_epoch,
            objective_digest: target.objective_digest,
        },
    };
    record.bounded_fields()?;
    Ok(CellGaussianFreshSeedPlanV1 { record, target })
}

impl<W: AnchorWitnessStore> CellOwnerJournalV1<W, CellGaussianKernelV1> {
    /// Capture a shadow plan from the actual current typed Gaussian source.
    /// The complete target definition is validated and bound, but no target is
    /// created or authorized. A changed model starts with a new Seed; retaining
    /// or transforming the old posterior is outside this API.
    pub fn prepare_gaussian_fresh_seed(
        &self,
        scope: &CellScopeV1,
        source_operation: &StableId,
        source_request_digest: Digest32,
        migration_operation: StableId,
        target: CellGaussianFreshSeedTargetV1,
    ) -> Result<CellGaussianFreshSeedPlanV1, CellExecutionError> {
        self.require_writable(scope)?;
        plan(
            self.witnessed_gaussian_checkpoint(scope, source_operation, source_request_digest)?,
            migration_operation,
            target,
        )
    }

    /// Persist one typed source fence. Exact cold retries require the original
    /// full target and plan identity. The original monotonic clock, fresh host
    /// permission and withdrawal checks remain required for later target use.
    /// This does not erase source-model data or move its numerical state.
    pub fn fence_gaussian_fresh_seed(
        &mut self,
        request: CellGaussianSourceFenceRequestV1,
    ) -> Result<
        (
            CellGaussianFreshSeedPlanV1,
            CellGaussianSourceFenceReceiptV1,
        ),
        CellExecutionError,
    > {
        self.require_healthy()?;
        if request.expected_plan_digest.is_zero() {
            return Err(CellExecutionError::InvalidInput);
        }
        let index = self.partition_index(&request.scope)?;
        let retained = self
            .owner
            .retained_gaussian_source_fence(&request.scope)?
            .cloned();
        let mut observed = self.witnessed_gaussian_checkpoint(
            &request.scope,
            &request.source_operation_id,
            request.source_request_digest,
        )?;
        if let Some(fence) = &retained {
            // Authenticated replay supplies this historical source observation;
            // caller-fabricated observations are never accepted by this method.
            observed.shared_frame_anchor = fence.record.source.observed_anchor;
        }
        let plan = plan(observed, request.migration_operation_id, request.target)?;
        if plan.identity() != request.expected_plan_digest {
            return Err(CellExecutionError::CommitConflict);
        }
        if let Some(fence) = retained {
            if fence.record != plan.record {
                return Err(CellExecutionError::OperationConflict);
            }
        } else {
            let record = &plan.record;
            if Some(record.source.observed_anchor) != self.head {
                return Err(CellExecutionError::CommitConflict);
            }
            let payload = super::gaussian_fence_codec::encode(index, record)?;
            let anchor = next_anchor(&self.header, self.head, &payload)?;
            self.owner.check_gaussian_source_fence(
                &request.scope,
                &self.specs[index].definition,
                record,
                anchor,
            )?;
            self.check_reserved_capacity(payload.len(), self.owner.pending_record_reservations())?;
            self.persist(payload)?;
            if let Err(error) = self.owner.install_gaussian_source_fence(
                &request.scope,
                &self.specs[index].definition,
                record.clone(),
                anchor,
            ) {
                self.healthy = false;
                return Err(error);
            }
        }
        match self.gaussian_source_fence_receipt(&request.scope) {
            Ok(Some(receipt)) => Ok((plan, receipt)),
            Ok(None) => {
                self.healthy = false;
                Err(CellExecutionError::JournalCorrupt)
            }
            Err(error) => {
                self.healthy = false;
                Err(error)
            }
        }
    }

    /// Read original typed fence bytes under the current independent witness.
    /// A public receipt is DENY_ALL and cannot authorize an installed target.
    pub fn gaussian_source_fence_receipt(
        &self,
        scope: &CellScopeV1,
    ) -> Result<Option<CellGaussianSourceFenceReceiptV1>, CellExecutionError> {
        self.require_gaussian_current()?;
        Ok(self
            .owner
            .retained_gaussian_source_fence(scope)?
            .map(|f| f.receipt(scope)))
    }
}
