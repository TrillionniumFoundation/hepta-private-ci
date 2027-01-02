//! Read mechanical Pair value from this run's original current witnessed state.
//! No checkpoint supplied by a caller can stand in for the retained owner.

use super::*;
use crate::CellCheckpointV1;
use crate::PhasePairGateAdviceV1;
use crate::PhasePairGateValueHeadV1;

impl<W: AnchorWitnessStore, K: CellKernelV1> CellPopulationRunV1<W, K> {
    /// Bind value advice to this exact operation's current committed checkpoint.
    /// Pending, superseded, reset, mismatched and unwitnessed states are refused
    /// through the existing owner. Mixed and role wrappers retain the same Pair
    /// state; another kernel cannot be reinterpreted as Pair.
    ///
    /// The host supplies its actual clock epoch and time. The existing head
    /// requires that time to equal the checkpoint observation time; this method
    /// neither advances state nor rewrites a timestamp to make stale state fresh.
    /// The witness read is a point-in-time observation, not continuing freshness
    /// or permission to dispatch an effect. Head selection remains host-owned.
    pub fn current_phase_pair_value(
        &self,
        input: &CellStepInputV1,
        head: &PhasePairGateValueHeadV1,
        clock_epoch: Digest32,
        now_micros: u64,
    ) -> Result<PhasePairGateAdviceV1, CellExecutionError> {
        let definition = &self.specs[self.partition_index(&input.scope)?].definition;
        let request = canonical_cell_step_request_digest_v1(definition, input)?;
        let observed = self.witnessed_checkpoint(&input.scope, &input.operation_id, request)?;
        let checkpoint = observed
            .partition_snapshot
            .checkpoint
            .as_ref()
            .ok_or(CellExecutionError::CommitConflict)?;
        head.advise(
            checkpoint.as_phase_pair_checkpoint()?,
            clock_epoch,
            now_micros,
        )
    }

    /// Reacquire this owner's current state before consuming previously observed
    /// advice. This checks the full output and identity; it does not acquire a
    /// lease, settle a budget or turn an Act recommendation into authority.
    pub fn revalidate_current_phase_pair_value(
        &self,
        input: &CellStepInputV1,
        head: &PhasePairGateValueHeadV1,
        advice: &PhasePairGateAdviceV1,
        clock_epoch: Digest32,
        now_micros: u64,
    ) -> Result<(), CellExecutionError> {
        if *advice != self.current_phase_pair_value(input, head, clock_epoch, now_micros)? {
            return Err(CellExecutionError::StateTransitionRejected);
        }
        Ok(())
    }
}
