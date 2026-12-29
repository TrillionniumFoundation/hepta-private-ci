//! Unforgeable neural-stage input from one actual owned Objective/NDU prefix.

use codex_hepta_neuron::CellPopulationCommittedStepV1;
use codex_hepta_neuron::CellStepInputV1;

use super::*;

/// Produced only by the original continuation. This non-cloneable request binds
/// its actual predecessor, legal candidates and absolute cutoff. It is data for
/// a host-owned execution, never source admission or model/effect authority.
pub struct CanonicalNeuralRequestV1 {
    input: CanonicalPortInputV1,
    candidate_ids: Vec<StableId>,
    deadline: Instant,
}

impl<P: CanonicalOwnerPortsV1, O: CanonicalFreshnessOracleV1> CanonicalOwnedNduPrefixV1<P, O> {
    pub fn neural_request(
        &mut self,
    ) -> Result<CanonicalNeuralRequestV1, CanonicalIntelligenceError> {
        let input = self.neural_input()?;
        let mut candidate_ids: Vec<_> = self
            .prefix
            .legal
            .candidates
            .iter()
            .map(|candidate| candidate.candidate_id.clone())
            .collect();
        candidate_ids.sort();
        Ok(CanonicalNeuralRequestV1 {
            input,
            candidate_ids,
            deadline: self.window.neural,
        })
    }
}

impl CanonicalNeuralRequestV1 {
    pub fn run_id(&self) -> &StableId {
        &self.input.run_id
    }
    pub fn objective_digest(&self) -> Digest32 {
        self.input.objective_digest
    }
    pub fn ndu_digest(&self) -> Digest32 {
        self.input.predecessor_digest
    }
    pub fn deadline(&self) -> Instant {
        self.deadline
    }

    /// Check the exact opaque preparation before native execution. Every
    /// canonical candidate must be allowed; every allowed Cell action must
    /// occur in the canonical set. Internal abstain/slow-path slots may also
    /// exist in the Cell and may be explicit canonical candidates.
    pub fn require_prepared(
        &self,
        input: &CellStepInputV1,
        action_candidate_ids: &[StableId],
    ) -> Result<(), CanonicalIntelligenceError> {
        remaining(self.deadline, CanonicalStageV1::NeuralSignalCollected)?;
        if input.scope.run_id != self.input.run_id
            || input.objective_digest != self.input.objective_digest
        {
            return Err(CanonicalIntelligenceError::InvalidSnapshot(
                "Cell neural run binding",
            ));
        }
        if input.ndu_snapshot_digest != self.input.predecessor_digest {
            return Err(CanonicalIntelligenceError::PredecessorMismatch);
        }
        if self.candidate_ids.iter().any(|candidate| {
            !input
                .candidates
                .iter()
                .any(|mask| mask.allowed && &mask.candidate_id == candidate)
        }) || action_candidate_ids
            .iter()
            .any(|candidate| self.candidate_ids.binary_search(candidate).is_err())
        {
            return Err(CanonicalIntelligenceError::InvalidCandidateSet(
                "Cell neural projection",
            ));
        }
        Ok(())
    }

    /// Only an opaque original-writer observation can enter this conversion.
    /// Public checkpoint/receipt structures and arbitrary hashes are not
    /// accepted. The following continuation still rechecks all current owners.
    pub fn committed_cell_receipt(
        self,
        committed: CellPopulationCommittedStepV1,
    ) -> Result<CanonicalPortReceiptV1, CanonicalIntelligenceError> {
        self.require_prepared(committed.input(), committed.allowed_action_ids())?;
        let observed = committed.witnessed();
        let receipt = &observed.receipt;
        if receipt.deadline_exceeded {
            return Err(CanonicalIntelligenceError::ContinuationDeadline(
                CanonicalStageV1::NeuralSignalCollected,
            ));
        }
        if receipt.authority.grants_any() {
            return Err(CanonicalIntelligenceError::AuthorityWidening);
        }
        if observed.partition_snapshot.scope != committed.input().scope
            || observed.partition_snapshot.source_frontier != committed.input().source_frontier
            || observed
                .partition_snapshot
                .checkpoint
                .as_ref()
                .is_none_or(|state| state.digest() != receipt.checkpoint_after)
        {
            return Err(CanonicalIntelligenceError::SnapshotMismatch);
        }
        Ok(CanonicalPortReceiptV1 {
            stage: self.input.stage,
            producer: StableId::new("neuron.runtime")
                .map_err(|_| CanonicalIntelligenceError::ProducerMismatch)?,
            snapshot_digest: self.input.snapshot_digest,
            predecessor_digest: self.input.predecessor_digest,
            output_digest: receipt.checkpoint_after,
            decision: CanonicalPortDecisionV1::Continue,
            authority: AuthorityPosture::DENY_ALL,
        })
    }
}
