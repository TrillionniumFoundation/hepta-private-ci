//! Explicit host inputs and non-authorizing proposal results.
use codex_hepta_memory::FederationConsumerAccess;
use codex_hepta_neuron::CellDefinitionV1;
use codex_hepta_neuron::CellExecutionError;
use codex_hepta_neuron::CellHeadUpdateAttemptCostV1;
use codex_hepta_neuron::CellHeadUpdateSolverV1;
use codex_hepta_neuron::CellKernelV1;
use codex_hepta_neuron::CellScopeV1;
use codex_hepta_neuron::CellStateOwnerV1;
use codex_hepta_neuron::CellUpdateOutcomeV1;
use codex_hepta_neuron::CellUpdateRequestV1;
use codex_hepta_neuron::PreparedCellHeadUpdateV1;
use codex_hepta_neuron::SharedFeatureBatchV1;
use codex_hepta_neuron::TrajectoryHeadBatchV1;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::CellHeadSemanticErrorV1;

/// Explicit complete action-row meanings. Each parameter names one full row
/// including its bias. The action order must equal the selected semantic record.
#[derive(Clone, Debug)]
pub struct CellHeadActionRowV1 {
    pub action_id: StableId,
    pub parameter_id: StableId,
}

/// Trusted host configuration, not a serializable permission or deployment.
pub struct CellHeadObservationHostConfigV1 {
    pub scope: CellScopeV1,
    pub consumer: FederationConsumerAccess,
    pub replay_parameter_scope: String,
    pub encoder_input_profile_digest: Digest32,
    pub credit_profile_digest: Digest32,
    pub action_rows: Vec<CellHeadActionRowV1>,
    pub solver: CellHeadUpdateSolverV1,
}

/// The caller has admitted this exact dataset's relation to the original source.
/// A numerical TrajectoryHeadBatch alone does not authenticate a Native capture.
pub struct CellHeadObservedTrainingV1<'a, K: CellKernelV1, O: CellStateOwnerV1<K>> {
    pub definition: &'a CellDefinitionV1<K>,
    pub state_owner: &'a O,
    pub request: &'a CellUpdateRequestV1,
    pub features: &'a SharedFeatureBatchV1,
    pub trajectories: &'a TrajectoryHeadBatchV1,
}

#[derive(Debug)]
pub struct CellHeadObservedProposalV1 {
    pub(super) outcome: CellUpdateOutcomeV1,
    pub(super) prepared: Option<PreparedCellHeadUpdateV1>,
    pub(super) cost: Option<CellHeadUpdateAttemptCostV1>,
}

impl CellHeadObservedProposalV1 {
    pub fn outcome(&self) -> &CellUpdateOutcomeV1 { &self.outcome }
    pub fn prepared(&self) -> Option<&PreparedCellHeadUpdateV1> { self.prepared.as_ref() }
    pub fn update_cost(&self) -> Option<&CellHeadUpdateAttemptCostV1> { self.cost.as_ref() }
    pub fn authority(&self) -> AuthorityPosture { AuthorityPosture::DENY_ALL }
}

#[derive(Debug, thiserror::Error)]
pub enum CellHeadObservationHostErrorV1 {
    #[error("Cell observation host binding: {0}")]
    Binding(&'static str),
    #[error("Cell observation host clock unavailable")]
    Clock,
    #[error("Cell observation source: {0}")]
    Source(#[from] codex_hepta_memory::CognitiveStoreError),
    #[error("Cell observation current semantics: {0}")]
    Semantics(#[from] CellHeadSemanticErrorV1),
    #[error("Cell observation update owner: {0}")]
    Update(#[from] CellExecutionError),
    #[error("Cell observation failed after bounded update work: {source}")]
    AfterUpdate {
        cost: Option<CellHeadUpdateAttemptCostV1>,
        source: Box<CellHeadObservationHostErrorV1>,
    },
}

impl CellHeadObservationHostErrorV1 {
    pub fn update_cost(&self) -> Option<&CellHeadUpdateAttemptCostV1> {
        match self {
            Self::AfterUpdate { cost, .. } => cost.as_ref(),
            _ => None,
        }
    }
}
