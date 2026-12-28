//! MP1 composition with a frozen empirical joint Bellman model.
//!
//! This exact-state research profile evaluates every eligible refinement before
//! one owner mutation. It does not authenticate supplied emission outcomes or
//! turn the fitted empirical law into a population guarantee.

use std::error::Error;
use std::fmt;

use codex_hepta_bellman_operator::FrozenJointEntropicTargetV1;
use codex_hepta_bellman_operator::JointActionTableError;
use codex_hepta_bellman_operator::JointEntropicActionTableV1;
use codex_hepta_bellman_operator::JointWorldModelV1;
use codex_hepta_bellman_operator::WorkControlError;
use codex_hepta_bellman_operator::WorkControlV1;
use codex_hepta_bellman_operator::evaluate_joint_action_table_controlled_v1;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::modality_portfolio::ActionV1;
use crate::modality_portfolio::ActionValueV1;
use crate::modality_portfolio::ModalityV1;
use crate::modality_portfolio::PolicyV1;
use crate::modality_portfolio::PortfolioError;
use crate::modality_portfolio::SessionV1;
use crate::modality_portfolio::SnapshotV1;

#[path = "joint_emission.rs"]
mod joint_emission;
#[path = "joint_episode.rs"]
mod joint_episode;

pub use joint_emission::JointEmissionDecisionV1;
pub use joint_emission::JointEmissionError;
pub use joint_emission::PortfolioJointContextV1;
pub use joint_emission::joint_portfolio_emit_id_v1;
pub use joint_emission::joint_portfolio_terminal_id_v1;
pub use joint_episode::JointPortfolioEpisodeIdentityV1;
pub use joint_episode::JointPortfolioEpisodeV1;

/// Explicit emission value for the exact pre-decision execution snapshot.
/// Source and contract identities are declarations, not independent verification.
#[derive(Clone, Debug, PartialEq)]
pub struct PortfolioEmitValueV1 {
    pub snapshot: SnapshotV1,
    /// Declared generator/encoder version and all conditioning, cache, belief
    /// or noise state outside the MP1 latent/physical-budget snapshot.
    pub generation_context: Digest32,
    pub value: f64,
    pub source_digest: Digest32,
    pub contract_digest: Digest32,
    /// Frozen estimation identity, including the entropic risk parameter.
    /// This binds the declaration; it does not verify the supplied value.
    pub target_digest: Digest32,
}

/// Full estimation record plus the MP1 owner's one selected pending action.
#[derive(Clone, Debug, PartialEq)]
pub struct JointPortfolioDecisionV1 {
    pub before: SnapshotV1,
    pub after: SnapshotV1,
    pub state_id: StableId,
    pub model_digest: Digest32,
    pub target_digest: Digest32,
    pub emission: PortfolioEmitValueV1,
    pub refinements: Option<JointEntropicActionTableV1>,
    pub selected: ActionValueV1,
    pub authority: AuthorityPosture,
}

/// Frozen model/continuation pair tied to one task/profile identity.
/// Actual refinement and decoder confirmations remain owned by the MP1 session.
#[derive(Clone, Debug)]
pub struct JointPortfolioValuatorV1 {
    model: JointWorldModelV1,
    target: FrozenJointEntropicTargetV1,
    objective_index: u32,
    objective_digest: Digest32,
}

#[derive(Clone, Debug, PartialEq)]
pub enum JointPortfolioError {
    InvalidObjective,
    ObjectiveMismatch,
    SnapshotMismatch,
    InvalidEmission,
    ContractMismatch,
    EmissionTargetMismatch,
    Owner(PortfolioError),
    Estimation(JointActionTableError),
    WorkControl(WorkControlError),
}

impl fmt::Display for JointPortfolioError {
    fn fmt(&self, output: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(output, "{self:?}")
    }
}

impl Error for JointPortfolioError {}

/// Reusable *exact* ready-state encoding for the fixed MP1 profile. Session ID
/// and version are deliberately excluded; the execution snapshot is checked
/// separately. Latents, budget, counts, policy and task identity cannot alias through
/// reusing the initial encoder context. This profile provides no generalization
/// to unseen latent states. The caller must supply a sufficient outside context;
/// hashing its declaration does not establish that statistical assumption.
pub fn joint_portfolio_state_id_v1(
    session: &SessionV1,
    generation_context: Digest32,
) -> Result<StableId, PortfolioError> {
    session.action_specs()?;
    if generation_context.is_zero() {
        return Err(PortfolioError::InvalidConfiguration);
    }
    let snapshot = session.snapshot();
    let (objective_index, objective_digest) = session.objective_identity();
    let mut bytes = b"hepta.mp1.exact-latents-budget-counts-policy-objective.v1\0".to_vec();
    bytes.extend_from_slice(generation_context.as_array());
    bytes.extend_from_slice(&objective_index.to_be_bytes());
    bytes.extend_from_slice(objective_digest.as_array());
    bytes.extend_from_slice(&snapshot.remaining_macs.to_be_bytes());
    match session.policy() {
        PolicyV1::Adaptive => bytes.push(0),
        PolicyV1::Clean => bytes.push(1),
        PolicyV1::Committed(plan) => {
            bytes.push(2);
            bytes.push(plan.len() as u8);
            bytes.extend(plan.iter().map(|modality| *modality as u8));
        }
    }
    for count in snapshot.counts {
        bytes.extend_from_slice(&count.to_be_bytes());
    }
    for latent in snapshot.latent_digests {
        bytes.extend_from_slice(latent.as_array());
    }
    StableId::new(format!("mp1-{}", Digest32::of_bytes(&bytes)))
        .map_err(|_| PortfolioError::InvalidConfiguration)
}

/// Named action encoding avoids confusing MP1's audio/image order with E64's.
pub fn joint_portfolio_refine_id_v1(modality: ModalityV1) -> Result<StableId, PortfolioError> {
    StableId::new(match modality {
        ModalityV1::Text => "mp1-refine-text-v1",
        ModalityV1::Audio => "mp1-refine-audio-v1",
        ModalityV1::Image => "mp1-refine-image-v1",
        ModalityV1::Video => "mp1-refine-video-v1",
    })
    .map_err(|_| PortfolioError::InvalidConfiguration)
}

impl JointPortfolioValuatorV1 {
    pub fn new(
        model: JointWorldModelV1,
        target: FrozenJointEntropicTargetV1,
        objective_index: u32,
        objective_digest: Digest32,
    ) -> Result<Self, JointPortfolioError> {
        if objective_index >= 8 || objective_digest.is_zero() {
            return Err(JointPortfolioError::InvalidObjective);
        }
        Ok(Self {
            model,
            target,
            objective_index,
            objective_digest,
        })
    }

    /// Complete evaluation, then one MP1 choose. Every error leaves the entire
    /// session unchanged. Ineligible actions carry protocol zeros; an eligible
    /// unsupported action is an error, never a zero-valued substitute.
    /// Structural work is for this table only and is distinct from charged MACs.
    pub fn choose(
        &self,
        session: &mut SessionV1,
        emission: PortfolioEmitValueV1,
        control: &WorkControlV1,
    ) -> Result<JointPortfolioDecisionV1, JointPortfolioError> {
        control
            .checkpoint(/*completed_operations*/ 0)
            .map_err(JointPortfolioError::WorkControl)?;
        let before = session.snapshot();
        let specs = session.action_specs().map_err(JointPortfolioError::Owner)?;
        if session.objective_identity() != (self.objective_index, self.objective_digest) {
            return Err(JointPortfolioError::ObjectiveMismatch);
        }
        if emission.snapshot != before {
            return Err(JointPortfolioError::SnapshotMismatch);
        }
        if !emission.value.is_finite() || emission.source_digest.is_zero() {
            return Err(JointPortfolioError::InvalidEmission);
        }
        if emission.contract_digest != self.target.contract_digest() {
            return Err(JointPortfolioError::ContractMismatch);
        }
        if emission.target_digest != self.target.digest() {
            return Err(JointPortfolioError::EmissionTargetMismatch);
        }
        let state_id = joint_portfolio_state_id_v1(session, emission.generation_context)
            .map_err(JointPortfolioError::Owner)?;
        let actions = specs
            .iter()
            .filter(|spec| spec.eligible)
            .filter_map(|spec| match spec.action {
                ActionV1::Emit => None,
                ActionV1::Refine(modality) => Some(joint_portfolio_refine_id_v1(modality)),
            })
            .collect::<Result<Vec<_>, _>>()
            .map_err(JointPortfolioError::Owner)?;
        let refinements = if actions.is_empty() {
            None
        } else {
            Some(
                evaluate_joint_action_table_controlled_v1(
                    &self.model,
                    &state_id,
                    &actions,
                    &self.target,
                    control,
                )
                .map_err(JointPortfolioError::Estimation)?,
            )
        };
        let mut estimates = refinements.as_ref().map(|table| table.estimates().iter());
        let mut values = Vec::with_capacity(5);
        for spec in specs {
            let value = if !spec.eligible {
                0.0
            } else {
                match spec.action {
                    ActionV1::Emit => emission.value,
                    ActionV1::Refine(_) => {
                        estimates
                            .as_mut()
                            .and_then(Iterator::next)
                            .ok_or(JointPortfolioError::Owner(PortfolioError::InvalidTable))?
                            .value_f64
                    }
                }
            };
            values.push(ActionValueV1 {
                action: spec.action,
                value,
                cost_macs: spec.cost_macs,
            });
        }
        control
            .checkpoint(
                refinements
                    .as_ref()
                    .map_or(0, JointEntropicActionTableV1::structural_work_units),
            )
            .map_err(JointPortfolioError::WorkControl)?;
        let selected = session
            .choose(
                before.session_id,
                before.version,
                before.joint_digest(),
                &values,
            )
            .map_err(JointPortfolioError::Owner)?;
        Ok(JointPortfolioDecisionV1 {
            before,
            after: session.snapshot(),
            state_id,
            model_digest: self.model.digest(),
            target_digest: self.target.digest(),
            emission,
            refinements,
            selected,
            authority: AuthorityPosture::DENY_ALL,
        })
    }
}

#[cfg(test)]
#[path = "joint_portfolio_tests.rs"]
mod tests;
