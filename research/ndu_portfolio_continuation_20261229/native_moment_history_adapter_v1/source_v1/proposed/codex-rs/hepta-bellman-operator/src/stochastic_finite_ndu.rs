//! Bounded stochastic finite-horizon NDU; no production activation.
use crate::MomentContinuationAtomV1;
use crate::MomentNduError;
use crate::MomentNduProfileV1;
use crate::WorkControlV1;
use crate::moment_ndu;
use crate::moment_ndu_enclosure;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use std::error::Error;
use std::fmt;

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum StochasticFiniteNduErrorV1 {
    InvalidInput(&'static str),
    Backup(MomentNduError),
}
impl fmt::Display for StochasticFiniteNduErrorV1 {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(f, "{self:?}")
    }
}
impl Error for StochasticFiniteNduErrorV1 {}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum StochasticFiniteNduChoiceV1 {
    Terminal,
    Action(usize),
}

/// Every declared state/action/count law concerns the exact supplied tick model, not an inferred decoder.
#[derive(Clone, Debug, PartialEq)]
pub struct StochasticFiniteNduPlanV1 {
    pub input_digest: Digest32,
    pub binding_digests: [Digest32; 4],
    pub profile_words: [u64; 6],
    pub layer_count: usize,
    pub action_count: usize,
    pub outcome_count: usize,
    pub initial_state: usize,
    pub state_layers: Vec<usize>,
    pub choices: Vec<StochasticFiniteNduChoiceV1>,
    pub optimal_value_intervals_f64: Vec<[f64; 2]>,
    pub policy_value_intervals_f64: Vec<[f64; 2]>,
    pub action_intervals_f64: Vec<Vec<[f64; 2]>>,
    pub root_policy_gap_upper_f64: f64,
    pub completed_operations: u64,
    pub authority: AuthorityPosture,
}

struct Outcome {
    count: u32,
    next: usize,
}
struct Action {
    reward: [f64; 2],
    outcomes: Vec<Outcome>,
}
enum Node {
    Terminal { layer: usize, value: [f64; 2] },
    Decision { layer: usize, actions: Vec<Action> },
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
    actions: usize,
    outcomes: usize,
    initial: usize,
}

fn tick(control: &WorkControlV1, completed: &mut u64) -> Result<(), StochasticFiniteNduErrorV1> {
    moment_ndu::tick(control, completed).map_err(StochasticFiniteNduErrorV1::Backup)
}

fn scalar(
    graph: &Graph,
    action: &Action,
    values: &[[f64; 2]],
    endpoint: usize,
    control: &WorkControlV1,
    completed: &mut u64,
) -> Result<[f64; 2], StochasticFiniteNduErrorV1> {
    let mut atoms = Vec::with_capacity(action.outcomes.len());
    for outcome in &action.outcomes {
        tick(control, completed)?;
        atoms.push(MomentContinuationAtomV1 {
            count: outcome.count,
            value: values[outcome.next][endpoint],
        });
    }
    let reward = action.reward[endpoint];
    let point = moment_ndu::evaluate(&graph.profile, &atoms, reward, control, completed)
        .map_err(StochasticFiniteNduErrorV1::Backup)?;
    Ok(moment_ndu_enclosure::enclose(
        &graph.profile,
        &atoms,
        reward,
        point.value_f64,
        control,
        completed,
    )
    .map_err(StochasticFiniteNduErrorV1::Backup)?
    .root_interval_f64)
}

fn backup(
    graph: &Graph,
    action: &Action,
    values: &[[f64; 2]],
    control: &WorkControlV1,
    completed: &mut u64,
) -> Result<[f64; 2], StochasticFiniteNduErrorV1> {
    let lo = scalar(
        graph, action, values, /*endpoint*/ 0, control, completed,
    )?;
    let hi = scalar(
        graph, action, values, /*endpoint*/ 1, control, completed,
    )?;
    if lo[0] > hi[1] {
        return Err(StochasticFiniteNduErrorV1::InvalidInput(
            "crossed action enclosure",
        ));
    }
    Ok([lo[0], hi[1]])
}

/// Parse, validate and solve one complete bounded TSV under one shared counter.
/// Returns no partial policy on error; host I/O and raw-byte hashing are bounded
/// overhead, not CPU instructions represented by completed_operations.
pub fn solve_stochastic_finite_ndu_tsv_controlled_v1(
    bytes: &[u8],
    control: &WorkControlV1,
) -> Result<StochasticFiniteNduPlanV1, StochasticFiniteNduErrorV1> {
    let mut completed = 0;
    solve_with_counter(bytes, control, &mut completed)
}

/// Shared counter for bounded in-crate graph assembly; the public API still starts at zero.
pub(crate) fn solve_with_counter(
    bytes: &[u8],
    control: &WorkControlV1,
    completed: &mut u64,
) -> Result<StochasticFiniteNduPlanV1, StochasticFiniteNduErrorV1> {
    tick(control, completed)?;
    let graph = input::parse(bytes, control, completed)?;
    let n = graph.nodes.len();
    let mut optimal = vec![[0.0, 0.0]; n];
    let mut policy = vec![[0.0, 0.0]; n];
    let mut choices = vec![StochasticFiniteNduChoiceV1::Terminal; n];
    let mut all_actions = vec![Vec::new(); n];
    for state in (0..n).rev() {
        tick(control, completed)?;
        match &graph.nodes[state] {
            Node::Terminal { value, .. } => {
                optimal[state] = *value;
                policy[state] = *value;
            }
            Node::Decision { actions, .. } => {
                let mut best = [f64::NEG_INFINITY; 2];
                let mut chosen = 0;
                for (index, action) in actions.iter().enumerate() {
                    tick(control, completed)?;
                    let interval = backup(&graph, action, &optimal, control, completed)?;
                    if interval[0] > best[0] {
                        best[0] = interval[0];
                        chosen = index;
                    }
                    best[1] = best[1].max(interval[1]);
                    all_actions[state].push(interval);
                }
                optimal[state] = best;
                let selected = &actions[chosen];
                policy[state] = backup(&graph, selected, &policy, control, completed)?;
                if optimal[state][1] < policy[state][0] {
                    return Err(StochasticFiniteNduErrorV1::InvalidInput(
                        "contradictory optimal and policy intervals",
                    ));
                }
                choices[state] = StochasticFiniteNduChoiceV1::Action(chosen);
            }
        }
    }
    let gap = (optimal[graph.initial][1] - policy[graph.initial][0])
        .next_up()
        .min(graph.profile.parameters.bound);
    if !gap.is_finite() || gap < 0.0 {
        return Err(StochasticFiniteNduErrorV1::InvalidInput("invalid root gap"));
    }
    let digest = Digest32::of_bytes(bytes);
    tick(control, completed)?;
    Ok(StochasticFiniteNduPlanV1 {
        input_digest: digest,
        binding_digests: graph.bindings,
        profile_words: graph.words,
        layer_count: graph.layers,
        action_count: graph.actions,
        outcome_count: graph.outcomes,
        initial_state: graph.initial,
        state_layers: graph.nodes.iter().map(Node::layer).collect(),
        choices,
        optimal_value_intervals_f64: optimal,
        policy_value_intervals_f64: policy,
        action_intervals_f64: all_actions,
        root_policy_gap_upper_f64: gap,
        completed_operations: *completed,
        authority: AuthorityPosture::DENY_ALL,
    })
}

#[path = "stochastic_finite_ndu_input.rs"]
mod input;

#[cfg(test)]
#[path = "stochastic_finite_ndu_tests.rs"]
mod tests;
