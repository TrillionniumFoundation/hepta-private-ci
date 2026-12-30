//! New deterministic progress graph with explicit WAIT-to-deadline macros.
use crate::MomentNduError;
use crate::MomentNduProfileV1;
use crate::WorkControlV1;
use crate::moment_ndu;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use std::error::Error;
use std::fmt;

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum ProgressTailNduErrorKindV1 {
    InvalidInput(&'static str),
    Backup(MomentNduError),
}
use ProgressTailNduErrorKindV1 as ErrorKind;

#[derive(Clone, Copy, Debug, Default, Eq, PartialEq)]
pub struct ProgressTailNduNumericStatsV1 {
    pub center_point_calls: u64,
    pub linear_backups: u64,
    pub cosh_terms: u64,
    pub log_terms: u64,
    pub geometric_nodes: u64,
    pub tail_scalar_steps: u64,
}
use ProgressTailNduNumericStatsV1 as NumericStats;

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ProgressTailNduErrorV1 {
    pub kind: ProgressTailNduErrorKindV1,
    pub completed_operations: u64,
    pub numeric_stats: ProgressTailNduNumericStatsV1,
}
impl fmt::Display for ProgressTailNduErrorV1 {
    fn fmt(&self, output: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(output, "{self:?}")
    }
}
impl Error for ProgressTailNduErrorV1 {}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum ProgressTailNduChoiceV1 {
    Terminal,
    Action(usize),
    WaitToDeadline,
}

#[derive(Clone, Debug, PartialEq)]
pub struct ProgressTailNduPlanV1 {
    pub input_digest: Digest32,
    pub binding_digests: [Digest32; 4],
    pub profile_words: [u64; 6],
    pub layer_count: usize,
    pub edge_count_including_macros: usize,
    pub initial_state: usize,
    pub state_layers: Vec<usize>,
    pub choices: Vec<ProgressTailNduChoiceV1>,
    pub optimal_value_intervals_f64: Vec<[f64; 2]>,
    pub policy_value_intervals_f64: Vec<[f64; 2]>,
    /// Each decision lists ordinary actions first and exactly one macro last.
    pub action_intervals_f64: Vec<Vec<[f64; 2]>>,
    pub tail_pruned_by_service: Vec<bool>,
    pub tail_refined: Vec<bool>,
    pub root_policy_gap_upper_f64: f64,
    pub root_gate_met: bool,
    pub completed_operations: u64,
    pub numeric_stats: ProgressTailNduNumericStatsV1,
    pub authority: AuthorityPosture,
}

pub(super) struct Action {
    pub(super) reward: [f64; 2],
    pub(super) next: usize,
}
pub(super) enum Node {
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
    pub(super) fn layer(&self) -> usize {
        match self {
            Self::Terminal { layer, .. } | Self::Decision { layer, .. } => *layer,
        }
    }
}
pub(super) struct Graph {
    pub(super) profile: MomentNduProfileV1,
    pub(super) words: [u64; 6],
    pub(super) bindings: [Digest32; 4],
    pub(super) nodes: Vec<Node>,
    pub(super) layers: usize,
    pub(super) edges: usize,
    pub(super) initial: usize,
}

fn tick(control: &WorkControlV1, completed: &mut u64) -> Result<(), ErrorKind> {
    moment_ndu::tick(control, completed).map_err(ErrorKind::Backup)
}

/// Conditional on the supplied deterministic macro model. This API does not
/// establish the caller's WAIT exchange condition or authorize model execution.
/// One counter includes parse/validation, all actions, all tails and policy work.
pub fn solve_progress_tail_ndu_tsv_controlled_v1(
    bytes: &[u8],
    control: &WorkControlV1,
) -> Result<ProgressTailNduPlanV1, ProgressTailNduErrorV1> {
    let mut completed = 0;
    let mut stats = NumericStats::default();
    solve(bytes, control, &mut completed, &mut stats).map_err(|kind| ProgressTailNduErrorV1 {
        kind,
        completed_operations: completed,
        numeric_stats: stats,
    })
}

fn solve(
    bytes: &[u8],
    control: &WorkControlV1,
    completed: &mut u64,
    stats: &mut NumericStats,
) -> Result<ProgressTailNduPlanV1, ErrorKind> {
    tick(control, completed)?;
    let graph = input::parse(bytes, control, completed)?;
    let n = graph.nodes.len();
    let mut optimal = vec![[0.0, 0.0]; n];
    let mut policy = vec![[0.0, 0.0]; n];
    let mut choices = vec![ProgressTailNduChoiceV1::Terminal; n];
    let mut all_actions = vec![Vec::new(); n];
    let mut pruned = vec![false; n];
    let mut refined = vec![false; n];
    let mut arithmetic = numeric::Numeric {
        control,
        completed,
        stats,
    };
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
                    .map_err(|_| ErrorKind::InvalidInput("tail length conversion"))?;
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
                        arithmetic.stats.tail_scalar_steps += 1;
                        value = arithmetic.backup(&graph.profile, value, *wait_reward)?;
                    }
                    // Both constructions enclose the same unique WAIT path.
                    let intersection = [value[0].max(coarse[0]), value[1].min(coarse[1])];
                    if intersection[0] > intersection[1] {
                        return Err(ErrorKind::InvalidInput("tail enclosures disagree"));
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
                    choices[state] = ProgressTailNduChoiceV1::Action(index);
                } else {
                    // The macro has one fixed policy, independent of other decisions.
                    policy[state] = tail;
                    choices[state] = ProgressTailNduChoiceV1::WaitToDeadline;
                }
                if optimal[state][1] < policy[state][0] {
                    return Err(ErrorKind::InvalidInput(
                        "optimal and policy intervals disagree",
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
        return Err(ErrorKind::InvalidInput("invalid policy gap"));
    }
    let digest = Digest32::of_bytes(bytes);
    arithmetic.tick()?;
    Ok(ProgressTailNduPlanV1 {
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
        completed_operations: *arithmetic.completed,
        numeric_stats: *arithmetic.stats,
        authority: AuthorityPosture::DENY_ALL,
    })
}

#[path = "progress_tail_input.rs"]
pub(super) mod input;
#[path = "progress_tail_numeric.rs"]
pub(super) mod numeric;

#[cfg(test)]
#[path = "progress_tail_ndu_tests.rs"]
mod tests;
