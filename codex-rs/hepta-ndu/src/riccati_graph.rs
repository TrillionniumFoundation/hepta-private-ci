//! Bounded empirical public-event DAG, with internal nonlinear continuations.
//! A declared public point is a caller contract, not proof of Markov sufficiency.
//! The fixed catalog must include every admissible action and all coupling state.
//! Evaluation fees/delays must already belong to the modeled clock/cost contract.

use std::error::Error;
use std::fmt;

use codex_hepta_bellman_operator::JointWorldModelV1;
use codex_hepta_bellman_operator::WorkControlError;
use codex_hepta_bellman_operator::WorkControlV1;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::StableId;

use crate::CountedPortfolioContextV1;
use crate::JointCountedErrorV1;
use crate::JointCountedReceiptV1;
use crate::JointCountedRequestV1;
use crate::RiccatiErrorV1;
use crate::RiccatiIntervalV1;

#[path = "riccati_graph_episode.rs"]
mod episode;
#[path = "riccati_graph_solve.rs"]
mod solve;
#[path = "riccati_graph_tables.rs"]
mod tables;
#[path = "task_loss_training.rs"]
mod task_loss_training;
#[path = "riccati_graph_validate.rs"]
mod validate;
pub use episode::ContinuousAffineBackendV1;
pub use episode::ContinuousAffineBindingV1;
pub use episode::ContinuousAffineDyadicQ56V1;
pub use episode::ContinuousAffineRowV1;
pub use episode::ContinuousAffineSeedV1;
pub use episode::ContinuousAffineVjpErrorV1;
pub use episode::ContinuousAffineVjpProgressV1;
pub use episode::EpisodeCountedPortfolioTableV1;
pub use episode::EpisodeRiccatiGraphV1;
pub use episode::RiccatiCotangentQ32V1;
pub use episode::RiccatiFeatureLayoutPullbackErrorV1;
pub use episode::RiccatiFeatureLayoutPullbackProgressV1;
pub use episode::RiccatiGraphCreditErrorV1;
pub use episode::RiccatiGraphCreditProgressV1;
pub use episode::RiccatiNodeCotangentV1;
pub use episode::RiccatiProbabilityCotangentV1;
pub use episode::RiccatiRowCotangentV1;
pub use episode::RiccatiTaskHeadPullbackErrorV1;
pub use episode::RiccatiTaskHeadPullbackProgressV1;
pub use tables::riccati_graph_node_table_v1;
pub use tables::riccati_graph_root_table_v1;
pub use task_loss_training::FrozenTaskLossDatasetV1;
pub use task_loss_training::TASK_LOSS_MAX_ROWS_V1;
pub use task_loss_training::TaskLossContextV1;
pub use task_loss_training::TaskLossDecisionV1;
pub use task_loss_training::TaskLossHeldoutComparisonV1;
pub use task_loss_training::TaskLossSplitV1;
pub use task_loss_training::TaskLossTerminalInputV1;
pub use task_loss_training::TaskLossTrainingContractV1;
pub use task_loss_training::TaskLossTrainingErrorV1;
pub use task_loss_training::TaskLossTrainingOwnerV1;
pub use task_loss_training::TaskLossTrainingProgressV1;
pub use task_loss_training::task_loss_placeholder_digest_v1;

pub const RICCATI_GRAPH_MAX_NODES_V1: usize = 4096;
pub const RICCATI_GRAPH_MAX_ROWS_V1: usize = 4096;
pub const RICCATI_GRAPH_MAX_EDGES_V1: usize = 16_384;
pub const RICCATI_GRAPH_MAX_RETAINED_SAMPLES_V1: u64 = 262_144;

/// Edges are canonical by (child.state_id, outcome), as in the immutable model.
/// The outcome is an observed join key, never an additional utility reward.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct RiccatiGraphEdgeV1 {
    pub child: usize,
    pub outcome: FixedQ32,
}

/// No intermediate values are accepted by this surface.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct RiccatiGraphActionV1 {
    pub action_id: StableId,
    pub conditional_law_digest: Digest32,
    pub sample_count: u32,
    pub duration: u8,
    pub terminal_fee_q32: FixedQ32,
    pub children: Vec<RiccatiGraphEdgeV1>,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum RiccatiGraphNodeKindV1 {
    /// Evidence fixes the registered terminal assessment; hidden assessment atoms
    /// must not be split into separately controllable decision nodes.
    Terminal {
        gross_assessment_q32: FixedQ32,
        evidence_digest: Digest32,
    },
    Decision {
        /// This admitted order also breaks max-lower ties, lowest index first.
        legal_catalog: Vec<StableId>,
        actions: Vec<RiccatiGraphActionV1>,
    },
}

/// Public information, pending/eligibility and cost/time/P are distinct bindings.
/// state_id is only the immutable model query key; it cannot prove sufficiency.
/// Different hidden worlds may not receive separate actions under one public point.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct RiccatiGraphNodeV1 {
    pub state_id: StableId,
    pub public_information_digest: Digest32,
    pub pending_digest: Digest32,
    pub eligibility_digest: Digest32,
    pub preference_digest: Digest32,
    pub preference_axes_q32: [FixedQ32; 2],
    pub clock: u8,
    pub accumulated_cost_q32: FixedQ32,
    pub kind: RiccatiGraphNodeKindV1,
}

/// Node zero is the root. Every node must be reachable and every edge goes forward.
/// A service has deterministic duration and no new information before completion.
/// Random completion/survival, resets and constraints need explicit valid states.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct RiccatiGraphV1 {
    pub model_id: StableId,
    pub dataset_digest: Digest32,
    pub model_digest: Digest32,
    pub objective_digest: Digest32,
    pub units_digest: Digest32,
    pub query_digest: Digest32,
    pub information_contract_digest: Digest32,
    pub deadline: u8,
    pub nodes: Vec<RiccatiGraphNodeV1>,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct RiccatiGraphNodeResultV1 {
    pub value: RiccatiIntervalV1,
    pub selected_catalog_index: Option<u8>,
    pub strict_first_action: bool,
    pub evidence_digest: Digest32,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct RiccatiGraphRowReceiptV1 {
    pub node_index: u16,
    pub action_index: u8,
    pub request: JointCountedRequestV1,
    pub receipt: JointCountedReceiptV1,
}

/// One attempt. Completed rows and the first failure remain available on Err.
/// Structural work units do not stand in for paid utility fees or elapsed time.
#[derive(Debug, Default)]
pub struct RiccatiGraphProgressV1 {
    started: bool,
    completed: bool,
    cumulative_work_units: u64,
    graph_digest: Option<Digest32>,
    nodes: Vec<Option<RiccatiGraphNodeResultV1>>,
    rows: Vec<RiccatiGraphRowReceiptV1>,
    active_row: Option<(u16, u8)>,
    first_error: Option<RiccatiGraphErrorV1>,
}

impl RiccatiGraphProgressV1 {
    pub fn with_spent_work(cumulative_work_units: u64) -> Self {
        Self {
            cumulative_work_units,
            ..Self::default()
        }
    }
    pub fn cumulative_work_units(&self) -> u64 {
        self.cumulative_work_units
    }
    pub fn graph_digest(&self) -> Option<Digest32> {
        self.graph_digest
    }
    pub fn completed(&self) -> bool {
        self.completed
    }
    pub fn nodes(&self) -> &[Option<RiccatiGraphNodeResultV1>] {
        &self.nodes
    }
    pub fn rows(&self) -> &[RiccatiGraphRowReceiptV1] {
        &self.rows
    }
    pub fn active_row(&self) -> Option<(u16, u8)> {
        self.active_row
    }
    pub fn first_error(&self) -> Option<&RiccatiGraphErrorV1> {
        self.first_error.as_ref()
    }
}

/// Model-relative bound for the rectangular public-node policy class.
/// It does not certify realization by a parameter-tied or affine actor.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct RiccatiGraphSolutionV1 {
    pub profile_digest: Digest32,
    pub graph_digest: Digest32,
    pub root: RiccatiGraphNodeResultV1,
    pub regret_upper_q32: FixedQ32,
    pub computed_nodes: u32,
    pub computed_rows: u32,
    pub charged_work_units: u64,
    cumulative_work_units: u64,
    pub authority: AuthorityPosture,
    root_query_digest: Digest32,
    root_context: CountedPortfolioContextV1,
    root_requests: Vec<JointCountedRequestV1>,
}

impl RiccatiGraphSolutionV1 {
    /// Retained execution work used by every table handoff guard, not editable data.
    pub fn cumulative_work_units(&self) -> u64 {
        self.cumulative_work_units
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum RiccatiGraphErrorV1 {
    Work(WorkControlError),
    Episode(crate::episode_work::EpisodeWorkFailureV1),
    Joint(JointCountedErrorV1),
    Numeric(RiccatiErrorV1),
    Shape,
    Catalog,
    Identity,
    PublicPointAlias,
    EdgeOrder,
    ChildBinding,
    Unreachable,
    SampleCount,
    ReusedAttempt,
    RootMenu,
    NodeMenu,
    ProgressBinding,
    Arithmetic,
}

impl fmt::Display for RiccatiGraphErrorV1 {
    fn fmt(&self, out: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(out, "{self:?}")
    }
}
impl Error for RiccatiGraphErrorV1 {}

pub fn riccati_graph_profile_digest_v1() -> Digest32 {
    Digest32::of_bytes(
        b"hepta.ndu.public-event-dag.counted-riccati.v1\
        :complete-declared-catalog:max-lower-lowest-index:terminal-gross-minus-C\
        :fixed-held-P:deterministic-no-information-service:empirical-DENY_ALL",
    )
}

/// Pure reverse evaluation. No owner, runtime dispatch or authentication changes.
/// WorkControl is shared by every row; failures never erase earlier charged work.
pub fn solve_riccati_graph_v1(
    model: &JointWorldModelV1,
    graph: &RiccatiGraphV1,
    control: &WorkControlV1,
    progress: &mut RiccatiGraphProgressV1,
) -> Result<RiccatiGraphSolutionV1, RiccatiGraphErrorV1> {
    let mut meter = crate::episode_work_meter::LocalWorkMeter::new(control);
    solve_metered(model, graph, &mut meter, progress, None)
}

/// Legacy report-counter entry. Strong account callers use EpisodeRiccatiGraphV1.
pub fn solve_riccati_graph_with_numeric_port_v1(
    model: &JointWorldModelV1,
    graph: &RiccatiGraphV1,
    control: &WorkControlV1,
    progress: &mut RiccatiGraphProgressV1,
    port: &mut dyn crate::CountedRiccatiNumericPortV1,
) -> Result<RiccatiGraphSolutionV1, RiccatiGraphErrorV1> {
    let mut meter = crate::episode_work_meter::LocalWorkMeter::new(control);
    solve_metered(model, graph, &mut meter, progress, Some(port))
}

fn solve_metered(
    model: &JointWorldModelV1,
    graph: &RiccatiGraphV1,
    meter: &mut dyn crate::episode_work_meter::WorkMeter,
    progress: &mut RiccatiGraphProgressV1,
    numeric_port: Option<&mut dyn crate::CountedRiccatiNumericPortV1>,
) -> Result<RiccatiGraphSolutionV1, RiccatiGraphErrorV1> {
    if progress.started {
        return Err(RiccatiGraphErrorV1::ReusedAttempt);
    }
    progress.started = true;
    let result = solve::run(model, graph, meter, progress, numeric_port);
    match &result {
        Ok(_) => progress.completed = true,
        Err(error) => progress.first_error = Some(error.clone()),
    }
    result
}

#[cfg(test)]
#[path = "riccati_graph_tests.rs"]
mod tests;
