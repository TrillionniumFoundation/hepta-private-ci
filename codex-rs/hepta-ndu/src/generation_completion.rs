//! Finite joint generation with explicit completion and pathwise budgets.
//!
//! Unlike the conservative V1 control profile, an incomplete state may continue
//! when every positive-mass successor has a feasible path to emission within the
//! remaining horizon and budget. Completion is supplied by the caller; this
//! numerical reference does not inspect media or dispatch a decoder. Its f64
//! values optimize only the supplied finite model, without statistical or
//! floating-point error bounds or a guarantee about a learned generator.

use crate::GenerationActionV1;
use crate::GenerationActionValueV1;
use crate::GenerationControlError;
use crate::GenerationRefinementV1;
use crate::GenerationUtilityV1;
use crate::generation_control::continuation_value_v1;

#[path = "generation_execution.rs"]
mod execution;

#[path = "generation_execution_evidence.rs"]
mod execution_evidence;

pub use execution_evidence::GenerationOwnerEventKindV1;
pub use execution_evidence::GenerationOwnerEventV1;
pub use execution_evidence::GenerationOwnerObservedPathV1;
pub use execution_evidence::GenerationOwnerTraceGapV1;

pub use execution::GenerationCompletionEvidenceV1;
pub use execution::GenerationExecutionConfigV1;
pub use execution::GenerationExecutionDecisionV1;
pub use execution::GenerationExecutionError;
pub use execution::GenerationExecutionPhaseV1;
pub use execution::GenerationExecutionSessionV1;
pub use execution::GenerationExecutionSnapshotV1;
pub use execution::GenerationExecutionStopV1;

/// Caller-admitted completed output, including mandatory serialization cost.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct GenerationEmissionV1 {
    pub utility: f64,
    pub cost_units: u32,
}

#[derive(Clone, Debug, PartialEq)]
pub struct GenerationCompletionStateV1 {
    /// None means emission is not legal; it is neither zero utility nor abstain.
    pub emission: Option<GenerationEmissionV1>,
    pub refinements: Vec<GenerationRefinementV1>,
}

#[derive(Clone, Debug, PartialEq)]
pub struct GenerationCompletionModelV1 {
    pub states: Vec<GenerationCompletionStateV1>,
    pub budget_units: u32,
    /// Maximum remaining refinement decisions; emission does not consume a step.
    pub horizon: u16,
    pub utility: GenerationUtilityV1,
}

/// Owns the model used to solve the table. None at a query is infeasibility,
/// never successful completion. No actual output/authority receipt is produced.
#[derive(Clone, Debug)]
pub struct GenerationCompletionSolutionV1 {
    model: GenerationCompletionModelV1,
    values: Vec<Option<GenerationActionValueV1>>,
}

impl GenerationCompletionSolutionV1 {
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

    /// Returns only actions with feasible completion on every supported branch.
    /// A cheap future emission remains reachable even when current emission is
    /// unavailable or costs more than the remaining budget.
    pub fn action_values(
        &self,
        steps: u16,
        budget: u32,
        state: usize,
    ) -> Result<Vec<GenerationActionValueV1>, GenerationControlError> {
        self.decision(steps, budget, state)?;
        let current = &self.model.states[state];
        let mut actions = Vec::with_capacity(current.refinements.len() + 1);
        if let Some(emission) = current.emission
            && emission.cost_units <= budget
        {
            actions.push(GenerationActionValueV1 {
                action: GenerationActionV1::Emit,
                value: emission.utility,
                cost_units: emission.cost_units,
            });
        }
        if steps == 0 {
            return Ok(actions);
        }
        for (index, refinement) in current.refinements.iter().enumerate() {
            let Some(remaining) = budget.checked_sub(refinement.cost_units) else {
                continue;
            };
            let successors: Option<Vec<_>> = refinement
                .outcomes
                .iter()
                .map(|outcome| {
                    self.values[self.index(steps - 1, remaining, outcome.next_state)]
                        .map(|next| (outcome.probability, next.value))
                })
                .collect();
            let Some(successors) = successors else {
                continue;
            };
            let value =
                continuation_value_v1(self.model.utility, &successors) - refinement.utility_charge;
            if !value.is_finite() {
                return Err(GenerationControlError::NonFiniteValue);
            }
            actions.push(GenerationActionValueV1 {
                action: GenerationActionV1::Refine(index),
                value,
                cost_units: refinement.cost_units,
            });
        }
        Ok(actions)
    }
}

/// Bounded backward induction for expectation or fixed-risk nested entropic
/// utility. Refine consumes positive budget and one horizon step. Emit wins
/// exact ties, followed by input refinement order; near ties have no error claim.
pub fn solve_generation_completion_v1(
    model: GenerationCompletionModelV1,
) -> Result<GenerationCompletionSolutionV1, GenerationControlError> {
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
        if state.refinements.len() > 8
            || state.emission.is_some_and(|emission| {
                !emission.utility.is_finite()
                    || !(-1.0..=1.0).contains(&emission.utility)
                    || !(1..=4096).contains(&emission.cost_units)
            })
        {
            return Err(E::InvalidBounds);
        }
        for refinement in &state.refinements {
            if !(1..=4096).contains(&refinement.cost_units)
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
    let mut solution = GenerationCompletionSolutionV1 {
        model,
        values: vec![None; cells as usize],
    };
    for steps in 0..=solution.model.horizon {
        for budget in 0..=solution.model.budget_units {
            for state in 0..solution.model.states.len() {
                let mut best: Option<GenerationActionValueV1> = None;
                for candidate in solution.action_values(steps, budget, state)? {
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
#[path = "generation_completion_tests.rs"]
mod tests;
