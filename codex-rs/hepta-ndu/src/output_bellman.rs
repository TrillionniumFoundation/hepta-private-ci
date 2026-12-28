//! Finite feedback optimization over four-output bundles.
//!
//! Utilities, costs and transition laws come from the model owner. This module
//! can price actions and follow observed branches. It cannot execute kernels or
//! establish that predictions match actual outcomes. The fixed-cost MP1
//! protocol and its requirement to emit all four outputs are unchanged.

use std::collections::BTreeMap;
use std::collections::BTreeSet;
use std::error::Error;
use std::fmt;

const ALL_OUTPUTS: u8 = 0b1111;
const MAX_NODES: usize = 4_096;
const MAX_BRANCHES: usize = 128;
const MAX_EDGES: usize = 65_536;
const MAX_STATES: usize = 32_768;
const MAX_VISITS: usize = 4_194_304;
const MAX_REFINEMENTS: u16 = 64;
// At most 65 additive stages, gamma times a span and weighted sums fit f64.
const MAX_MAGNITUDE: f64 = 1e100;

/// Masks use text=1, audio=2, image=4, video=8. An action can jointly refine
/// or emit multiple heads. Masks of different actions may overlap.
#[derive(Clone, Copy, Debug, Eq, Ord, PartialEq, PartialOrd)]
pub enum OutputActionV1 {
    Emit(u8),
    Refine(u8),
}

/// Positive integer frequency. Probability = weight / sum(weight) per action.
/// The successor must identify an observable information state.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct OutputBranchV1 {
    pub successor: usize,
    pub weight: u32,
}

/// Supply one net utility per bundle, including interactions and deterministic
/// fees. MACs constrain physical feasibility separately and are never repriced.
#[derive(Clone, Debug, PartialEq)]
pub struct OutputOfferV1 {
    pub action: OutputActionV1,
    pub cost_macs: u64,
    pub utility: f64,
    /// Empty for Emit. Nonempty for Refine.
    pub branches: Vec<OutputBranchV1>,
}

#[derive(Clone, Copy, Debug, Eq, Ord, PartialEq, PartialOrd)]
pub struct OutputStateV1 {
    pub node: usize,
    pub remaining_macs: u64,
    pub remaining_refinements: u16,
}

#[derive(Clone, Debug, PartialEq)]
pub struct OutputProblemV1 {
    /// Post-encoder state. Subtract initialization and planner reservations
    /// upstream. A node must contain all action-relevant information other
    /// than the two remaining resources tracked here.
    pub initial: OutputStateV1,
    /// Every terminal mask must include these bits. Zero allows any nonempty set.
    pub required_mask: u8,
    /// Nonnegative risk aversion. Zero selects conditional expectation.
    pub gamma: f64,
    /// Applied outside the conditional certainty equivalent.
    pub discount: f64,
    pub nodes: Vec<Vec<OutputOfferV1>>,
}

#[derive(Clone, Debug, PartialEq)]
pub struct OutputDecisionV1 {
    pub action: OutputActionV1,
    pub cost_macs: u64,
    pub value: f64,
    /// Only feasible actions appear. Mask missing entries in training.
    pub q_values: BTreeMap<OutputActionV1, f64>,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum OutputPlanError {
    InvalidProfile,
    InvalidOffer,
    DuplicateAction,
    InvalidBranch,
    WorkLimit,
    Infeasible,
    InvalidFeedback,
}

impl fmt::Display for OutputPlanError {
    fn fmt(&self, output: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(output, "{self:?}")
    }
}

impl Error for OutputPlanError {}

/// Immutable plan tied to one model snapshot by a borrow.
#[derive(Debug)]
pub struct OutputPlanV1<'a> {
    problem: &'a OutputProblemV1,
    decisions: BTreeMap<OutputStateV1, Option<OutputDecisionV1>>,
    visits: usize,
}

impl OutputProblemV1 {
    fn validate(&self) -> Result<(), OutputPlanError> {
        if self.nodes.len() > MAX_NODES
            || self.initial.node >= self.nodes.len()
            || self.initial.remaining_refinements > MAX_REFINEMENTS
            || self.required_mask > ALL_OUTPUTS
            || !(0.0..=MAX_MAGNITUDE).contains(&self.gamma)
            || !(0.0..=1.0).contains(&self.discount)
        {
            return Err(OutputPlanError::InvalidProfile);
        }
        let mut edges = 0;
        for node in &self.nodes {
            let mut seen = BTreeSet::new();
            for offer in node {
                let (mask, valid_branches) = match offer.action {
                    OutputActionV1::Emit(mask) => (mask, offer.branches.is_empty()),
                    OutputActionV1::Refine(mask) => {
                        (mask, (1..=MAX_BRANCHES).contains(&offer.branches.len()))
                    }
                };
                if !(1..=ALL_OUTPUTS).contains(&mask)
                    || offer.cost_macs == 0
                    || !(-MAX_MAGNITUDE..=MAX_MAGNITUDE).contains(&offer.utility)
                    || !valid_branches
                {
                    return Err(OutputPlanError::InvalidOffer);
                }
                if !seen.insert(offer.action) {
                    return Err(OutputPlanError::DuplicateAction);
                }
                edges += offer.branches.len();
                if edges > MAX_EDGES {
                    return Err(OutputPlanError::WorkLimit);
                }
                if offer
                    .branches
                    .iter()
                    .any(|b| b.weight == 0 || b.successor >= self.nodes.len())
                {
                    return Err(OutputPlanError::InvalidBranch);
                }
            }
        }
        Ok(())
    }
}

// Neumaier compensated summation, especially for signed risk-neutral returns.
fn sum(values: impl Iterator<Item = f64>) -> f64 {
    let mut total: f64 = 0.0;
    let mut correction = 0.0;
    for value in values {
        let next = total + value;
        correction += if total.abs() >= value.abs() {
            (total - next) + value
        } else {
            (value - next) + total
        };
        total = next;
    }
    total + correction
}

fn certainty_equivalent(values: &[(f64, f64)], gamma: f64) -> f64 {
    let lo = values.iter().map(|x| x.0).fold(f64::INFINITY, f64::min);
    let hi = values.iter().map(|x| x.0).fold(f64::NEG_INFINITY, f64::max);
    if lo == hi {
        return lo;
    }
    let mass = sum(values.iter().map(|x| x.1));
    let span = gamma * (hi - lo);
    let ce = if span <= 32.0 {
        let mean = sum(values.iter().map(|&(x, w)| w * x)) / mass;
        if gamma == 0.0 {
            return mean.clamp(lo, hi);
        }
        // With z = gamma*(mean - x), E[z]=0. Compute E[exp(z)-1-z]/gamma
        // before multiplying by gamma, so even a sub-epsilon risk premium
        // around a zero mean can influence the selected action.
        let premium = sum(values.iter().map(|&(x, w)| {
            let delta = mean - x;
            let z = gamma * delta;
            if z.abs() <= 0.001 {
                // (exp(z)-1-z)/gamma through z^6. Relative remainder < 5e-19.
                let poly = 0.5 + z * (1.0 / 6.0 + z * (1.0 / 24.0 + z * (1.0 / 120.0 + z / 720.0)));
                w * delta * z * poly
            } else {
                w * (z.exp_m1() - z) / gamma
            }
        })) / mass;
        let excess = gamma * premium;
        let ratio = if excess == 0.0 {
            1.0
        } else {
            excess.ln_1p() / excess
        };
        mean - premium * ratio
    } else {
        // At least one strictly positive mass multiplies exp(0), even when
        // every other supported outcome underflows in this representation.
        let total = sum(values.iter().map(|&(x, w)| w * (-gamma * (x - lo)).exp()));
        lo - (total / mass).ln() / gamma
    };
    ce.clamp(lo, hi)
}

impl OutputStateV1 {
    fn after_refinement(self, cost_macs: u64, node: usize) -> Option<Self> {
        Some(Self {
            node,
            remaining_macs: self.remaining_macs.checked_sub(cost_macs)?,
            remaining_refinements: self.remaining_refinements.checked_sub(1)?,
        })
    }
}

impl OutputPlanV1<'_> {
    /// Retrieve the action and the complete feasible Q table for a state
    /// reached during solution. Never use an infeasible branch as a zero label.
    pub fn decision(&self, state: OutputStateV1) -> Option<&OutputDecisionV1> {
        self.decisions.get(&state)?.as_ref()
    }

    /// Map actual feedback after the selected refinement to its budgeted state.
    /// Reject terminal, unknown and off-policy transitions. The caller owns
    /// kernel dispatch, confirmation and replanning for changed models.
    pub fn observe(
        &self,
        state: OutputStateV1,
        successor: usize,
    ) -> Result<OutputStateV1, OutputPlanError> {
        let bad = OutputPlanError::InvalidFeedback;
        let decision = self.decision(state).ok_or(bad)?;
        if !self.problem.nodes[state.node].iter().any(|offer| {
            offer.action == decision.action
                && offer.branches.iter().any(|b| b.successor == successor)
        }) {
            return Err(bad);
        }
        state
            .after_refinement(decision.cost_macs, successor)
            .ok_or(bad)
    }

    fn backup(&mut self, state: OutputStateV1) -> Result<Option<f64>, OutputPlanError> {
        if let Some(cached) = self.decisions.get(&state) {
            return Ok(cached.as_ref().map(|d| d.value));
        }
        if self.decisions.len() >= MAX_STATES {
            return Err(OutputPlanError::WorkLimit);
        }
        // Reserve a memo slot before recursion. Refinement depth always falls,
        // even when the same model node is revisited.
        self.decisions.insert(state, None);
        let mut best: Option<(f64, OutputActionV1, u64)> = None;
        let mut q_values = BTreeMap::new();
        'actions: for offer in &self.problem.nodes[state.node] {
            if offer.cost_macs > state.remaining_macs {
                continue;
            }
            let value = match offer.action {
                OutputActionV1::Emit(mask) => {
                    if mask & self.problem.required_mask != self.problem.required_mask {
                        continue;
                    }
                    offer.utility
                }
                OutputActionV1::Refine(_) => {
                    if state.remaining_refinements == 0 {
                        continue;
                    }
                    self.visits += offer.branches.len();
                    if self.visits > MAX_VISITS {
                        return Err(OutputPlanError::WorkLimit);
                    }
                    let mut samples = Vec::with_capacity(offer.branches.len());
                    for branch in &offer.branches {
                        let Some(next) = state.after_refinement(offer.cost_macs, branch.successor)
                        else {
                            continue 'actions;
                        };
                        // Every supported realization must admit a legal emission,
                        // including those with tiny probability or zero discount.
                        let Some(next_value) = self.backup(next)? else {
                            continue 'actions;
                        };
                        samples.push((next_value, f64::from(branch.weight)));
                    }
                    let ce = certainty_equivalent(&samples, self.problem.gamma);
                    offer.utility + self.problem.discount * ce
                }
            };
            q_values.insert(offer.action, value);
            // Strict max. Exact ties favor emission, then the lower mask.
            if best.is_none_or(|(v, a, _)| value > v || (value == v && offer.action < a)) {
                best = Some((value, offer.action, offer.cost_macs));
            }
        }
        if let Some((value, action, cost_macs)) = best {
            let decision = OutputDecisionV1 {
                action,
                cost_macs,
                value,
                q_values,
            };
            self.decisions.insert(state, Some(decision));
            Ok(Some(value))
        } else {
            Ok(None)
        }
    }
}

/// Optimize over all admissible feedback policies for a supplied finite model,
/// subject to floating-point precision and bounded work. Cycles in model
/// coordinates terminate via the strictly falling refinement horizon.
pub fn solve_output_portfolio_v1(
    problem: &OutputProblemV1,
) -> Result<OutputPlanV1<'_>, OutputPlanError> {
    problem.validate()?;
    let mut plan = OutputPlanV1 {
        problem,
        decisions: BTreeMap::new(),
        visits: 0,
    };
    plan.backup(problem.initial)?
        .ok_or(OutputPlanError::Infeasible)?;
    Ok(plan)
}

#[cfg(test)]
#[path = "output_bellman_tests.rs"]
mod tests;
