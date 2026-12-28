//! Finite-state, finite-budget joint-generation Bellman reference.
//!
//! States summarize the whole output bundle, including any preference/belief
//! state needed for closure. Refinements may change several modalities jointly.
//! The explicit profiles are expectation and nested entropic utility, not an
//! arbitrary learned NDU/FBSDE. Every positive-mass successor needs a feasible
//! continuation. Modeled units are not measured latency. This pure numerical
//! solver neither dispatches nor authenticates a model or grants authority.
//! The conservative admission profile keeps immediate emission affordable at
//! every intermediate state. It optimizes that subset of budget-feasible policies.
//! The existing feedback owner supports one fixed-cost refinement and fixed emit
//! cost. Its 1e-12 improvement margin differs from this reference's strict `>`;
//! mapping values into that owner does not guarantee identical near-tie actions.

use std::error::Error;
use std::fmt;

#[derive(Clone, Copy, Debug, PartialEq)]
pub enum GenerationUtilityV1 {
    ExpectedValue,
    /// Risk-averse certainty equivalent with fixed positive risk aversion.
    Entropic {
        risk_aversion: f64,
    },
}

#[derive(Clone, Copy, Debug, PartialEq)]
pub struct GenerationOutcomeV1 {
    /// Positive mass. Each action's masses sum to one within 1e-12 and are
    /// normalized by their observed sum when computing conditional utility.
    pub probability: f64,
    pub next_state: usize,
}

#[derive(Clone, Debug, PartialEq)]
pub struct GenerationRefinementV1 {
    pub cost_units: u32,
    /// Registered nonnegative utility charge, applied once per refinement.
    pub utility_charge: f64,
    pub outcomes: Vec<GenerationOutcomeV1>,
}

#[derive(Clone, Debug, PartialEq)]
pub struct GenerationStateV1 {
    /// Utility of emitting the completed joint output at this state.
    pub emit_utility: f64,
    /// Includes all mandatory decoders; reserved on every realized path.
    pub emit_units: u32,
    pub refinements: Vec<GenerationRefinementV1>,
}

#[derive(Clone, Debug, PartialEq)]
pub struct GenerationControlModelV1 {
    pub states: Vec<GenerationStateV1>,
    pub budget_units: u32,
    pub horizon: u16,
    pub utility: GenerationUtilityV1,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum GenerationActionV1 {
    Emit,
    /// Index into the current state's immutable refinement list.
    Refine(usize),
}

#[derive(Clone, Copy, Debug, PartialEq)]
pub struct GenerationActionValueV1 {
    pub action: GenerationActionV1,
    pub value: f64,
    pub cost_units: u32,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum GenerationControlError {
    InvalidBounds,
    InvalidUtility,
    InvalidTransition,
    WorkLimit,
    InvalidQuery,
    NonFiniteValue,
}

impl fmt::Display for GenerationControlError {
    fn fmt(&self, output: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(output, "{self:?}")
    }
}

impl Error for GenerationControlError {}

/// Owns the exact model used to build the table; callers cannot swap transitions
/// when querying action values. No legal action means no feasible emission,
/// not successful abstention. Source/model/objective binding belongs to the
/// existing generation-rollout and execution-feedback contracts.
#[derive(Clone, Debug)]
pub struct GenerationControlSolutionV1 {
    model: GenerationControlModelV1,
    values: Vec<Option<GenerationActionValueV1>>,
}

impl GenerationControlSolutionV1 {
    fn index(&self, steps: u16, budget: u32, state: usize) -> usize {
        (usize::from(steps) * (self.model.budget_units as usize + 1) + budget as usize)
            * self.model.states.len()
            + state
    }

    pub fn decision(
        &self,
        steps: u16,
        budget: u32,
        state: usize,
    ) -> Result<Option<GenerationActionValueV1>, GenerationControlError> {
        if steps > self.model.horizon
            || budget > self.model.budget_units
            || state >= self.model.states.len()
        {
            return Err(GenerationControlError::InvalidQuery);
        }
        Ok(self.values[self.index(steps, budget, state)])
    }

    /// Full continuation values: emit has its terminal utility, not assumed 0.
    /// Ineligible actions are absent rather than assigned an attractive zero.
    pub fn action_values(
        &self,
        steps: u16,
        budget: u32,
        state: usize,
    ) -> Result<Vec<GenerationActionValueV1>, GenerationControlError> {
        self.decision(steps, budget, state)?;
        let current = &self.model.states[state];
        let mut actions = Vec::with_capacity(current.refinements.len() + 1);
        if current.emit_units > budget {
            return Ok(actions);
        }
        actions.push(GenerationActionValueV1 {
            action: GenerationActionV1::Emit,
            value: current.emit_utility,
            cost_units: current.emit_units,
        });
        if steps == 0 {
            return Ok(actions);
        }
        for (action, refinement) in current.refinements.iter().enumerate() {
            let Some(remaining) = budget.checked_sub(refinement.cost_units) else {
                continue;
            };
            let mut successors = Vec::with_capacity(refinement.outcomes.len());
            for outcome in &refinement.outcomes {
                if self.model.states[outcome.next_state].emit_units <= remaining
                    && let Some(next) =
                        self.values[self.index(steps - 1, remaining, outcome.next_state)]
                {
                    successors.push((outcome.probability, next.value));
                }
            }
            // Expected cost cannot excuse a rare unaffordable successor.
            if successors.len() != refinement.outcomes.len() {
                continue;
            }
            let continuation = continuation_value_v1(self.model.utility, &successors);
            let value = continuation - refinement.utility_charge;
            if !value.is_finite() {
                return Err(GenerationControlError::NonFiniteValue);
            }
            actions.push(GenerationActionValueV1 {
                action: GenerationActionV1::Refine(action),
                value,
                cost_units: refinement.cost_units,
            });
        }
        Ok(actions)
    }
}

/// Shared numerical rule; both callers admit positive masses and bounded values.
pub(crate) fn continuation_value_v1(
    utility: GenerationUtilityV1,
    successors: &[(f64, f64)],
) -> f64 {
    let mass: f64 = successors.iter().map(|(p, _)| p).sum();
    let mean: f64 = successors.iter().map(|(p, v)| p * v / mass).sum();
    match utility {
        GenerationUtilityV1::ExpectedValue => mean,
        GenerationUtilityV1::Entropic { risk_aversion } => {
            let spread = successors
                .iter()
                .map(|(_, v)| (risk_aversion * (v - mean)).abs())
                .fold(/*init*/ 0.0_f64, f64::max);
            if spread < 0.5 {
                // Preserve the expectation limit for small eta.
                let centered: f64 = successors
                    .iter()
                    .map(|(p, v)| p / mass * (-risk_aversion * (v - mean)).exp_m1())
                    .sum();
                mean - centered.ln_1p() / risk_aversion
            } else {
                let shift = successors
                    .iter()
                    .map(|(_, v)| -risk_aversion * (v - mean))
                    .fold(f64::NEG_INFINITY, f64::max);
                let total: f64 = successors
                    .iter()
                    .map(|(p, v)| p / mass * (-risk_aversion * (v - mean) - shift).exp())
                    .sum();
                mean - (shift + total.ln()) / risk_aversion
            }
        }
    }
}

/// Backward induction with integer pathwise budgets. Optimality is relative to
/// this supplied finite model/profile, up to floating-point arithmetic; it does
/// not establish efficacy or sufficiency of a learned state representation.
pub fn solve_generation_control_v1(
    model: GenerationControlModelV1,
) -> Result<GenerationControlSolutionV1, GenerationControlError> {
    use GenerationControlError as E;
    if model.states.is_empty()
        || model.states.len() > 256
        || model.budget_units > 4096
        || model.horizon > 32
    {
        return Err(E::InvalidBounds);
    }
    if let GenerationUtilityV1::Entropic { risk_aversion } = model.utility
        && (!risk_aversion.is_finite() || !(1e-9..=1000.0).contains(&risk_aversion))
    {
        return Err(E::InvalidUtility);
    }
    let mut edges = 0_u64;
    for state in &model.states {
        if !state.emit_utility.is_finite()
            || !(-1.0..=1.0).contains(&state.emit_utility)
            || state.emit_units == 0
            || state.emit_units > 4096
            || state.refinements.len() > 8
        {
            return Err(E::InvalidBounds);
        }
        for refinement in &state.refinements {
            if refinement.cost_units == 0
                || refinement.cost_units > 4096
                || !refinement.utility_charge.is_finite()
                || !(0.0..=1.0).contains(&refinement.utility_charge)
                || refinement.outcomes.is_empty()
                || refinement.outcomes.len() > 16
            {
                return Err(E::InvalidTransition);
            }
            let mut mass = 0.0;
            for outcome in &refinement.outcomes {
                if !outcome.probability.is_finite()
                    || !(0.0..=1.0).contains(&outcome.probability)
                    || outcome.probability == 0.0
                    || outcome.next_state >= model.states.len()
                {
                    return Err(E::InvalidTransition);
                }
                mass += outcome.probability;
            }
            if (mass - 1.0).abs() > 1e-12 {
                return Err(E::InvalidTransition);
            }
            edges += refinement.outcomes.len() as u64;
        }
    }
    let layers = u64::from(model.horizon) + 1;
    let budgets = u64::from(model.budget_units) + 1;
    let cells = layers * budgets * model.states.len() as u64;
    if cells > 500_000 || layers * budgets * edges > 8_000_000 {
        return Err(E::WorkLimit);
    }
    let mut solution = GenerationControlSolutionV1 {
        model,
        values: vec![None; cells as usize],
    };
    for steps in 0..=solution.model.horizon {
        for budget in 0..=solution.model.budget_units {
            for state in 0..solution.model.states.len() {
                let mut best: Option<GenerationActionValueV1> = None;
                for candidate in solution.action_values(steps, budget, state)? {
                    // Emit then input action order wins exact ties.
                    if best.is_none_or(|current| candidate.value > current.value) {
                        best = Some(candidate);
                    }
                }
                let index = solution.index(steps, budget, state);
                solution.values[index] = best;
            }
        }
    }
    Ok(solution)
}

#[cfg(test)]
#[path = "generation_control_tests.rs"]
mod tests;
