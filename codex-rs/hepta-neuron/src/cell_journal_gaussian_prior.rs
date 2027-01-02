//! A source-owned immutable calculation request; this is not an adoption API.

use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;

use super::CellOwnerJournalV1;
use super::CellWitnessedGaussianSourcePairV1;
use crate::AnchorWitnessStore;
use crate::CellExecutionError;
use crate::CellGaussianKernelV1;
use crate::CellScopeV1;
use crate::CellStateOwnerV1;
use crate::GaussianPriorMigrationRequestV1;

/// Prepared only by the live source journal. Clones retain a past observation;
/// every eventual selection, fence and target installation must recheck the
/// original owner. No numerical call or persistent write occurs here.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellGaussianPriorSourceV1 {
    migration_operation_id: StableId,
    observed: CellWitnessedGaussianSourcePairV1,
    request: GaussianPriorMigrationRequestV1,
}

impl CellGaussianPriorSourceV1 {
    pub fn migration_operation_id(&self) -> &StableId {
        &self.migration_operation_id
    }

    pub fn observed_source(&self) -> &CellWitnessedGaussianSourcePairV1 {
        &self.observed
    }

    pub fn numeric_request(&self) -> &GaussianPriorMigrationRequestV1 {
        &self.request
    }
}

impl<W: AnchorWitnessStore> CellOwnerJournalV1<W, CellGaussianKernelV1> {
    /// Bind the full current Gaussian checkpoint to one proposed prior model.
    /// The caller supplies candidate content, not a replacement owner snapshot.
    /// Target generation is distinct from cursor, revision and edit count.
    pub fn prepare_gaussian_prior_source(
        &mut self,
        scope: &CellScopeV1,
        source_operation_id: &StableId,
        source_semantic_digest: Digest32,
        migration_operation_id: StableId,
        new_model: &[u8],
        target_generation: Generation,
    ) -> Result<CellGaussianPriorSourceV1, CellExecutionError> {
        self.require_writable(scope)?;
        if migration_operation_id.as_str().len() > 1024
            || &migration_operation_id == source_operation_id
        {
            return Err(CellExecutionError::InvalidInput);
        }
        let observed = self.witnessed_gaussian_source_pair(
            scope,
            source_operation_id,
            source_semantic_digest,
        )?;
        let kernel = &self.specs[self.partition_index(scope)?].definition.native;
        let checkpoint = observed
            .current
            .partition_snapshot
            .checkpoint
            .as_ref()
            .ok_or(CellExecutionError::OperationConflict)?;
        if checkpoint.complete_model_digest() != kernel.complete_model_digest()
            || checkpoint.numeric_frame().generation() != kernel.generation().get()
        {
            return Err(CellExecutionError::IncompatibleBundle);
        }
        let request = GaussianPriorMigrationRequestV1::capture_numeric(
            kernel.model(),
            new_model,
            checkpoint.numeric_frame(),
            checkpoint.monotonic_micros(),
            target_generation.get(),
        )
        .map_err(|_| CellExecutionError::StateTransitionRejected)?;
        Ok(CellGaussianPriorSourceV1 {
            migration_operation_id,
            observed,
            request,
        })
    }
}
