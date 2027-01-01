//! Typed two-decision research task. These are declared model inputs, not
//! authenticated observations, completed decoder work, or execution authority.
use std::time::Duration;

use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::MomentNduParametersV1;
use crate::StochasticFiniteNduPlanV1;

/// The four semantic digests name objective, generator, observation and costs.
/// Actual observations and physical error budgets remain the caller's evidence.
#[derive(Clone, Debug, PartialEq)]
pub struct ResearchMomentTaskV1 {
    pub parameters: MomentNduParametersV1,
    pub objective_digest: Digest32,
    pub generator_digest: Digest32,
    pub observation_schema_digest: Digest32,
    pub cost_contract_digest: Digest32,
    pub initial_context: Digest32,
    pub actions: Vec<ResearchMomentFirstActionV1>,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ResearchMomentFirstActionV1 {
    pub action_id: StableId,
    /// Nonnegative loss RATE in units of 1e-10; the solver multiplies by delta.
    pub loss_rate_ticks: u64,
    pub observations: Vec<ResearchMomentObservationV1>,
}

/// Distinct observed histories remain distinct even if their contexts coincide.
/// No hidden-state index is exposed as an automatically observed branch.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ResearchMomentObservationV1 {
    pub observation_id: StableId,
    pub count: u32,
    pub context_digest: Digest32,
    pub actions: Vec<ResearchMomentSecondActionV1>,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ResearchMomentSecondActionV1 {
    pub action_id: StableId,
    pub loss_rate_ticks: u64,
    pub outcomes: Vec<ResearchMomentTerminalV1>,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ResearchMomentTerminalV1 {
    pub observation_id: StableId,
    pub count: u32,
    /// Terminal utility is minus this nonnegative loss divided by 1e10.
    pub terminal_loss_ticks: u64,
    /// Names the terminal output/task-loss contract; it is not an output receipt.
    pub output_contract_digest: Digest32,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ResearchMomentActionBindingV1 {
    pub node: usize,
    pub action_index: usize,
    pub action_id: StableId,
}

/// Maps a declared observation to a model successor; it never acknowledges work.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ResearchMomentObservationEdgeV1 {
    pub node: usize,
    pub action_index: usize,
    pub observation_id: StableId,
    pub next_node: usize,
    pub count: u32,
}

/// Complete recursive policy for the supplied three-layer model.
/// The finite-plan gap excludes physical-law, encoder and terminal-model errors.
#[derive(Clone, Debug, PartialEq)]
pub struct ResearchMomentPlanV1 {
    pub finite_plan: StochasticFiniteNduPlanV1,
    pub graph_bytes: Vec<u8>,
    pub action_bindings: Vec<ResearchMomentActionBindingV1>,
    pub observation_edges: Vec<ResearchMomentObservationEdgeV1>,
    pub node_contexts: Vec<(usize, Digest32)>,
    pub terminal_contracts: Vec<(usize, Digest32)>,
    pub assembly_operations: u64,
    /// One shared counter includes assembly, parsing, both policy passes and return.
    pub completed_operations: u64,
    pub planning_elapsed: Duration,
    pub authority: AuthorityPosture,
}

