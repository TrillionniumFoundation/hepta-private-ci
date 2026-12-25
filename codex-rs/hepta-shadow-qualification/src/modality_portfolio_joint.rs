//! Qualification-only MP1 bridge from joint empirical values to the research owner.
//! This is the registered finite MAC profile, not general NDU/FBSDE or dispatch.
//! Scope pins are caller declarations; hashes do not authenticate their meaning.

use std::collections::BTreeSet;
use std::error::Error;
use std::fmt;
use std::time::Instant;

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

use codex_hepta_ndu::MP1_ACTIONS_V1 as ACTIONS;
use codex_hepta_ndu::Mp1ActionV1 as ActionV1;
use codex_hepta_ndu::Mp1ActionValueV1 as ActionValueV1;
use codex_hepta_ndu::Mp1ErrorV1 as PortfolioError;
use codex_hepta_ndu::Mp1ModalityV1 as ModalityV1;
use codex_hepta_ndu::Mp1SessionV1 as SessionV1;
use codex_hepta_ndu::Mp1SnapshotV1 as SnapshotV1;

/// Declared common meaning of model outcomes, continuation, and Emit utility.
/// Net rewards already contain any soft fees; the owner charges physical MACs once.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct Mp1JointScopeV1 {
    pub objective_digest: Digest32,
    pub generator_snapshot_digest: Digest32,
    pub state_encoding_digest: Digest32,
    pub reward_contract_digest: Digest32,
    pub utility_units_digest: Digest32,
}

/// State encoder result with its complete source owner and encoder identity.
/// This detects stale inputs; it does not prove state sufficiency or authenticate an encoder.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct Mp1StateBindingV1 {
    pub owner_context_digest: Digest32,
    pub state_id: StableId,
    pub encoding_digest: Digest32,
}

/// Cloneable immutable binding of a complete owner to one model/target/mapping.
/// `state_id` can be reusable across sessions: the full owner identity is separate.
/// Modality names are mandatory because E64 and MP1 use different array orders.
#[derive(Clone, Debug)]
pub struct FrozenMp1JointContextV1<'a> {
    owner: SessionV1,
    model: &'a JointWorldModelV1,
    target: &'a FrozenJointEntropicTargetV1,
    state_id: StableId,
    actions: [StableId; 4],
    scope: Mp1JointScopeV1,
    digest: Digest32,
}

impl<'a> FrozenMp1JointContextV1<'a> {
    pub fn new(
        owner: &SessionV1,
        model: &'a JointWorldModelV1,
        target: &'a FrozenJointEntropicTargetV1,
        state: Mp1StateBindingV1,
        mut mapping: [(ModalityV1, StableId); 4],
        scope: Mp1JointScopeV1,
    ) -> Result<Self, Mp1JointErrorV1> {
        owner.eligible_actions().map_err(Mp1JointErrorV1::Owner)?;
        let owner_context = owner.decision_context_digest();
        if state.owner_context_digest != owner_context
            || state.encoding_digest != scope.state_encoding_digest
        {
            return Err(Mp1JointErrorV1::InvalidBinding("state context/encoding"));
        }
        let state_id = state.state_id;
        let pins = [
            scope.objective_digest,
            scope.generator_snapshot_digest,
            scope.state_encoding_digest,
            scope.reward_contract_digest,
            scope.utility_units_digest,
        ];
        if pins.into_iter().any(Digest32::is_zero)
            || scope.reward_contract_digest != target.contract_digest()
        {
            return Err(Mp1JointErrorV1::InvalidBinding("scope"));
        }
        mapping.sort_by_key(|(modality, _)| *modality as usize);
        if mapping
            .iter()
            .enumerate()
            .any(|(index, (modality, _))| index != *modality as usize)
            || mapping
                .iter()
                .map(|(_, action)| action)
                .collect::<BTreeSet<_>>()
                .len()
                != 4
        {
            return Err(Mp1JointErrorV1::InvalidBinding("modality/action mapping"));
        }
        let mut bytes = b"hepta.modality-portfolio.joint-context.v1\0".to_vec();
        for pin in [owner_context, model.model_digest(), target.digest()]
            .into_iter()
            .chain(pins)
        {
            bytes.extend_from_slice(pin.as_array());
        }
        push_id(&mut bytes, &state_id);
        for (modality, action) in &mapping {
            bytes.push(*modality as u8);
            push_id(&mut bytes, action);
        }
        Ok(Self {
            owner: owner.clone(),
            model,
            target,
            state_id,
            actions: mapping.map(|(_, action)| action),
            scope,
            digest: Digest32::of_bytes(&bytes),
        })
    }

    pub fn digest(&self) -> Digest32 {
        self.digest
    }

    pub fn snapshot(&self) -> SnapshotV1 {
        self.owner.snapshot()
    }
}

fn push_id(bytes: &mut Vec<u8>, id: &StableId) {
    let value = id.to_string();
    bytes.extend_from_slice(&(value.len() as u64).to_be_bytes());
    bytes.extend_from_slice(value.as_bytes());
}

/// Separate terminal estimate, explicitly bound to this full context and units.
/// A finite zero is permitted if actually estimated; absence is never filled by zero.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Mp1EmitValueV1 {
    pub context_digest: Digest32,
    pub value: f64,
    pub source_digest: Digest32,
    pub utility_units_digest: Digest32,
    pub reward_contract_digest: Digest32,
    pub decoder_cost_macs: u64,
}

#[derive(Clone, Debug, PartialEq)]
pub struct Mp1JointDecisionV1 {
    pub context_digest: Digest32,
    pub before: SnapshotV1,
    pub after: SnapshotV1,
    pub selected: ActionValueV1,
    /// None when no refinement is eligible, including Clean and completed plans.
    pub refinement_table: Option<JointEntropicActionTableV1>,
    pub emit: Mp1EmitValueV1,
    /// Observed valuation/choice duration, excluding freezing, training and kernels.
    /// Neither structural work units nor this measurement establish a latency reserve.
    pub controller_elapsed_ns: u128,
    pub authority: AuthorityPosture,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum Mp1JointErrorV1 {
    Owner(PortfolioError),
    InvalidBinding(&'static str),
    SnapshotMismatch,
    EmitMismatch(&'static str),
    Joint(JointActionTableError),
    Work(WorkControlError),
}

impl fmt::Display for Mp1JointErrorV1 {
    fn fmt(&self, output: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(output, "{self:?}")
    }
}

impl Error for Mp1JointErrorV1 {}

/// Validate every declaration and every eligible estimate before a single owner mutation.
/// Unsupported eligible actions reject the whole decision; ineligible actions are excluded.
/// Leaves the owner awaiting real execution/acknowledgment, never predicted feedback.
pub fn choose_mp1_joint_v1(
    owner: &mut SessionV1,
    context: &FrozenMp1JointContextV1<'_>,
    emit: Mp1EmitValueV1,
    control: &WorkControlV1,
) -> Result<Mp1JointDecisionV1, Mp1JointErrorV1> {
    let started = Instant::now();
    control
        .checkpoint(/*completed_operations*/ 0)
        .map_err(Mp1JointErrorV1::Work)?;
    if owner != &context.owner {
        return Err(Mp1JointErrorV1::SnapshotMismatch);
    }
    if emit.context_digest != context.digest
        || emit.utility_units_digest != context.scope.utility_units_digest
        || emit.reward_contract_digest != context.scope.reward_contract_digest
    {
        return Err(Mp1JointErrorV1::EmitMismatch("context/units/contract"));
    }
    if emit.source_digest.is_zero() || !emit.value.is_finite() {
        return Err(Mp1JointErrorV1::EmitMismatch("source/value"));
    }
    if emit.decoder_cost_macs != owner.action_cost_macs(ActionV1::Emit) {
        return Err(Mp1JointErrorV1::EmitMismatch("decoder cost"));
    }
    let eligible = owner.eligible_actions().map_err(Mp1JointErrorV1::Owner)?;
    let refinement_ids: Vec<_> = eligible
        .iter()
        .filter_map(|action| match action {
            ActionV1::Emit => None,
            ActionV1::Refine(modality) => Some(context.actions[*modality as usize].clone()),
        })
        .collect();
    let refinement_table = if refinement_ids.is_empty() {
        None
    } else {
        Some(
            evaluate_joint_action_table_controlled_v1(
                context.model,
                &context.state_id,
                &refinement_ids,
                context.target,
                control,
            )
            .map_err(Mp1JointErrorV1::Joint)?,
        )
    };
    let mut actions = ACTIONS.map(|action| ActionValueV1 {
        action,
        value: 0.0,
        cost_macs: owner.action_cost_macs(action),
    });
    if eligible.contains(&ActionV1::Emit) {
        actions[0].value = emit.value;
    }
    if let Some(table) = &refinement_table {
        for estimate in table.estimates() {
            let index = context
                .actions
                .iter()
                .position(|action| *action == estimate.source.action_id)
                .ok_or(Mp1JointErrorV1::InvalidBinding("returned action"))?;
            actions[index + 1].value = estimate.value_f64;
        }
    }
    let structural_work = refinement_table
        .as_ref()
        .map_or(0, JointEntropicActionTableV1::structural_work_units);
    control
        .checkpoint(structural_work)
        .map_err(Mp1JointErrorV1::Work)?;
    let before = owner.snapshot();
    let selected = owner
        .choose(
            before.session_id,
            before.version,
            before.joint_digest(),
            &actions,
        )
        .map_err(Mp1JointErrorV1::Owner)?;
    Ok(Mp1JointDecisionV1 {
        context_digest: context.digest,
        before,
        after: owner.snapshot(),
        selected,
        refinement_table,
        emit,
        controller_elapsed_ns: started.elapsed().as_nanos(),
        authority: AuthorityPosture::DENY_ALL,
    })
}

#[cfg(test)]
#[path = "modality_portfolio_joint_tests.rs"]
mod tests;
