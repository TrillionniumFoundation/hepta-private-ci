//! Compare the complete original scoped state after shared-suffix replay.
//! No public observation supplies or overwrites any of these private fields.

use super::CellPartitionOwnerV1;
use crate::CellExecutionError;
use crate::CellKernelV1;
use crate::CellScopeV1;

impl<K: CellKernelV1> CellPartitionOwnerV1<K> {
    pub(crate) fn check_gaussian_origin_replay(
        &self,
        replayed: &Self,
        scope: &CellScopeV1,
    ) -> Result<(), CellExecutionError> {
        let live = self
            .partitions
            .iter()
            .find(|p| &p.snapshot.scope == scope)
            .ok_or(CellExecutionError::ScopeMismatch)?;
        let cold = replayed
            .partitions
            .iter()
            .find(|p| &p.snapshot.scope == scope)
            .ok_or(CellExecutionError::ScopeMismatch)?;
        self.gaussian_lineage(scope)?;
        replayed.gaussian_lineage(scope)?;
        if live.pending.is_some()
            || live.gaussian_pending.is_some()
            || cold.pending.is_some()
            || cold.gaussian_pending.is_some()
        {
            return Err(CellExecutionError::InferencePending);
        }
        if live.snapshot != cold.snapshot
            || live.gaussian_lineage != cold.gaussian_lineage
            || live.gaussian_write_posture != cold.gaussian_write_posture
            || live.fence != cold.fence
            || live.external_gaussian != cold.external_gaussian
            || live.receipts != cold.receipts
            || live.gaussian_receipts != cold.gaussian_receipts
            || live.gaussian_failures != cold.gaussian_failures
        {
            return Err(CellExecutionError::CommitUncertain);
        }
        Ok(())
    }
}
