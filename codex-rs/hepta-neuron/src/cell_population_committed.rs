//! Opaque observation minted only by the original population's live writer.

use super::CellPopulationRunV1;
use crate::AnchorWitnessStore;
use crate::CellCandidateKindV1;
use crate::CellDefinitionV1;
use crate::CellExecutionError;
use crate::CellKernelV1;
use crate::CellStepInputV1;
use crate::CellWitnessedCheckpointV1;
use crate::canonical_cell_step_request_digest_v1;
use codex_hepta_types::StableId;

/// One exact input and current committed checkpoint observed through the same
/// witnessed writer. Unlike the public data export, this value has no public
/// constructor, mutation, deserialization or Clone. It is a readback fact, not
/// continuing freshness, source admission, model authority or an effect grant.
#[derive(Debug)]
pub struct CellPopulationCommittedStepV1 {
    input: CellStepInputV1,
    witnessed: CellWitnessedCheckpointV1,
    allowed_action_ids: Vec<StableId>,
}

impl CellPopulationCommittedStepV1 {
    pub fn input(&self) -> &CellStepInputV1 {
        &self.input
    }

    pub fn witnessed(&self) -> &CellWitnessedCheckpointV1 {
        &self.witnessed
    }

    pub fn allowed_action_ids(&self) -> &[StableId] {
        &self.allowed_action_ids
    }
}

impl<W: AnchorWitnessStore> CellPopulationRunV1<W> {
    /// Read only a current commit from this original writer. The complete
    /// semantic input is checked under this run's frozen definition table.
    /// The existing export checks the current checkpoint, absence of pending
    /// work and the independent witness before constructing this opaque fact.
    /// Older history remains available through recover_step, but cannot be
    /// relabeled as a current neural state by this operation.
    pub fn observe_current_commit(
        &self,
        input: &CellStepInputV1,
    ) -> Result<CellPopulationCommittedStepV1, CellExecutionError> {
        let index = self.partition_index(&input.scope)?;
        let semantic = canonical_cell_step_request_digest_v1(&self.specs[index].definition, input)?;
        let witnessed =
            self.journal
                .witnessed_checkpoint(&input.scope, &input.operation_id, semantic)?;
        Ok(CellPopulationCommittedStepV1 {
            input: input.clone(),
            witnessed,
            allowed_action_ids: allowed_action_ids(&self.specs[index].definition, input),
        })
    }
}

pub(super) fn allowed_action_ids<K: CellKernelV1>(
    definition: &CellDefinitionV1<K>,
    input: &CellStepInputV1,
) -> Vec<StableId> {
    let mut ids: Vec<_> = definition
        .candidates
        .iter()
        .filter(|candidate| candidate.kind == CellCandidateKindV1::Action)
        .filter(|candidate| {
            input
                .candidates
                .iter()
                .any(|mask| mask.allowed && mask.candidate_id == candidate.candidate_id)
        })
        .map(|candidate| candidate.candidate_id.clone())
        .collect();
    ids.sort();
    ids
}
