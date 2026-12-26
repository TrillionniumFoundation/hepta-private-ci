//! Bind complete finite-model payoffs before the original session is created.
//!
//! This does not accept an advisory action or an arbitrary current-action score.
//! Costs, support, probabilities, horizon and legal emission slots remain those
//! of the caller's fixed structural model. The existing solver computes every
//! continuation and the existing session still owns begin/observe/completion.
//! Digests bind the declared scope; they do not prove learned-state sufficiency,
//! payoff calibration, physical cost, authentic model weights or dispatch rights.

use std::error::Error;
use std::fmt;

use codex_hepta_types::Digest32;

use crate::GenerationCompletionModelV1;
use crate::GenerationExecutionConfigV1;
use crate::GenerationExecutionError;
use crate::GenerationExecutionSessionV1;
use crate::GenerationExecutionSnapshotV1;
use crate::GenerationUtilityV1;

/// Fixed meaning and producer for one entire finite control problem.
/// Physical profile covers the ordered state/action graph and its real caller.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct GenerationContinuationScopeV1 {
    pub objective_digest: Digest32,
    pub utility_unit_digest: Digest32,
    pub physical_profile_digest: Digest32,
    pub value_model_digest: Digest32,
    pub task_digest: Digest32,
    pub observation_digest: Digest32,
    pub utility: GenerationUtilityV1,
}

/// Complete primitive payoffs, not a partial table of candidate Q values.
/// Terminal None must match an already-illegal emission slot exactly. A finite
/// forecast never makes an unavailable Emit legal or supplies actual output.
#[derive(Clone, Debug)]
pub struct GenerationContinuationPayoffsV1 {
    pub scope: GenerationContinuationScopeV1,
    pub terminal_utilities: Vec<Option<f64>>,
    pub refinement_charges: Vec<Vec<f64>>,
}

/// Numerical binding only; no authority, physical completion or error bound.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct GenerationContinuationReceiptV1 {
    scope: GenerationContinuationScopeV1,
    admitted_model_digest: Digest32,
    initial: GenerationExecutionSnapshotV1,
    terminal_values: u16,
    refinement_charges: u16,
}

impl GenerationContinuationReceiptV1 {
    pub fn scope(&self) -> GenerationContinuationScopeV1 {
        self.scope
    }

    pub fn admitted_model_digest(&self) -> Digest32 {
        self.admitted_model_digest
    }

    pub fn initial(&self) -> GenerationExecutionSnapshotV1 {
        self.initial
    }

    pub fn terminal_values(&self) -> u16 {
        self.terminal_values
    }

    pub fn refinement_charges(&self) -> u16 {
        self.refinement_charges
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum GenerationContinuationInputError {
    ScopeMismatch,
    IncompletePayoffs,
    IllegalEmissionSlot,
    InvalidPayoff,
    Execution(GenerationExecutionError),
}

impl fmt::Display for GenerationContinuationInputError {
    fn fmt(&self, output: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(output, "{self:?}")
    }
}

impl Error for GenerationContinuationInputError {}

/// Starts exactly the original finite-model execution session with complete new
/// numerical payoffs. It performs one original solver call, via Session::new.
/// No API here can replace an in-flight session or install a different model
/// after an action. Later plan/begin queries retain this one immutable table.
///
/// The caller must separately bind expected_scope and the structural model to
/// the registered physical profile, and prove the intended state/law semantics.
/// This constructor validates consistency and finite numerical bounds only.
pub fn start_generation_continuation_v1(
    config: GenerationExecutionConfigV1,
    mut structural_model: GenerationCompletionModelV1,
    expected_scope: GenerationContinuationScopeV1,
    payoffs: GenerationContinuationPayoffsV1,
) -> Result<
    (
        GenerationExecutionSessionV1,
        GenerationContinuationReceiptV1,
    ),
    GenerationContinuationInputError,
> {
    use GenerationContinuationInputError as E;
    let identities = [
        expected_scope.objective_digest,
        expected_scope.utility_unit_digest,
        expected_scope.physical_profile_digest,
        expected_scope.value_model_digest,
        expected_scope.task_digest,
        expected_scope.observation_digest,
    ];
    if identities.iter().any(|value| value.is_zero())
        || payoffs.scope != expected_scope
        || structural_model.utility != expected_scope.utility
        || config.task_digest != expected_scope.task_digest
        || config.initial_observation_digest != expected_scope.observation_digest
    {
        return Err(E::ScopeMismatch);
    }
    if structural_model.states.is_empty()
        || structural_model.states.len() > 256
        || payoffs.terminal_utilities.len() != structural_model.states.len()
        || payoffs.refinement_charges.len() != structural_model.states.len()
    {
        return Err(E::IncompletePayoffs);
    }
    let mut terminal_values = 0_u16;
    let mut refinement_charges = 0_u16;
    for ((state, terminal), charges) in structural_model
        .states
        .iter()
        .zip(&payoffs.terminal_utilities)
        .zip(&payoffs.refinement_charges)
    {
        if state.refinements.len() > 8 || charges.len() != state.refinements.len() {
            return Err(E::IncompletePayoffs);
        }
        if state.emission.is_some() != terminal.is_some() {
            return Err(E::IllegalEmissionSlot);
        }
        if let Some(value) = terminal {
            if !value.is_finite() || !(-1.0..=1.0).contains(value) {
                return Err(E::InvalidPayoff);
            }
            terminal_values += 1;
        }
        if charges
            .iter()
            .any(|value| !value.is_finite() || !(0.0..=1.0).contains(value))
        {
            return Err(E::InvalidPayoff);
        }
        refinement_charges += charges.len() as u16;
    }
    // All payoff slots have been checked before any owner or modeled spending.
    // Only the following two primitive numerical fields can change.
    for ((state, terminal), charges) in structural_model
        .states
        .iter_mut()
        .zip(payoffs.terminal_utilities)
        .zip(payoffs.refinement_charges)
    {
        if let (Some(emission), Some(value)) = (&mut state.emission, terminal) {
            emission.utility = value;
        }
        for (refinement, charge) in state.refinements.iter_mut().zip(charges) {
            refinement.utility_charge = charge;
        }
    }
    let session =
        GenerationExecutionSessionV1::new(config, structural_model).map_err(E::Execution)?;
    let receipt = GenerationContinuationReceiptV1 {
        scope: expected_scope,
        admitted_model_digest: session.observed_path().finite_model_projection_digest(),
        initial: session.snapshot(),
        terminal_values,
        refinement_charges,
    };
    Ok((session, receipt))
}

#[cfg(test)]
#[path = "generation_continuation_input_tests.rs"]
mod tests;
