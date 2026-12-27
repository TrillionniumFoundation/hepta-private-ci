//! Complete joint action estimation, including terminal stochastic decoding.
//!
//! Research profile: all four decoders complete; their joint quality may be
//! random. Model terminal predictions never acknowledge actual output execution.

use std::error::Error;
use std::fmt;

use codex_hepta_bellman_operator::JointEntropicActionTableV1;
use codex_hepta_bellman_operator::WorkControlV1;
use codex_hepta_bellman_operator::evaluate_joint_action_table_controlled_v1;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use super::JointPortfolioError;
use super::JointPortfolioValuatorV1;
use super::joint_portfolio_refine_id_v1;
use super::joint_portfolio_state_id_v1;
use crate::modality_portfolio::ActionV1;
use crate::modality_portfolio::ActionValueV1;
use crate::modality_portfolio::PortfolioError;
use crate::modality_portfolio::SessionV1;
use crate::modality_portfolio::SnapshotV1;

/// Exact execution snapshot and declared sufficient generator/decoder context.
/// Context identity is not evidence that it captures every relevant variable.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct PortfolioJointContextV1 {
    pub snapshot: SnapshotV1,
    pub generation_context: Digest32,
}

/// Complete legal-action table and the owner's one selected pending action.
/// The terminal state belongs to the model, not the execution acknowledgement.
#[derive(Clone, Debug, PartialEq)]
pub struct JointEmissionDecisionV1 {
    pub before: SnapshotV1,
    pub after: SnapshotV1,
    pub generation_context: Digest32,
    pub state_id: StableId,
    pub terminal_state_id: StableId,
    pub model_digest: Digest32,
    pub target_digest: Digest32,
    pub table: JointEntropicActionTableV1,
    pub selected: ActionValueV1,
    pub authority: AuthorityPosture,
}

#[derive(Clone, Debug, PartialEq)]
pub enum JointEmissionError {
    Portfolio(JointPortfolioError),
    MissingTerminalContinuation(StableId),
    NonzeroTerminalContinuation {
        terminal_state_id: StableId,
        value: f64,
    },
    UnexpectedEmitSuccessor {
        expected: StableId,
        actual: StableId,
    },
    RefinementReachedTerminal {
        action_id: StableId,
    },
}

impl fmt::Display for JointEmissionError {
    fn fmt(&self, output: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(output, "{self:?}")
    }
}

impl Error for JointEmissionError {
    fn source(&self) -> Option<&(dyn Error + 'static)> {
        match self {
            Self::Portfolio(error) => Some(error),
            Self::MissingTerminalContinuation(_)
            | Self::NonzeroTerminalContinuation { .. }
            | Self::UnexpectedEmitSuccessor { .. }
            | Self::RefinementReachedTerminal { .. } => None,
        }
    }
}

impl From<JointPortfolioError> for JointEmissionError {
    fn from(error: JointPortfolioError) -> Self {
        Self::Portfolio(error)
    }
}

/// Emit uses the same fitted joint model as named refinement actions.
pub fn joint_portfolio_emit_id_v1() -> Result<StableId, PortfolioError> {
    StableId::new("mp1-emit-v1").map_err(|_| PortfolioError::InvalidConfiguration)
}

/// Dedicated terminal namespace for the all-decoders-complete research profile.
/// The contract identifies net-outcome units and semantics; hashing it does not
/// authenticate measured utility or prove that a decoder actually completed.
pub fn joint_portfolio_terminal_id_v1(
    contract_digest: Digest32,
) -> Result<StableId, PortfolioError> {
    if contract_digest.is_zero() {
        return Err(PortfolioError::InvalidConfiguration);
    }
    let mut bytes = b"hepta.mp1.all-decoders-complete-terminal.v1\0".to_vec();
    bytes.extend_from_slice(contract_digest.as_array());
    StableId::new(format!("mp1-terminal-{}", Digest32::of_bytes(&bytes)))
        .map_err(|_| PortfolioError::InvalidConfiguration)
}

impl JointPortfolioValuatorV1 {
    /// Evaluate every legal action, including stochastic Emit, before one owner
    /// mutation. All returned errors leave the entire session unchanged.
    ///
    /// Emit outcomes contain terminal NET utility, with soft costs included once.
    /// Every Emit atom must reach the dedicated terminal with continuation zero.
    /// The owner still charges decoder MACs and waits for actual output digests.
    /// Work control covers this complete table, not a cumulative session budget.
    pub fn choose_joint_emit(
        &self,
        session: &mut SessionV1,
        context: PortfolioJointContextV1,
        control: &WorkControlV1,
    ) -> Result<JointEmissionDecisionV1, JointEmissionError> {
        control
            .checkpoint(/*completed_operations*/ 0)
            .map_err(JointPortfolioError::WorkControl)?;
        let before = session.snapshot();
        let specs = session.action_specs().map_err(JointPortfolioError::Owner)?;
        if session.objective_identity() != (self.objective_index, self.objective_digest) {
            return Err(JointPortfolioError::ObjectiveMismatch.into());
        }
        if context.snapshot != before {
            return Err(JointPortfolioError::SnapshotMismatch.into());
        }
        let state_id = joint_portfolio_state_id_v1(session, context.generation_context)
            .map_err(JointPortfolioError::Owner)?;
        let terminal_state_id = joint_portfolio_terminal_id_v1(self.target.contract_digest())
            .map_err(JointPortfolioError::Owner)?;
        if specs
            .iter()
            .any(|spec| spec.eligible && spec.action == ActionV1::Emit)
        {
            let continuation = self
                .target
                .continuation_value(&terminal_state_id)
                .ok_or_else(|| {
                    JointEmissionError::MissingTerminalContinuation(terminal_state_id.clone())
                })?;
            if continuation != 0.0 {
                return Err(JointEmissionError::NonzeroTerminalContinuation {
                    terminal_state_id,
                    value: continuation,
                });
            }
        }
        let actions = specs
            .iter()
            .filter(|spec| spec.eligible)
            .map(|spec| match spec.action {
                ActionV1::Emit => joint_portfolio_emit_id_v1(),
                ActionV1::Refine(modality) => joint_portfolio_refine_id_v1(modality),
            })
            .collect::<Result<Vec<_>, _>>()
            .map_err(JointPortfolioError::Owner)?;
        let table = evaluate_joint_action_table_controlled_v1(
            &self.model,
            &state_id,
            &actions,
            &self.target,
            control,
        )
        .map_err(JointPortfolioError::Estimation)?;

        let mut estimates = table.estimates().iter();
        let mut values = Vec::with_capacity(specs.len());
        for spec in specs {
            let value = if spec.eligible {
                let estimate = estimates
                    .next()
                    .ok_or(JointPortfolioError::Owner(PortfolioError::InvalidTable))?;
                for atom in &estimate.source.atoms {
                    match spec.action {
                        ActionV1::Emit => {
                            if atom.next_state_id != terminal_state_id {
                                return Err(JointEmissionError::UnexpectedEmitSuccessor {
                                    expected: terminal_state_id,
                                    actual: atom.next_state_id.clone(),
                                });
                            }
                        }
                        ActionV1::Refine(_) => {
                            if atom.next_state_id == terminal_state_id {
                                return Err(JointEmissionError::RefinementReachedTerminal {
                                    action_id: estimate.source.action_id.clone(),
                                });
                            }
                        }
                    }
                }
                estimate.value_f64
            } else {
                0.0
            };
            values.push(ActionValueV1 {
                action: spec.action,
                value,
                cost_macs: spec.cost_macs,
            });
        }
        control
            .checkpoint(table.structural_work_units())
            .map_err(JointPortfolioError::WorkControl)?;
        let selected = session
            .choose(
                before.session_id,
                before.version,
                before.joint_digest(),
                &values,
            )
            .map_err(JointPortfolioError::Owner)?;
        Ok(JointEmissionDecisionV1 {
            before,
            after: session.snapshot(),
            generation_context: context.generation_context,
            state_id,
            terminal_state_id,
            model_digest: self.model.digest(),
            target_digest: self.target.digest(),
            table,
            selected,
            authority: AuthorityPosture::DENY_ALL,
        })
    }
}

#[cfg(test)]
#[path = "joint_emission_tests.rs"]
mod tests;
