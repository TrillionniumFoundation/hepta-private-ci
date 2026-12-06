use super::SparseCheckpoint;
use crate::CellStateSplitChildV1;
use crate::CellStateSplitError;
use crate::CellStateSplitPlanV1;
use crate::cell_split::build_child_state_v1;

impl SparseCheckpoint {
    /// Project this committed checkpoint into deterministic child state
    /// snapshots. This is deliberately a pure migration payload: it does not
    /// mutate the journal, publish a witness, or grant runtime authority.
    pub fn split_state_v1(
        &self,
        plan: &CellStateSplitPlanV1,
    ) -> Result<Vec<CellStateSplitChildV1>, CellStateSplitError> {
        if self.calculate_digest() != self.digest {
            return Err(CellStateSplitError::InvalidCheckpoint);
        }
        plan.validate_dimensions(self.temporal.len(), self.activation.len())?;
        (0..plan.child_count())
            .map(|child_index| {
                build_child_state_v1(
                    plan,
                    child_index,
                    self.digest,
                    self.config,
                    self.scope,
                    self.objective,
                    self.body,
                    self.sequence,
                    &self.temporal,
                    &self.activation,
                    &self.activity,
                    &self.threshold,
                    &self.eligibility,
                )
            })
            .collect()
    }
}
