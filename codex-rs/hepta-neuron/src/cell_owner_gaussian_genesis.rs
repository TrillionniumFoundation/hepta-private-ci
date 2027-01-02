//! An unissued genesis can be replayed but cannot become a writable owner.
//! No boolean setter or conversion to the original posture is provided.

use super::CellPartitionOwnerV1;
use super::GaussianWritePostureV1;
use super::RetainedGaussianLineageV1;
use crate::CellExecutionError;
use crate::CellKernelV1;

impl<K: CellKernelV1> CellPartitionOwnerV1<K> {
    pub(crate) fn install_unissued_gaussian_genesis(
        &mut self,
        checkpoints: &[K::Checkpoint],
        lineage: &RetainedGaussianLineageV1,
    ) -> Result<(), CellExecutionError> {
        self.check_fresh_genesis(checkpoints.len())?;
        if self.partitions.len() != 1 || !self.partitions[0].external_gaussian {
            return Err(CellExecutionError::IncompatibleBundle);
        }
        let checkpoint = checkpoints
            .first()
            .ok_or(CellExecutionError::JournalCorrupt)?;
        lineage.check_migration_checkpoint(checkpoint)?;
        // All validation and owned clones precede every state mutation.
        let checkpoint = checkpoint.clone();
        let lineage = lineage.clone();
        let partition = self
            .partitions
            .first_mut()
            .ok_or(CellExecutionError::JournalCorrupt)?;
        partition.snapshot.checkpoint = Some(checkpoint);
        partition.gaussian_lineage = Some(lineage);
        partition.gaussian_write_posture = GaussianWritePostureV1::UnissuedGenesis;
        partition.snapshot.revision = 1;
        Ok(())
    }
}
