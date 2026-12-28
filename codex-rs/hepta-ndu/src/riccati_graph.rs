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

use crate::CountedPortfolioActionMapV1;
use crate::CountedPortfolioContextV1;
use crate::CountedPortfolioTableV1;
use crate::JointCountedErrorV1;
use crate::JointCountedReceiptV1;
use crate::JointCountedRequestV1;
use crate::ModalityPortfolioSnapshotV1;
use crate::RiccatiErrorV1;
use crate::RiccatiIntervalV1;

#[path = "riccati_graph_solve.rs"]
mod solve;
#[path = "riccati_graph_validate.rs"]
mod validate;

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
    if progress.started {
        return Err(RiccatiGraphErrorV1::ReusedAttempt);
    }
    progress.started = true;
    let result = solve::run(model, graph, control, progress);
    match &result {
        Ok(_) => progress.completed = true,
        Err(error) => progress.first_error = Some(error.clone()),
    }
    result
}

/// Mechanical root handoff, retaining internally computed child continuations.
/// The owner re-evaluates the whole legal menu and independently requires strict
/// separation. Repeated evaluation work and physical planning costs are not free.
/// A caller using CountedPortfolioWorkV1 can carry this cumulative counter onward;
/// ledger attempts have separate retained work accounts and do not import it.
/// All point-clock and prepaid-cost conditions remain caller obligations.
pub fn riccati_graph_root_table_v1(
    solution: &RiccatiGraphSolutionV1,
    snapshot: ModalityPortfolioSnapshotV1,
    action_map: &CountedPortfolioActionMapV1,
    control: &WorkControlV1,
    cumulative_work: &mut u64,
) -> Result<CountedPortfolioTableV1, RiccatiGraphErrorV1> {
    if *cumulative_work < solution.cumulative_work_units || solution.root_requests.is_empty() {
        return Err(RiccatiGraphErrorV1::RootMenu);
    }
    let requests = std::array::from_fn(|index| solution.root_requests.get(index));
    make_table(
        &requests,
        &solution.root_context,
        solution.root_query_digest,
        snapshot,
        action_map,
        control,
        cumulative_work,
    )
}

/// Handoff at an observed public decision in the same successfully solved graph.
/// Uses the progress's private original rows, not caller-supplied child values.
/// The current owner/ledger must match the observed node's context and menu;
/// this API does not authenticate observations or certify actor realizability.
/// All nodes retain one continuation digest. A strict root does not imply a
/// strict descendant: the existing owner still checks each complete menu.
/// New planning fees/time require a corresponding modeled point; they may not
/// be added after evaluating this fixed point table.
pub fn riccati_graph_node_table_v1(
    solution: &RiccatiGraphSolutionV1,
    progress: &RiccatiGraphProgressV1,
    node_index: usize,
    snapshot: ModalityPortfolioSnapshotV1,
    action_map: &CountedPortfolioActionMapV1,
    control: &WorkControlV1,
    cumulative_work: &mut u64,
) -> Result<CountedPortfolioTableV1, RiccatiGraphErrorV1> {
    if !progress.completed
        || progress.first_error.is_some()
        || progress.active_row.is_some()
        || progress.graph_digest != Some(solution.root_context.continuation_digest)
        || progress.cumulative_work_units != solution.cumulative_work_units
    {
        return Err(RiccatiGraphErrorV1::ProgressBinding);
    }
    if *cumulative_work < solution.cumulative_work_units {
        return Err(RiccatiGraphErrorV1::ProgressBinding);
    }
    let node = progress
        .nodes
        .get(node_index)
        .and_then(Option::as_ref)
        .ok_or(RiccatiGraphErrorV1::NodeMenu)?;
    if node.selected_catalog_index.is_none() {
        return Err(RiccatiGraphErrorV1::NodeMenu);
    }
    // Charge the bounded scan before reading/copying any retained row payload.
    solve::charge(control, cumulative_work, 512 + progress.rows.len() as u64)?;
    let mut requests = [None; 5];
    for row in &progress.rows {
        if usize::from(row.node_index) == node_index {
            let slot = requests
                .get_mut(usize::from(row.action_index))
                .ok_or(RiccatiGraphErrorV1::NodeMenu)?;
            if slot.is_some() {
                return Err(RiccatiGraphErrorV1::NodeMenu);
            }
            *slot = Some(&row.request);
        }
    }
    let first = requests[0].ok_or(RiccatiGraphErrorV1::NodeMenu)?;
    let context = CountedPortfolioContextV1 {
        model_id: first.model_id.clone(),
        dataset_digest: first.dataset_digest,
        model_digest: first.context.source_counts_digest,
        state_id: first.state_id.clone(),
        objective_digest: first.context.objective_digest,
        units_digest: first.context.units_digest,
        continuation_digest: first.context.continuation_digest,
        preference_digest: first.context.preference_digest,
        preference_axes_q32: first.context.preference_axes_q32,
        clock: first.context.clock,
        deadline: first.context.deadline,
        accumulated_cost_q32: first.context.accumulated_cost_q32,
    };
    make_table(
        &requests,
        &context,
        solution.root_query_digest,
        snapshot,
        action_map,
        control,
        cumulative_work,
    )
}

fn make_table(
    requests: &[Option<&JointCountedRequestV1>; 5],
    context: &CountedPortfolioContextV1,
    query_digest: Digest32,
    snapshot: ModalityPortfolioSnapshotV1,
    action_map: &CountedPortfolioActionMapV1,
    control: &WorkControlV1,
    cumulative_work: &mut u64,
) -> Result<CountedPortfolioTableV1, RiccatiGraphErrorV1> {
    let edges: usize = requests
        .iter()
        .flatten()
        .map(|r| r.continuations.len())
        .sum();
    solve::charge(control, cumulative_work, 512 + 256 * edges as u64)?;
    let mut rows = std::array::from_fn(|_| None);
    for request in requests.iter().flatten() {
        let index = action_map
            .ids()
            .iter()
            .position(|id| id == &request.action_id)
            .ok_or(RiccatiGraphErrorV1::RootMenu)?;
        if rows[index].is_some() {
            return Err(RiccatiGraphErrorV1::RootMenu);
        }
        rows[index] = Some((*request).clone());
    }
    control
        .checkpoint(*cumulative_work)
        .map_err(RiccatiGraphErrorV1::Work)?;
    Ok(CountedPortfolioTableV1 {
        snapshot,
        query_digest,
        context: context.clone(),
        rows,
    })
}

#[cfg(test)]
#[path = "riccati_graph_tests.rs"]
mod tests;
