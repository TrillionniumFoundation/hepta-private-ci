//! An outer compatibility layer: existing V2 variants and their identities stay fixed.

use codex_hepta_intelligence::CanonicalPortFailureClassV1;
use codex_hepta_intelligence::CanonicalPortFailureV1;
use codex_hepta_intelligence::CanonicalPortInputV1;
use codex_hepta_intuition::CalibratedDecisionRequestV1;
use codex_hepta_neuron::CellScopeV1;
use codex_hepta_types::Digest32;

/// Scopes authenticated by the existing host RunStart/principal boundary.
/// The fixed pair has no arbitrary member list or caller-selected extra read.
#[derive(Clone, Debug, Eq, PartialEq)]
pub enum AgentdCanonicalCellScopesV1 {
    Single(CellScopeV1),
    SparseMem {
        sparse: CellScopeV1,
        mem: CellScopeV1,
    },
}

impl AgentdCanonicalCellScopesV1 {
    pub fn primary(&self) -> &CellScopeV1 {
        match self {
            Self::Single(scope) => scope,
            Self::SparseMem { sparse, .. } => sparse,
        }
    }

    pub fn members(&self) -> impl Iterator<Item = &CellScopeV1> {
        let secondary = match self {
            Self::Single(_) => None,
            Self::SparseMem { mem, .. } => Some(mem),
        };
        std::iter::once(self.primary()).chain(secondary)
    }

    pub(crate) fn compatible(&self) -> bool {
        match self {
            Self::Single(_) => true,
            Self::SparseMem { sparse, mem } => {
                sparse.agent_id == mem.agent_id
                    && sparse.run_id == mem.run_id
                    && sparse.principal_digest == mem.principal_digest
                    && !sparse.principal_digest.is_zero()
                    && sparse.cell_id != mem.cell_id
            }
        }
    }
}

/// One original V2 stage or a fixed current Sparse/MEM read-only stage.
/// This does not add a variant to the public V2 enum or grant commit authority.
pub enum AgentdCanonicalCellStageV3 {
    Single(crate::AgentdCanonicalCellStageV2),
    SparseMem(Box<dyn crate::AgentdSparseMemCellStageV1>),
}

pub(crate) enum CanonicalCellCompletionV3 {
    Sparse(crate::AgentdCellStageCompletionV1),
    MemPair(crate::AgentdMemCellStageCompletionV1),
    SparseMem(crate::AgentdSparseMemStageCompletionV1),
}

impl AgentdCanonicalCellStageV3 {
    /// Copy only bounded scope IDs at the host boundary, before owner work.
    pub fn scopes(&self) -> AgentdCanonicalCellScopesV1 {
        match self {
            Self::Single(stage) => AgentdCanonicalCellScopesV1::Single(stage.scope().clone()),
            Self::SparseMem(stage) => {
                let query = stage.read_use().query();
                AgentdCanonicalCellScopesV1::SparseMem {
                    sparse: query.sparse.scope.clone(),
                    mem: query.mem.scope.clone(),
                }
            }
        }
    }

    pub(crate) fn complete_in_worker_v2(
        &mut self,
        input: &CanonicalPortInputV1,
        template: CalibratedDecisionRequestV1,
        execution: crate::AgentdCellStageExecutionV1,
        policy_state: crate::AgentdCellPolicyStateBindingV2,
    ) -> Result<CanonicalCellCompletionV3, CanonicalPortFailureV1> {
        match self {
            Self::Single(stage) => {
                stage
                    .complete_in_worker_v2(input, template, execution, policy_state)
                    .map(|completion| match completion {
                        crate::intelligence_canonical_cell::CanonicalCellCompletion::Sparse(
                            value,
                        ) => CanonicalCellCompletionV3::Sparse(value),
                        crate::intelligence_canonical_cell::CanonicalCellCompletion::MemPair(
                            value,
                        ) => CanonicalCellCompletionV3::MemPair(value),
                    })
            }
            Self::SparseMem(stage) => {
                let original_use = stage.read_use().identity_digest();
                let completion = stage.complete_in_worker_v2(input, template, execution, policy_state)?;
                if completion.read_use_digest() != original_use {
                    return Err(CanonicalPortFailureV1 {
                        class: CanonicalPortFailureClassV1::Rejected,
                        evidence_digest: Digest32::of_bytes(
                            b"Sparse/MEM completion changed original read-use",
                        ),
                    });
                }
                Ok(CanonicalCellCompletionV3::SparseMem(completion))
            }
        }
    }
}
