//! Explicit host dispatch without changing Sparse V1 data or identity bytes.

use codex_hepta_intelligence::CanonicalPortFailureV1;
use codex_hepta_intelligence::CanonicalPortInputV1;
use codex_hepta_intuition::CalibratedDecisionRequestV1;
use codex_hepta_neuron::CellScopeV1;

/// Select one state kind for this canonical neural stage. This is composition,
/// not a commit token or an atomic combined Sparse/MEM transaction.
pub enum AgentdCanonicalCellStageV2 {
    Sparse(Box<dyn crate::AgentdCellStageV1>),
    MemPair(Box<dyn crate::AgentdMemCellStageV1>),
}

pub(crate) enum CanonicalCellCompletion {
    Sparse(crate::AgentdCellStageCompletionV1),
    MemPair(crate::AgentdMemCellStageCompletionV1),
}

impl AgentdCanonicalCellStageV2 {
    pub fn scope(&self) -> &CellScopeV1 {
        match self {
            Self::Sparse(stage) => stage.scope(),
            Self::MemPair(stage) => stage.scope(),
        }
    }

    pub(crate) fn complete_in_worker_v2(
        &mut self,
        input: &CanonicalPortInputV1,
        template: CalibratedDecisionRequestV1,
        execution: crate::AgentdCellStageExecutionV1,
        policy_state: crate::AgentdCellPolicyStateBindingV2,
    ) -> Result<CanonicalCellCompletion, CanonicalPortFailureV1> {
        match self {
            Self::Sparse(stage) => stage
                .complete_in_worker_v2(input, template, execution, policy_state)
                .map(CanonicalCellCompletion::Sparse),
            Self::MemPair(stage) => stage
                .complete_in_worker_v2(input, template, execution, policy_state)
                .map(CanonicalCellCompletion::MemPair),
        }
    }
}
