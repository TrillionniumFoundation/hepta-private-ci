//! Exact action-time Sparse eligibility under the same current Cell lineage.
//! This observation grants neither mutation permission nor outcome authenticity.

use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;

use super::CellHistoricalCheckpointQueryV1;
use super::CellOwnerJournalV1;
use crate::AnchorWitnessStore;
use crate::CellCheckpointV1;
use crate::CellExecutionError;
use crate::CellKernelV1;
use crate::CellStateOwnerV1;
use crate::EligibilityTraceSampleV1;
use crate::JournalAnchor;

/// Owner-created action binding. Cloning it preserves historical data only;
/// consumers must re-read the original owner at each proposal admission.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellPlasticityActionV1 {
    action_subject_digest: Digest32,
    eligibility_digest: Digest32,
    objective_digest: Digest32,
    weights_digest: Digest32,
    generation: Generation,
    observed_current_head: JournalAnchor,
    eligibility: EligibilityTraceSampleV1,
}

impl CellPlasticityActionV1 {
    /// Stable NDU subject for this exact historical Cell action, not its latest head.
    pub fn action_subject_digest(&self) -> Digest32 {
        self.action_subject_digest
    }

    pub fn eligibility_digest(&self) -> Digest32 {
        self.eligibility_digest
    }

    pub fn objective_digest(&self) -> Digest32 {
        self.objective_digest
    }

    /// Effective composed weights declared by the original admitted definition.
    pub fn weights_digest(&self) -> Digest32 {
        self.weights_digest
    }

    pub fn generation(&self) -> Generation {
        self.generation
    }

    pub fn observed_current_head(&self) -> JournalAnchor {
        self.observed_current_head
    }

    pub fn eligibility(&self) -> &EligibilityTraceSampleV1 {
        &self.eligibility
    }
}

impl<W: AnchorWitnessStore, K: CellKernelV1> CellOwnerJournalV1<W, K> {
    /// Re-read one action through this live original owner. The complete journal
    /// suffix and independent witness are checked by `witnessed_history`.
    /// A later revision may exist, but reset/frontier/definition changes or a
    /// parent fence prevent use under a different current lineage. Pending work
    /// does not replace the old eligibility and this read cannot adopt a model.
    /// Only actual Sparse checkpoints (including typed wrappers) are accepted.
    pub fn witnessed_plasticity_action(
        &mut self,
        query: &CellHistoricalCheckpointQueryV1,
    ) -> Result<CellPlasticityActionV1, CellExecutionError> {
        let history = self.witnessed_sparse_eligibility_history(std::slice::from_ref(query))?;
        let entry = history
            .entries()
            .first()
            .ok_or(CellExecutionError::OperationConflict)?;
        let source = entry.source();
        let historical = &source.partition_snapshot;
        let current = self.snapshot(&query.scope)?;
        let definition = &self.specs[self.partition_index(&query.scope)?].definition;
        if current.definition_digest != historical.definition_digest
            || current.source_frontier != historical.source_frontier
            || current.writer_epoch != historical.writer_epoch
            || current.revision < historical.revision
            || historical.definition_digest != definition.semantic_digest()?
        {
            return Err(CellExecutionError::StaleSource);
        }
        if self.parent_fence_receipt(&query.scope)?.is_some() {
            return Err(CellExecutionError::PartitionFenced);
        }
        let checkpoint = historical
            .checkpoint
            .clone()
            .ok_or(CellExecutionError::CommitConflict)?
            .into_sparse_checkpoint()?;
        let mut bytes = b"hepta.cell.plasticity-action.v1\0".to_vec();
        for digest in [
            history.journal_header_digest(),
            source.commit_frame_anchor.checkpoint_digest,
            historical.scope.digest(),
            historical.definition_digest,
            historical.source_frontier,
            source.receipt.operation_digest,
            source.receipt.semantic_request_digest,
            checkpoint.digest(),
        ] {
            bytes.extend_from_slice(digest.as_array());
        }
        for value in [
            source.commit_frame_anchor.sequence,
            historical.writer_epoch,
            historical.revision,
            entry.checkpoint_monotonic_micros(),
        ] {
            bytes.extend_from_slice(&value.to_be_bytes());
        }
        let action_subject_digest = Digest32::of_bytes(&bytes);
        let mut bytes = b"hepta.cell.historical-sparse-eligibility.v1\0".to_vec();
        bytes.extend_from_slice(action_subject_digest.as_array());
        bytes.extend_from_slice(checkpoint.digest().as_array());
        bytes.extend_from_slice(&(checkpoint.eligibility_q24().len() as u64).to_be_bytes());
        for value in checkpoint.eligibility_q24() {
            bytes.extend_from_slice(&value.to_be_bytes());
        }
        Ok(CellPlasticityActionV1 {
            action_subject_digest,
            eligibility_digest: Digest32::of_bytes(&bytes),
            objective_digest: checkpoint.objective_digest(),
            weights_digest: definition.runtime.weights_digest,
            generation: definition.runtime.generation,
            observed_current_head: history.observed_current_head(),
            eligibility: entry.eligibility().clone(),
        })
    }
}
