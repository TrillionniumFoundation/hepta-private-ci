//! Fixed two-state current observations in the existing canonical owner worker.

use codex_hepta_intelligence::CanonicalPortFailureClassV1;
use codex_hepta_intelligence::CanonicalPortFailureV1;
use codex_hepta_intelligence::CanonicalPortInputV1;
use codex_hepta_intelligence::CanonicalStageV1;
use codex_hepta_intuition::CalibratedDecisionRequestV1;
use codex_hepta_intuition::canonical_calibrated_request_digest_v1;
use codex_hepta_neuron::CellExecutionError;
use codex_hepta_neuron::CellSparseMemWitnessedReadSetV1;
use codex_hepta_types::Digest32;
use std::time::Instant;

#[path = "intelligence_sparse_mem_use.rs"]
mod read_use;
pub use read_use::AgentdSparseMemReadUseV1;
#[path = "intelligence_sparse_mem_stage.rs"]
mod stage;
pub use stage::AgentdSparseMemReadStageV1;

/// Host observation in the original read-use clock epoch. Cold open must keep
/// that epoch and absolute deadline; this is not a new production admission.
/// The provider is trusted: epoch/non-regression checks do not authenticate its
/// clock or prove time advances. Samples must keep a fixed epoch and use the
/// same advancement semantics, including suspend, as local Instant on the
/// selected platform. Return a conservative, non-earlier microsecond value.
/// The worker samples Instant before this clock and maps the remaining absolute
/// budget to that earlier instant. Local expiry bounds one completion; it is
/// not a continuing lease or proof of arbitrary clock-domain equivalence.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct AgentdSparseMemClockSampleV1 {
    pub epoch: Digest32,
    pub micros: u64,
}

/// Complete owner-observed Sparse and MEM values, privately constructed once.
pub struct AgentdCommittedSparseMemFeaturesV1 {
    readset: CellSparseMemWitnessedReadSetV1,
    state_digest: Digest32,
    read_use_digest: Digest32,
    pub(crate) template_digest: Digest32,
    feature_snapshot_digest: Digest32,
}

impl AgentdCommittedSparseMemFeaturesV1 {
    pub fn readset(&self) -> &CellSparseMemWitnessedReadSetV1 {
        &self.readset
    }

    pub fn state_digest(&self) -> Digest32 {
        self.state_digest
    }

    pub fn feature_snapshot_digest(&self) -> Digest32 {
        self.feature_snapshot_digest
    }

    pub(crate) fn binds(&self, input: &CanonicalPortInputV1) -> bool {
        input.stage == CanonicalStageV1::NeuralSignalCollected
            && input.run_id == self.readset.sparse.partition_snapshot.scope.run_id
            && input.run_id == self.readset.mem.partition_snapshot.scope.run_id
            && self.feature_snapshot_digest
                == feature_digest(input, self.state_digest, self.read_use_digest)
    }
}

/// Host scorer over both immutable source states. Implementations must provide
/// matching policy/evidence for actual scores; no model qualification is implied.
/// No journal, result-readback or native/control port is passed to the scorer.
pub trait AgentdSparseMemScoringPortV1: Send {
    fn score_committed(
        &mut self,
        features: &AgentdCommittedSparseMemFeaturesV1,
        template: CalibratedDecisionRequestV1,
    ) -> Result<crate::AgentdCellScoredPolicyV1, CanonicalPortFailureV1>;

    /// Produce fresh evidence for the requested state binding. The V1 default
    /// refuses physical composition; it never edits or reuses old signatures.
    fn score_committed_v2(
        &mut self,
        features: &AgentdCommittedSparseMemFeaturesV1,
        template: CalibratedDecisionRequestV1,
        policy_state: crate::AgentdCellPolicyStateBindingV2,
    ) -> Result<crate::AgentdCellScoredPolicyV1, CanonicalPortFailureV1> {
        policy_state.require_committed()?;
        self.score_committed(features, template)
    }
}

/// Opaque completion with the original use/template and non-renewable expiry.
pub struct AgentdSparseMemStageCompletionV1 {
    pub(crate) features: AgentdCommittedSparseMemFeaturesV1,
    pub(crate) policy: crate::AgentdCellScoredPolicyV1,
    template_digest: Digest32,
    expires_at: Instant,
    policy_state: crate::AgentdCellPolicyStateBindingV2,
}

impl AgentdSparseMemStageCompletionV1 {
    pub(crate) fn read_use_digest(&self) -> Digest32 {
        self.features.read_use_digest
    }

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

/// Fixed host read plan, consumed only in the permit-holding worker. This port
/// does not authorize production operations or repair pending/incomplete work.
pub trait AgentdSparseMemCellStageV1: Send {
    fn read_use(&self) -> &AgentdSparseMemReadUseV1;

    fn complete_in_worker(
        &mut self,
        input: &CanonicalPortInputV1,
        template: CalibratedDecisionRequestV1,
        execution: crate::AgentdCellStageExecutionV1,
    ) -> Result<AgentdSparseMemStageCompletionV1, CanonicalPortFailureV1>;

    /// Versioned physical composition. A V1 stage cannot silently provide a
    /// checkpoint-only completion when the actual prompt-conditioned state is required.
    fn complete_in_worker_v2(
        &mut self,
        input: &CanonicalPortInputV1,
        template: CalibratedDecisionRequestV1,
        execution: crate::AgentdCellStageExecutionV1,
        policy_state: crate::AgentdCellPolicyStateBindingV2,
    ) -> Result<AgentdSparseMemStageCompletionV1, CanonicalPortFailureV1> {
        policy_state.require_committed()?;
        self.complete_in_worker(input, template, execution)
    }
}

fn feature_digest(input: &CanonicalPortInputV1, state: Digest32, read_use: Digest32) -> Digest32 {
    let mut bytes = b"hepta.agentd.sparse-mem-features.v1\0".to_vec();
    bytes.extend_from_slice(&(input.run_id.as_str().len() as u32).to_be_bytes());
    bytes.extend_from_slice(input.run_id.as_str().as_bytes());
    for value in [
        input.snapshot_digest,
        input.objective_digest,
        input.candidate_set_digest,
        input.predecessor_digest,
        state,
        read_use,
    ] {
        bytes.extend_from_slice(value.as_array());
    }
    Digest32::of_bytes(&bytes)
}

fn cell_failure(error: CellExecutionError) -> CanonicalPortFailureV1 {
    failure(
        &format!("Sparse/MEM owner: {error}"),
        CanonicalPortFailureClassV1::Indeterminate,
    )
}

fn failure(label: &str, class: CanonicalPortFailureClassV1) -> CanonicalPortFailureV1 {
    CanonicalPortFailureV1 {
        class,
        evidence_digest: Digest32::of_bytes(label.as_bytes()),
    }
}
