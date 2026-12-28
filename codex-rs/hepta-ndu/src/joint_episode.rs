//! An MP1 episode with one frozen empirical model, continuation target and context.
//!
//! This is a stronger composition contract than the existing one-step valuator.
//! It does not prove that the supplied continuation is optimal or calibrated.
//! The fixed-context profile applies only when all changing generator state is
//! represented by the four latent digests. Mutable belief, cache, conditioning or
//! noise state outside those digests requires a different state-owner interface.

use codex_hepta_bellman_operator::FrozenJointEntropicTargetV1;
use codex_hepta_bellman_operator::JointWorldModelV1;
use codex_hepta_bellman_operator::WorkControlV1;
use codex_hepta_types::Digest32;

use super::JointEmissionDecisionV1;
use super::JointEmissionError;
use super::JointPortfolioError;
use super::JointPortfolioValuatorV1;
use super::PortfolioJointContextV1;
use super::joint_portfolio_state_id_v1;
use crate::modality_portfolio::ConfigV1;
use crate::modality_portfolio::ModalityV1;
use crate::modality_portfolio::PortfolioError;
use crate::modality_portfolio::SessionV1;
use crate::modality_portfolio::SnapshotV1;

/// Immutable estimation identities retained through every execution confirmation.
/// Target identity includes risk, reward contract and the full continuation map.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct JointPortfolioEpisodeIdentityV1 {
    pub model_digest: Digest32,
    pub target_digest: Digest32,
    pub generation_context: Digest32,
    pub objective_index: u32,
    pub objective_digest: Digest32,
}

/// Own one MP1 session and its frozen valuator until actual outputs are confirmed.
///
/// No mutable session/valuator accessor or replacement operation is exposed.
/// Every decision uses joint-model Emit, never an externally supplied scalar.
/// An acknowledgement still declares execution; this type does not authenticate
/// outputs, execute kernels, persist a session or grant dispatch authority.
#[derive(Debug)]
pub struct JointPortfolioEpisodeV1 {
    session: SessionV1,
    valuator: JointPortfolioValuatorV1,
    generation_context: Digest32,
}

impl JointPortfolioEpisodeV1 {
    /// Start a fresh episode; a partially executed session cannot be rebound to
    /// a new target through this constructor. The owner retains the fixed MP1
    /// physical-cost profile and the configured policy regime.
    pub fn new(
        config: ConfigV1,
        model: JointWorldModelV1,
        target: FrozenJointEntropicTargetV1,
        generation_context: Digest32,
    ) -> Result<Self, JointPortfolioError> {
        let session = SessionV1::new(config).map_err(JointPortfolioError::Owner)?;
        joint_portfolio_state_id_v1(&session, generation_context)
            .map_err(JointPortfolioError::Owner)?;
        let (objective_index, objective_digest) = session.objective_identity();
        let valuator =
            JointPortfolioValuatorV1::new(model, target, objective_index, objective_digest)?;
        Ok(Self {
            session,
            valuator,
            generation_context,
        })
    }

    pub fn snapshot(&self) -> SnapshotV1 {
        self.session.snapshot()
    }

    pub fn output_digests(&self) -> Option<[Digest32; 4]> {
        self.session.output_digests()
    }

    pub fn frozen_identity(&self) -> JointPortfolioEpisodeIdentityV1 {
        JointPortfolioEpisodeIdentityV1 {
            model_digest: self.valuator.model.digest(),
            target_digest: self.valuator.target.digest(),
            generation_context: self.generation_context,
            objective_index: self.valuator.objective_index,
            objective_digest: self.valuator.objective_digest,
        }
    }

    /// Estimate the whole legal action table and enter pending execution once.
    /// All errors preserve the episode. Work limits remain per decision table;
    /// MAC accounting remains with the MP1 owner and is not a latency guarantee.
    pub fn choose_joint_emit(
        &mut self,
        control: &WorkControlV1,
    ) -> Result<JointEmissionDecisionV1, JointEmissionError> {
        let context = PortfolioJointContextV1 {
            snapshot: self.session.snapshot(),
            generation_context: self.generation_context,
        };
        self.valuator
            .choose_joint_emit(&mut self.session, context, control)
    }

    /// Confirm the separately executed selected refinement. Explicit identity
    /// and version preserve the owner's stale-callback and pending-action checks.
    pub fn confirm_refinement(
        &mut self,
        session_id: u64,
        version: u64,
        modality: ModalityV1,
        latent_digests: [Digest32; 4],
    ) -> Result<(), PortfolioError> {
        self.session
            .confirm_refinement(session_id, version, modality, latent_digests)
    }

    /// Confirm all four actual decoded outputs; predicted terminal atoms cannot
    /// seal the episode. An invalid acknowledgement leaves it pending.
    pub fn confirm_emission(
        &mut self,
        session_id: u64,
        version: u64,
        joint_digest: Digest32,
        output_digests: [Digest32; 4],
    ) -> Result<(), PortfolioError> {
        self.session
            .confirm_emission(session_id, version, joint_digest, output_digests)
    }
}
