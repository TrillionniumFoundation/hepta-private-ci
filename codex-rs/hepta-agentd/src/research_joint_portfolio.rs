//! Opt-in research seam from immutable joint Bellman values to the MP1 owner.
//! This module is not installed on the ordinary Agentd dispatch path. Semantic
//! bindings are caller declarations, not authenticated observations or a proof
//! of state sufficiency. Actual execution returns through separate ack calls.

use std::collections::BTreeSet;
use std::error::Error;
use std::fmt;
use std::time::Duration;
use std::time::Instant;

use codex_hepta_bellman_operator::FrozenJointEntropicTargetV1;
use codex_hepta_bellman_operator::JointActionTableError;
use codex_hepta_bellman_operator::JointEntropicActionTableV1;
use codex_hepta_bellman_operator::JointWorldModelV1;
use codex_hepta_bellman_operator::WorkControlError;
use codex_hepta_bellman_operator::WorkControlV1;
use codex_hepta_bellman_operator::evaluate_joint_action_table_controlled_v1;
use codex_hepta_ndu::Mp1ActionV1;
use codex_hepta_ndu::Mp1ActionValueV1;
use codex_hepta_ndu::Mp1ConfigV1;
use codex_hepta_ndu::Mp1ModalityV1;
use codex_hepta_ndu::Mp1PortfolioError;
use codex_hepta_ndu::Mp1SessionV1;
use codex_hepta_ndu::Mp1SnapshotV1;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

/// Named model actions avoid confusing text/image/audio/video encoder order
/// with MP1's text/audio/image/video execution order.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ResearchPortfolioActionsV1 {
    pub text: StableId,
    pub audio: StableId,
    pub image: StableId,
    pub video: StableId,
}

impl ResearchPortfolioActionsV1 {
    fn ordered(&self) -> [&StableId; 4] {
        [&self.text, &self.audio, &self.image, &self.video]
    }
}

/// Fixed semantics for this empirical fixed-eta, net-node-reward profile.
/// Units describe reward, continuation, eta and physical MAC accounting.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ResearchPortfolioContractV1 {
    pub objective_digest: Digest32,
    pub generator_digest: Digest32,
    pub units_digest: Digest32,
    pub state_encoding_digest: Digest32,
    pub reward_contract_digest: Digest32,
    pub actions: ResearchPortfolioActionsV1,
}

/// Complete live owner snapshot plus a declared reusable model-state mapping.
/// A fresh session ID is not substituted for the model's reusable state ID.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ResearchPortfolioContextV1 {
    pub snapshot: Mp1SnapshotV1,
    pub state_id: StableId,
    pub binding_digest: Digest32,
}

/// External net terminal estimate for emitting at this exact current context.
#[derive(Clone, Debug, PartialEq)]
pub struct ResearchPortfolioEmitV1 {
    pub context: ResearchPortfolioContextV1,
    pub value_f64: f64,
    pub source_digest: Digest32,
}

/// The returned table is still a prediction; it cannot acknowledge execution.
#[derive(Clone, Debug, PartialEq)]
pub struct ResearchPortfolioDecisionV1 {
    pub context: ResearchPortfolioContextV1,
    pub after: Mp1SnapshotV1,
    pub emit: ResearchPortfolioEmitV1,
    pub table: Option<JointEntropicActionTableV1>,
    pub selected: Mp1ActionValueV1,
    /// Adapter valuation/selection only; excludes physical refinement/decoding.
    pub valuation_elapsed: Duration,
    pub authority: AuthorityPosture,
}

/// A caller-supplied execution observation, bound to the pending owner state.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ResearchPortfolioAckV1 {
    pub before: Mp1SnapshotV1,
    pub after: Mp1SnapshotV1,
    pub execution_source_digest: Digest32,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum ResearchPortfolioError {
    EmptyBinding,
    DuplicateAction,
    BindingMismatch,
    InvalidEmit,
    MissingExecutionSource,
    Owner(Mp1PortfolioError),
    Table(JointActionTableError),
    Work(WorkControlError),
}

impl fmt::Display for ResearchPortfolioError {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}
impl Error for ResearchPortfolioError {}

/// Explicitly constructed research controller; no default provider or authority.
/// Model, continuation, semantics and MP1 costs remain fixed for its lifetime.
pub struct ResearchJointPortfolioV1 {
    owner: Mp1SessionV1,
    actions: ResearchPortfolioActionsV1,
    model_digest: Digest32,
    target_digest: Digest32,
    binding_digest: Digest32,
}

impl ResearchJointPortfolioV1 {
    pub fn new(
        config: Mp1ConfigV1,
        contract: ResearchPortfolioContractV1,
        model: &JointWorldModelV1,
        target: &FrozenJointEntropicTargetV1,
    ) -> Result<Self, ResearchPortfolioError> {
        let owner = Mp1SessionV1::new(config).map_err(ResearchPortfolioError::Owner)?;
        let declarations = [
            contract.objective_digest,
            contract.generator_digest,
            contract.units_digest,
            contract.state_encoding_digest,
            contract.reward_contract_digest,
        ];
        if declarations.into_iter().any(Digest32::is_zero) {
            return Err(ResearchPortfolioError::EmptyBinding);
        }
        if target.contract_digest() != contract.reward_contract_digest {
            return Err(ResearchPortfolioError::BindingMismatch);
        }
        if contract
            .actions
            .ordered()
            .into_iter()
            .collect::<BTreeSet<_>>()
            .len()
            != 4
        {
            return Err(ResearchPortfolioError::DuplicateAction);
        }
        let mut bytes = b"hepta.agentd.research-joint-portfolio.binding.v1\0".to_vec();
        for digest in declarations.into_iter().chain([
            owner.profile_digest(),
            model.digest(),
            target.digest(),
        ]) {
            bytes.extend_from_slice(digest.as_array());
        }
        for action in contract.actions.ordered() {
            bytes.extend_from_slice(&(action.as_str().len() as u64).to_be_bytes());
            bytes.extend_from_slice(action.as_str().as_bytes());
        }
        Ok(Self {
            owner,
            actions: contract.actions,
            model_digest: model.digest(),
            target_digest: target.digest(),
            binding_digest: Digest32::of_bytes(&bytes),
        })
    }

    pub fn snapshot(&self) -> Mp1SnapshotV1 {
        self.owner.snapshot()
    }
    pub fn binding_digest(&self) -> Digest32 {
        self.binding_digest
    }
    pub fn output_digests(&self) -> Option<[Digest32; 4]> {
        self.owner.output_digests()
    }

    /// Complete valuation precedes the sole owner mutation. Eligible unsupported
    /// actions, missing continuation, cancellation and work-limit errors reject
    /// the whole decision. Net utility costs are not subtracted a second time.
    pub fn decide(
        &mut self,
        emit: ResearchPortfolioEmitV1,
        model: &JointWorldModelV1,
        target: &FrozenJointEntropicTargetV1,
        control: &WorkControlV1,
    ) -> Result<ResearchPortfolioDecisionV1, ResearchPortfolioError> {
        let started = Instant::now();
        control
            .checkpoint(/*completed_operations*/ 0)
            .map_err(ResearchPortfolioError::Work)?;
        if emit.context.snapshot != self.snapshot()
            || emit.context.binding_digest != self.binding_digest
            || model.digest() != self.model_digest
            || target.digest() != self.target_digest
        {
            return Err(ResearchPortfolioError::BindingMismatch);
        }
        if !emit.value_f64.is_finite() || emit.source_digest.is_zero() {
            return Err(ResearchPortfolioError::InvalidEmit);
        }
        let eligible = self
            .owner
            .eligible_actions()
            .map_err(ResearchPortfolioError::Owner)?;
        let action_ids: Vec<_> = eligible
            .iter()
            .filter_map(|(action, _)| match action {
                Mp1ActionV1::Emit => None,
                Mp1ActionV1::Refine(modality) => {
                    Some((*self.actions.ordered()[*modality as usize]).clone())
                }
            })
            .collect();
        let table = if action_ids.is_empty() {
            None
        } else {
            Some(
                evaluate_joint_action_table_controlled_v1(
                    model,
                    &emit.context.state_id,
                    &action_ids,
                    target,
                    control,
                )
                .map_err(ResearchPortfolioError::Table)?,
            )
        };
        let mut estimates = table.as_ref().map(|values| values.estimates().iter());
        let values = [
            Mp1ActionV1::Emit,
            Mp1ActionV1::Refine(Mp1ModalityV1::Text),
            Mp1ActionV1::Refine(Mp1ModalityV1::Audio),
            Mp1ActionV1::Refine(Mp1ModalityV1::Image),
            Mp1ActionV1::Refine(Mp1ModalityV1::Video),
        ]
        .map(|action| {
            let cost_macs = self.owner.action_cost(action);
            let value = if !eligible.contains(&(action, cost_macs)) {
                0.0
            } else {
                match action {
                    Mp1ActionV1::Emit => emit.value_f64,
                    Mp1ActionV1::Refine(_) => estimates
                        .as_mut()
                        .and_then(Iterator::next)
                        .map_or(f64::NAN, |estimate| estimate.value_f64),
                }
            };
            Mp1ActionValueV1 {
                action,
                value,
                cost_macs,
            }
        });
        let work = table
            .as_ref()
            .map_or(0, JointEntropicActionTableV1::structural_work_units);
        control
            .checkpoint(work)
            .map_err(ResearchPortfolioError::Work)?;
        let before = emit.context.snapshot;
        let selected = self
            .owner
            .choose(
                before.session_id,
                before.version,
                before.joint_digest(),
                &values,
            )
            .map_err(ResearchPortfolioError::Owner)?;
        Ok(ResearchPortfolioDecisionV1 {
            context: emit.context.clone(),
            after: self.snapshot(),
            emit,
            table,
            selected,
            valuation_elapsed: started.elapsed(),
            authority: AuthorityPosture::DENY_ALL,
        })
    }

    /// Only the execution backend supplies the actual successor. The previous
    /// predictive table is not accepted here and pending work is never refunded.
    pub fn confirm_refinement(
        &mut self,
        before: Mp1SnapshotV1,
        modality: Mp1ModalityV1,
        latents: [Digest32; 4],
        execution_source_digest: Digest32,
    ) -> Result<ResearchPortfolioAckV1, ResearchPortfolioError> {
        self.check_execution(&before, execution_source_digest)?;
        self.owner
            .confirm_refinement(before.session_id, before.version, modality, latents)
            .map_err(ResearchPortfolioError::Owner)?;
        Ok(ResearchPortfolioAckV1 {
            before,
            after: self.snapshot(),
            execution_source_digest,
        })
    }

    /// Complete four-output delivery is acknowledged independently of valuation.
    pub fn confirm_emission(
        &mut self,
        before: Mp1SnapshotV1,
        outputs: [Digest32; 4],
        execution_source_digest: Digest32,
    ) -> Result<ResearchPortfolioAckV1, ResearchPortfolioError> {
        self.check_execution(&before, execution_source_digest)?;
        self.owner
            .confirm_emission(
                before.session_id,
                before.version,
                before.joint_digest(),
                outputs,
            )
            .map_err(ResearchPortfolioError::Owner)?;
        Ok(ResearchPortfolioAckV1 {
            before,
            after: self.snapshot(),
            execution_source_digest,
        })
    }

    fn check_execution(
        &self,
        before: &Mp1SnapshotV1,
        source: Digest32,
    ) -> Result<(), ResearchPortfolioError> {
        if source.is_zero() {
            return Err(ResearchPortfolioError::MissingExecutionSource);
        }
        if *before != self.snapshot() {
            return Err(ResearchPortfolioError::BindingMismatch);
        }
        Ok(())
    }
}

#[cfg(test)]
#[path = "research_joint_portfolio_tests.rs"]
mod tests;
