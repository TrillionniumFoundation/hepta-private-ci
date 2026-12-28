//! Typed consumption of original, durably retained HIA first/latest MEM results.
//! Host result provenance, clock and scorer qualification remain explicit ports.

use codex_hepta_intelligence::CanonicalPortFailureClassV1;
use codex_hepta_intelligence::CanonicalPortFailureV1;
use codex_hepta_intelligence::CanonicalPortInputV1;
use codex_hepta_intelligence::CanonicalStageV1;
use codex_hepta_intuition::CalibratedDecisionRequestV1;
use codex_hepta_intuition::canonical_calibrated_request_digest_v1;
use codex_hepta_neuron::CellExecutionError;
use codex_hepta_neuron::CellMemWitnessedCheckpointV1;
use codex_hepta_neuron::CellScopeV1;
use codex_hepta_types::Digest32;
use std::time::Instant;

#[path = "intelligence_mem_operation.rs"]
mod operation;
pub use operation::AgentdMemOperationV1;
pub use operation::canonical_agentd_mem_operation_id_v1;
#[path = "intelligence_mem_completion.rs"]
mod completion;
#[path = "intelligence_mem_readback.rs"]
mod readback;
pub use readback::AgentdMemFileResultV1;
pub use readback::AgentdMemReadbackStageV1;
pub use readback::AgentdMemResultReadbackPortV1;

/// Host clock observation in the original retained epoch. The host, not a wire
/// caller, is responsible for truthful continuity across cold recovery.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct AgentdMemClockSampleV1 {
    pub epoch: Digest32,
    pub micros: u64,
}

/// Actual current first/latest state observed from the stage's original owner.
/// Only checked owner completion can construct this value.
pub struct AgentdCommittedMemFeaturesV1 {
    checkpoint: CellMemWitnessedCheckpointV1,
    feature_snapshot_digest: Digest32,
}

impl AgentdCommittedMemFeaturesV1 {
    pub fn checkpoint(&self) -> &CellMemWitnessedCheckpointV1 {
        &self.checkpoint
    }

    pub fn feature_snapshot_digest(&self) -> Digest32 {
        self.feature_snapshot_digest
    }

    pub(crate) fn binds(&self, input: &CanonicalPortInputV1) -> bool {
        input.stage == CanonicalStageV1::NeuralSignalCollected
            && input.run_id == self.checkpoint.partition_snapshot.scope.run_id
            && self.feature_snapshot_digest == feature_digest(input, &self.checkpoint)
    }
}

/// Host-owned scorer/evidence composition for the actual typed MEM values.
/// Implementations must obtain matching evidence for any changed scores. This
/// interface neither qualifies a model nor grants a signer or effect authority.
pub trait AgentdMemCellScoringPortV1: Send {
    fn score_committed(
        &mut self,
        features: &AgentdCommittedMemFeaturesV1,
        template: CalibratedDecisionRequestV1,
    ) -> Result<crate::AgentdCellScoredPolicyV1, CanonicalPortFailureV1>;

    /// Produce fresh evidence for the requested state binding. The V1 default
    /// refuses physical composition; it never edits or reuses old signatures.
    fn score_committed_v2(
        &mut self,
        features: &AgentdCommittedMemFeaturesV1,
        template: CalibratedDecisionRequestV1,
        policy_state: crate::AgentdCellPolicyStateBindingV2,
    ) -> Result<crate::AgentdCellScoredPolicyV1, CanonicalPortFailureV1> {
        policy_state.require_committed()?;
        self.score_committed(features, template)
    }
}

/// Opaque completion with the original template and a private local expiry.
/// A host wrapper cannot renew an old completion by caching it for later use.
pub struct AgentdMemCellStageCompletionV1 {
    pub(crate) features: AgentdCommittedMemFeaturesV1,
    pub(crate) policy: crate::AgentdCellScoredPolicyV1,
    template_digest: Digest32,
    expires_at: Instant,
    policy_state: crate::AgentdCellPolicyStateBindingV2,
}

impl AgentdMemCellStageCompletionV1 {
    pub(crate) fn binds(
        &self,
        input: &CanonicalPortInputV1,
        template: &CalibratedDecisionRequestV1,
    ) -> bool {
        Instant::now() < self.expires_at
            && self.features.binds(input)
            && canonical_calibrated_request_digest_v1(template)
                .is_ok_and(|digest| digest == self.template_digest)
    }

    pub(crate) fn binds_for_state(
        &self,
        input: &CanonicalPortInputV1,
        template: &CalibratedDecisionRequestV1,
        policy_state: crate::AgentdCellPolicyStateBindingV2,
    ) -> bool {
        self.policy_state == policy_state && self.binds(input, template)
    }
}

/// Host-selected MEM consumer. Physical owner work must be driven through the
/// single-use context supplied by the permit-holding canonical worker. No
/// ordinary completion method or native dispatch capability is exposed here.
pub trait AgentdMemCellStageV1: Send {
    fn scope(&self) -> &CellScopeV1;

    fn complete_in_worker(
        &mut self,
        input: &CanonicalPortInputV1,
        template: CalibratedDecisionRequestV1,
        execution: crate::AgentdCellStageExecutionV1,
    ) -> Result<AgentdMemCellStageCompletionV1, CanonicalPortFailureV1>;

    /// Versioned physical composition. A V1 stage cannot silently provide a
    /// checkpoint-only completion when the actual prompt-conditioned state is required.
    fn complete_in_worker_v2(
        &mut self,
        input: &CanonicalPortInputV1,
        template: CalibratedDecisionRequestV1,
        execution: crate::AgentdCellStageExecutionV1,
        policy_state: crate::AgentdCellPolicyStateBindingV2,
    ) -> Result<AgentdMemCellStageCompletionV1, CanonicalPortFailureV1> {
        policy_state.require_committed()?;
        self.complete_in_worker(input, template, execution)
    }
}

fn feature_digest(
    input: &CanonicalPortInputV1,
    checkpoint: &CellMemWitnessedCheckpointV1,
) -> Digest32 {
    let mut bytes = b"hepta.agentd.committed-mem-features.v1\0".to_vec();
    let snapshot = &checkpoint.partition_snapshot;
    for digest in [
        input.snapshot_digest,
        input.objective_digest,
        input.candidate_set_digest,
        input.predecessor_digest,
        checkpoint.journal_header_digest,
        checkpoint.shared_frame_anchor.checkpoint_digest,
        snapshot.scope.digest(),
        snapshot.definition_digest,
        snapshot.source_frontier,
        snapshot.checkpoint.digest(),
        checkpoint.receipt.operation_digest,
    ] {
        bytes.extend_from_slice(digest.as_array());
    }
    for value in [
        checkpoint.shared_frame_anchor.sequence,
        snapshot.writer_epoch,
        snapshot.revision,
    ] {
        bytes.extend_from_slice(&value.to_be_bytes());
    }
    Digest32::of_bytes(&bytes)
}

fn cell_failure(error: CellExecutionError) -> CanonicalPortFailureV1 {
    failure(
        &format!("MEM owner: {error}"),
        CanonicalPortFailureClassV1::Indeterminate,
    )
}

fn failure(label: &str, class: CanonicalPortFailureClassV1) -> CanonicalPortFailureV1 {
    CanonicalPortFailureV1 {
        class,
        evidence_digest: Digest32::of_bytes(label.as_bytes()),
    }
}
