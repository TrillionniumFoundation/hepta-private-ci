//! Separate cold-table solver; the qualified original API remains unchanged.
use crate::MomentNduProfileV1;
use crate::ProgressTailNduChoiceV1 as Choice;
use crate::ProgressTailNduErrorKindV1 as ErrorKind;
use crate::ProgressTailNduNumericStatsV1 as NumericStats;
use crate::ProgressTailNduPlanV1 as BasePlan;
use crate::WorkControlV1;
use crate::moment_ndu;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use std::error::Error;
use std::fmt;

#[derive(Clone, Copy, Debug, Default, PartialEq)]
pub struct ProgressTailTableStatsV1 {
    pub table_enabled: bool,
    pub cold_grid_roots: u64,
    pub exact_zero_nodes: u64,
    pub coefficient_windows: u64,
    pub interpolated_backups: u64,
    pub fallback_backups: u64,
    pub window_rejections: u64,
    pub geometric_rows: u64,
    pub cached_tail_lookups: u64,
    pub cold_setup_started_at: Option<u64>,
    pub cold_setup_operations: Option<u64>,
    pub value_domain_bound_f64: f64,
    pub grid_first_f64: f64,
    pub remainder_upper_f64: f64,
}
use ProgressTailTableStatsV1 as TableStats;

#[derive(Clone, Debug, PartialEq)]
pub struct ProgressTailTableErrorV1 {
    pub kind: ErrorKind,
    pub completed_operations: u64,
    pub numeric_stats: NumericStats,
    pub table_stats: TableStats,
}
impl fmt::Display for ProgressTailTableErrorV1 {
    fn fmt(&self, out: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(out, "{self:?}")
    }
}
impl Error for ProgressTailTableErrorV1 {}

#[derive(Clone, Debug, PartialEq)]
pub struct ProgressTailTablePlanV1 {
    pub plan: BasePlan,
    pub table_stats: TableStats,
}
struct Action {
    reward: [f64; 2],
    next: usize,
}
enum Node {
    Terminal {
        layer: usize,
        value: [f64; 2],
    },
    Decision {
        layer: usize,
        actions: Vec<Action>,
        terminal: [f64; 2],
        wait_reward: [f64; 2],
    },
}
impl Node {
    fn layer(&self) -> usize {
        match self {
            Self::Terminal { layer, .. } | Self::Decision { layer, .. } => *layer,
        }
    }
}
struct Graph {
    profile: MomentNduProfileV1,
    words: [u64; 6],
    bindings: [Digest32; 4],
    nodes: Vec<Node>,
    layers: usize,
    edges: usize,
    initial: usize,
}
fn tick(control: &WorkControlV1, completed: &mut u64) -> Result<(), ErrorKind> {
    moment_ndu::tick(control, completed).map_err(ErrorKind::Backup)
}

/// The full model, every action and the selected whole policy are evaluated.
/// No partial policy, external table, continuation cache or uncharged warm start.
pub fn solve_progress_tail_table_ndu_tsv_controlled_v1(
    bytes: &[u8],
    control: &WorkControlV1,
) -> Result<ProgressTailTablePlanV1, ProgressTailTableErrorV1> {
    let mut completed = 0;
    let mut numeric_stats = NumericStats::default();
    let mut table_stats = TableStats::default();
    solve(
        bytes,
        control,
        &mut completed,
        &mut numeric_stats,
        &mut table_stats,
    )
    .map_err(|kind| ProgressTailTableErrorV1 {
        kind,
        completed_operations: completed,
        numeric_stats,
        table_stats,
    })
}
fn solve(
    bytes: &[u8],
    control: &WorkControlV1,
    completed: &mut u64,
    stats: &mut NumericStats,
    table_stats: &mut TableStats,
) -> Result<ProgressTailTablePlanV1, ErrorKind> {
    tick(control, completed)?;
    let graph = input::parse(bytes, control, completed)?;
    let (mut max_terminal, mut max_fee) = (0.0_f64, 0.0_f64);
    for node in &graph.nodes {
        tick(control, completed)?;
        match node {
            Node::Terminal { value, .. } => {
                max_terminal = max_terminal.max(-value[0]);
            }
            Node::Decision {
                actions,
                terminal,
                wait_reward,
                ..
            } => {
                max_terminal = max_terminal.max(-terminal[0]);
                max_fee = max_fee.max(-wait_reward[0]);
                for action in actions {
                    tick(control, completed)?;
                    max_fee = max_fee.max(-action.reward[0]);
                }
            }
        }
    }
    let horizon =
        u32::try_from(graph.layers - 1).map_err(|_| ErrorKind::InvalidInput("table horizon"))?;
    tick(control, completed)?;
    let total_fees = (f64::from(horizon) * max_fee).next_up();
    tick(control, completed)?;
    let domain = (max_terminal + total_fees)
        .next_up()
        .min(graph.profile.parameters.bound);
    let n = graph.nodes.len();
    let mut optimal = vec![[0.0, 0.0]; n];
    let mut policy = vec![[0.0, 0.0]; n];
    let mut choices = vec![Choice::Terminal; n];
    let mut all_actions = vec![Vec::new(); n];
    let mut pruned = vec![false; n];
    let mut refined = vec![false; n];
    let cold_begin = *completed;
    table_stats.cold_setup_started_at = Some(cold_begin);
    let original = original_numeric::Numeric {
        control,
        completed,
        stats,
    };
    let mut arithmetic = table_numeric::Numeric::new(
        original,
        table_stats,
        &graph.profile,
        domain,
        max_fee,
        horizon,
    )?;
    arithmetic.table_stats.cold_setup_operations =
        Some(*arithmetic.original.completed - cold_begin);
    for state in (0..n).rev() {
        arithmetic.tick()?;
        match &graph.nodes[state] {
            Node::Terminal { value, .. } => {
                optimal[state] = *value;
                policy[state] = *value;
            }
            Node::Decision {
                layer,
                actions,
                terminal,
                wait_reward,
            } => {
                let mut best = [f64::NEG_INFINITY; 2];
                let mut chosen = None;
                for (index, action) in actions.iter().enumerate() {
                    arithmetic.tick()?;
                    let value =
                        arithmetic.backup(&graph.profile, optimal[action.next], action.reward)?;
                    if value[0] > best[0] {
                        best[0] = value[0];
                        chosen = Some(index);
                    }
                    best[1] = best[1].max(value[1]);
                    all_actions[state].push(value);
                }
                let remaining = u32::try_from(graph.layers - 1 - layer)
                    .map_err(|_| ErrorKind::InvalidInput("table remaining horizon"))?;
                let coarse =
                    arithmetic.tail_coarse(&graph.profile, *terminal, *wait_reward, remaining)?;
                arithmetic.tick()?;
                let tail = if coarse[1] <= best[0] {
                    pruned[state] = true;
                    coarse
                } else if graph.profile.parameters.lambda == 0.0 {
                    coarse
                } else {
                    refined[state] = true;
                    let mut value = *terminal;
                    for _ in 0..remaining {
                        arithmetic.tick()?;
                        arithmetic.original.stats.tail_scalar_steps += 1;
                        value = arithmetic.backup(&graph.profile, value, *wait_reward)?;
                    }
                    let intersection = [value[0].max(coarse[0]), value[1].min(coarse[1])];
                    if intersection[0] > intersection[1] {
                        return Err(ErrorKind::InvalidInput("table tail enclosures disagree"));
                    }
                    intersection
                };
                all_actions[state].push(tail);
                if tail[0] > best[0] {
                    best[0] = tail[0];
                    chosen = None;
                }
                best[1] = best[1].max(tail[1]);
                optimal[state] = best;
                if let Some(index) = chosen {
                    let action = &actions[index];
                    policy[state] =
                        arithmetic.backup(&graph.profile, policy[action.next], action.reward)?;
                    choices[state] = Choice::Action(index);
                } else {
                    policy[state] = tail;
                    choices[state] = Choice::WaitToDeadline;
                }
                if optimal[state][1] < policy[state][0] {
                    return Err(ErrorKind::InvalidInput(
                        "table optimal and policy disagreement",
                    ));
                }
            }
        }
    }
    arithmetic.tick()?;
    let gap = (optimal[graph.initial][1] - policy[graph.initial][0])
        .next_up()
        .min(graph.profile.parameters.bound);
    if !gap.is_finite() || gap < 0.0 {
        return Err(ErrorKind::InvalidInput("table policy gap"));
    }
    let digest = Digest32::of_bytes(bytes);
    arithmetic.tick()?;
    let plan = BasePlan {
        input_digest: digest,
        binding_digests: graph.bindings,
        profile_words: graph.words,
        layer_count: graph.layers,
        edge_count_including_macros: graph.edges,
        initial_state: graph.initial,
        state_layers: graph.nodes.iter().map(Node::layer).collect(),
        choices,
        optimal_value_intervals_f64: optimal,
        policy_value_intervals_f64: policy,
        action_intervals_f64: all_actions,
        tail_pruned_by_service: pruned,
        tail_refined: refined,
        root_policy_gap_upper_f64: gap,
        root_gate_met: gap <= 1e-8,
        completed_operations: *arithmetic.original.completed,
        numeric_stats: *arithmetic.original.stats,
        authority: AuthorityPosture::DENY_ALL,
    };
    Ok(ProgressTailTablePlanV1 {
        plan,
        table_stats: *arithmetic.table_stats,
    })
}

#[path = "progress_tail_input.rs"]
mod input;
#[allow(dead_code)] // The unchanged module also contains the unused old tail recursion.
#[path = "progress_tail_numeric.rs"]
mod original_numeric;
#[path = "progress_tail_table_numeric.rs"]
mod table_numeric;

#[cfg(test)]
#[path = "progress_tail_table_tests.rs"]
mod tests;
