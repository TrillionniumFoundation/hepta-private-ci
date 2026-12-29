//! Existing table handoffs with an internal resource-meter seam.
//! Public legacy signatures and all graph/context/menu checks are unchanged.

use super::RiccatiGraphErrorV1;
use super::RiccatiGraphProgressV1;
use super::RiccatiGraphSolutionV1;
use super::solve;
use crate::CountedPortfolioActionMapV1;
use crate::CountedPortfolioContextV1;
use crate::CountedPortfolioTableV1;
use crate::JointCountedRequestV1;
use crate::ModalityPortfolioSnapshotV1;
use crate::episode_work_meter::LocalWorkMeter;
use crate::episode_work_meter::WorkMeter;
use codex_hepta_bellman_operator::WorkControlV1;
use codex_hepta_types::Digest32;

pub fn riccati_graph_root_table_v1(
    solution: &RiccatiGraphSolutionV1,
    snapshot: ModalityPortfolioSnapshotV1,
    action_map: &CountedPortfolioActionMapV1,
    control: &WorkControlV1,
    cumulative_work: &mut u64,
) -> Result<CountedPortfolioTableV1, RiccatiGraphErrorV1> {
    let mut meter = LocalWorkMeter::new(control);
    root_table_metered(solution, snapshot, action_map, &mut meter, cumulative_work)
}

pub fn riccati_graph_node_table_v1(
    solution: &RiccatiGraphSolutionV1,
    progress: &RiccatiGraphProgressV1,
    node_index: usize,
    snapshot: ModalityPortfolioSnapshotV1,
    action_map: &CountedPortfolioActionMapV1,
    control: &WorkControlV1,
    cumulative_work: &mut u64,
) -> Result<CountedPortfolioTableV1, RiccatiGraphErrorV1> {
    let mut meter = LocalWorkMeter::new(control);
    node_table_metered(
        solution,
        progress,
        node_index,
        snapshot,
        action_map,
        &mut meter,
        cumulative_work,
    )
}

/// Mechanical root handoff, retaining internally computed child continuations.
/// The owner re-evaluates the whole legal menu and independently requires strict
/// separation. Repeated evaluation work and physical planning costs are not free.
/// A caller using CountedPortfolioWorkV1 can carry this cumulative counter onward;
/// ledger attempts have separate retained work accounts and do not import it.
/// All point-clock and prepaid-cost conditions remain caller obligations.
pub(super) fn root_table_metered(
    solution: &RiccatiGraphSolutionV1,
    snapshot: ModalityPortfolioSnapshotV1,
    action_map: &CountedPortfolioActionMapV1,
    meter: &mut dyn WorkMeter,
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
        meter,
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
pub(super) fn node_table_metered(
    solution: &RiccatiGraphSolutionV1,
    progress: &RiccatiGraphProgressV1,
    node_index: usize,
    snapshot: ModalityPortfolioSnapshotV1,
    action_map: &CountedPortfolioActionMapV1,
    meter: &mut dyn WorkMeter,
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
    solve::charge(meter, cumulative_work, 512 + progress.rows.len() as u64)?;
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
        meter,
        cumulative_work,
    )
}

fn make_table(
    requests: &[Option<&JointCountedRequestV1>; 5],
    context: &CountedPortfolioContextV1,
    query_digest: Digest32,
    snapshot: ModalityPortfolioSnapshotV1,
    action_map: &CountedPortfolioActionMapV1,
    meter: &mut dyn WorkMeter,
    cumulative_work: &mut u64,
) -> Result<CountedPortfolioTableV1, RiccatiGraphErrorV1> {
    let edges: usize = requests
        .iter()
        .flatten()
        .map(|r| r.continuations.len())
        .sum();
    solve::charge(meter, cumulative_work, 512 + 256 * edges as u64)?;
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
    meter
        .checkpoint(*cumulative_work)
        .map_err(solve::meter_error)?;
    Ok(CountedPortfolioTableV1 {
        snapshot,
        query_digest,
        context: context.clone(),
        rows,
    })
}
