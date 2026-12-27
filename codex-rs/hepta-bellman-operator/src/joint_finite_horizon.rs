//! Finite-horizon backward planning for a declared empirical Markov model.
//!
//! Fixed positive eta and NET rewards define the nested entropic objective.
//! Every layer's optimal continuation is computed here, not supplied by a caller.
//! F64 point comparisons do not establish population or numerical error bounds.

use std::collections::BTreeMap;
use std::collections::BTreeSet;
use std::error::Error;
use std::fmt;

use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::FrozenJointEntropicTargetV1;
use crate::JointActionTableError;
use crate::JointEntropicError;
use crate::JointWorldModelV1;
use crate::WorkControlError;
use crate::WorkControlV1;
use crate::WorldModelError;
use crate::evaluate_joint_action_table_controlled_v1;
use crate::predict_joint_transition;
use crate::push_id;

const MAX_STAGES: usize = 64;
const MAX_STATES: usize = 1_024;
const MAX_ACTIONS: usize = 64;

/// Complete declared legal actions for one time-indexed state, in tie order.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct JointFiniteStateActionsV1 {
    pub state_id: StableId,
    pub actions: Vec<StableId>,
}

/// One chronological layer, with an immutable fitted joint outcome/successor law.
/// The same state id may recur in different layers; layer position supplies time.
#[derive(Clone, Debug)]
pub struct JointFiniteHorizonStageV1<'a> {
    pub model: &'a JointWorldModelV1,
    pub states: Vec<JointFiniteStateActionsV1>,
}

/// A frozen finite decision problem. State meaning, legal-set completeness and
/// empirical-law applicability remain caller declarations, not authenticated facts.
#[derive(Clone, Debug)]
pub struct JointFiniteHorizonPlanV1<'a> {
    pub plan_id: StableId,
    pub contract_digest: Digest32,
    pub eta: f64,
    pub stages: Vec<JointFiniteHorizonStageV1<'a>>,
    pub terminal_values: Vec<(StableId, f64)>,
}

/// Selected F64 point value and complete action-table identity for one state.
#[derive(Clone, Debug, PartialEq)]
pub struct JointFiniteStateDecisionV1 {
    pub state_id: StableId,
    pub selected_action_id: StableId,
    pub value_f64: f64,
    pub action_table_digest: Digest32,
}

/// Results retain caller state order and bind the actually computed continuation.
#[derive(Clone, Debug, PartialEq)]
pub struct JointFiniteStageDecisionV1 {
    pub stage_index: usize,
    pub model_digest: Digest32,
    pub continuation_target_digest: Digest32,
    pub input_digest: Digest32,
    pub states: Vec<JointFiniteStateDecisionV1>,
}

/// Detached chronological policy/value tables; no execution or model mutation.
#[derive(Clone, Debug, PartialEq)]
pub struct JointFiniteHorizonReceiptV1 {
    pub plan_id: StableId,
    pub input_digest: Digest32,
    pub output_digest: Digest32,
    pub stages: Vec<JointFiniteStageDecisionV1>,
    pub structural_work_units: u64,
    pub numerical_error_bound: Option<f64>,
    pub population_error_bound: Option<f64>,
    pub authority: AuthorityPosture,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum JointFiniteHorizonError {
    Horizon,
    InvalidEta,
    EmptyContractDigest,
    TerminalCount,
    DuplicateTerminal(String),
    NonfiniteTerminal(String),
    StateCount {
        stage: usize,
    },
    DuplicateState {
        stage: usize,
        state: String,
    },
    ActionCount {
        stage: usize,
        state: String,
    },
    DuplicateAction {
        stage: usize,
        state: String,
        action: String,
    },
    MissingSuccessor {
        stage: usize,
        state: String,
        action: String,
        successor: String,
    },
    Model {
        stage: usize,
        state: String,
        action: String,
        source: WorldModelError,
    },
    Target(JointEntropicError),
    Evaluation {
        stage: usize,
        state: String,
        source: JointActionTableError,
    },
    WorkControl(WorkControlError),
    Arithmetic,
}

impl fmt::Display for JointFiniteHorizonError {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl Error for JointFiniteHorizonError {
    fn source(&self) -> Option<&(dyn Error + 'static)> {
        match self {
            Self::Model { source, .. } => Some(source),
            Self::Target(source) => Some(source),
            Self::Evaluation { source, .. } => Some(source),
            Self::WorkControl(source) => Some(source),
            Self::Horizon
            | Self::InvalidEta
            | Self::EmptyContractDigest
            | Self::TerminalCount
            | Self::DuplicateTerminal(_)
            | Self::NonfiniteTerminal(_)
            | Self::StateCount { .. }
            | Self::DuplicateState { .. }
            | Self::ActionCount { .. }
            | Self::DuplicateAction { .. }
            | Self::MissingSuccessor { .. }
            | Self::Arithmetic => None,
        }
    }
}

impl From<WorkControlError> for JointFiniteHorizonError {
    fn from(error: WorkControlError) -> Self {
        Self::WorkControl(error)
    }
}

struct PreparedPlan {
    input_digest: Digest32,
    stage_digests: Vec<Digest32>,
    state_work: Vec<Vec<u64>>,
    total_work: u64,
    terminal: Vec<(StableId, f64)>,
}

/// Solve every declared state at every layer by backward induction.
///
/// Supports 1..=64 stages, 1..=1024 states per stage/terminal, and 1..=64 actions
/// per state. H=0 is rejected. Every successor must be in the immediate next
/// layer, including unreachable declared states. Early stopping needs explicit
/// absorbing states with zero future rewards; no STOP or discount is invented.
/// Exact F64 ties retain the first caller action. Numerical/population bounds
/// remain absent: optimality is relative to the declared finite empirical law,
/// legal sets, fixed eta and the computed F64 values.
///
/// Before any numerical backup, preflight the WHOLE plan's 3*sum(atom_count)
/// structural work. Keep the same absolute deadline/cancellation throughout and
/// accumulate completed table work across layers. These units exclude prediction
/// copies, validation, hashing and model execution; they are not a MAC/time budget.
/// Any error returns no partial plan and does not mutate any source model.
pub fn solve_joint_finite_horizon_controlled_v1(
    plan: &JointFiniteHorizonPlanV1<'_>,
    control: &WorkControlV1,
) -> Result<JointFiniteHorizonReceiptV1, JointFiniteHorizonError> {
    let prepared = prepare(plan, control)?;
    control.checkpoint(prepared.total_work)?;
    let mut continuation = prepared.terminal;
    let mut stages = Vec::with_capacity(plan.stages.len());
    let mut completed = 0_u64;
    for (stage_index, stage) in plan.stages.iter().enumerate().rev() {
        control.checkpoint(completed)?;
        let target_id = StableId::new(format!("joint-finite-target-{stage_index}"))
            .map_err(|_| JointFiniteHorizonError::Arithmetic)?;
        let target = FrozenJointEntropicTargetV1::new(
            target_id,
            plan.contract_digest,
            plan.eta,
            continuation,
        )
        .map_err(JointFiniteHorizonError::Target)?;
        let input_digest = Digest32::of_parts(&[
            b"hepta.bellman.joint-finite-stage-input.v1",
            prepared.stage_digests[stage_index].as_array(),
            target.digest().as_array(),
        ]);
        let mut states = Vec::with_capacity(stage.states.len());
        let mut next_continuation = Vec::with_capacity(stage.states.len());
        for (state_index, state) in stage.states.iter().enumerate() {
            control.checkpoint(completed)?;
            let table = evaluate_joint_action_table_controlled_v1(
                stage.model,
                &state.state_id,
                &state.actions,
                &target,
                control,
            )
            .map_err(|source| JointFiniteHorizonError::Evaluation {
                stage: stage_index,
                state: state.state_id.to_string(),
                source,
            })?;
            if table.structural_work_units() != prepared.state_work[stage_index][state_index] {
                return Err(JointFiniteHorizonError::Arithmetic);
            }
            completed = completed
                .checked_add(table.structural_work_units())
                .ok_or(JointFiniteHorizonError::Arithmetic)?;
            control.checkpoint(completed)?;
            let mut best = table
                .estimates()
                .first()
                .ok_or(JointFiniteHorizonError::Arithmetic)?;
            for estimate in table.estimates().iter().skip(1) {
                if estimate.value_f64 > best.value_f64 {
                    best = estimate;
                }
            }
            next_continuation.push((state.state_id.clone(), best.value_f64));
            states.push(JointFiniteStateDecisionV1 {
                state_id: state.state_id.clone(),
                selected_action_id: best.source.action_id.clone(),
                value_f64: best.value_f64,
                action_table_digest: table.table_digest(),
            });
        }
        stages.push(JointFiniteStageDecisionV1 {
            stage_index,
            model_digest: stage.model.digest(),
            continuation_target_digest: target.digest(),
            input_digest,
            states,
        });
        continuation = next_continuation;
    }
    if completed != prepared.total_work {
        return Err(JointFiniteHorizonError::Arithmetic);
    }
    stages.reverse();
    let mut bytes = b"hepta.bellman.joint-finite-result.v1".to_vec();
    bytes.extend_from_slice(prepared.input_digest.as_array());
    bytes.extend_from_slice(&completed.to_be_bytes());
    for stage in &stages {
        control.checkpoint(completed)?;
        bytes.extend_from_slice(stage.input_digest.as_array());
        for state in &stage.states {
            push_id(&mut bytes, &state.state_id);
            push_id(&mut bytes, &state.selected_action_id);
            bytes.extend_from_slice(&state.value_f64.to_bits().to_be_bytes());
            bytes.extend_from_slice(state.action_table_digest.as_array());
        }
    }
    let output_digest = Digest32::of_bytes(&bytes);
    control.checkpoint(completed)?;
    Ok(JointFiniteHorizonReceiptV1 {
        plan_id: plan.plan_id.clone(),
        input_digest: prepared.input_digest,
        output_digest,
        stages,
        structural_work_units: completed,
        numerical_error_bound: None,
        population_error_bound: None,
        authority: AuthorityPosture::DENY_ALL,
    })
}

fn prepare(
    plan: &JointFiniteHorizonPlanV1<'_>,
    control: &WorkControlV1,
) -> Result<PreparedPlan, JointFiniteHorizonError> {
    control.checkpoint(/*completed_operations*/ 0)?;
    if plan.stages.is_empty() || plan.stages.len() > MAX_STAGES {
        return Err(JointFiniteHorizonError::Horizon);
    }
    if !plan.eta.is_finite() || plan.eta <= 0.0 {
        return Err(JointFiniteHorizonError::InvalidEta);
    }
    if plan.contract_digest.is_zero() {
        return Err(JointFiniteHorizonError::EmptyContractDigest);
    }
    if plan.terminal_values.is_empty() || plan.terminal_values.len() > MAX_STATES {
        return Err(JointFiniteHorizonError::TerminalCount);
    }
    let mut terminal = BTreeMap::new();
    for (state, value) in &plan.terminal_values {
        control.checkpoint(/*completed_operations*/ 0)?;
        if !value.is_finite() {
            return Err(JointFiniteHorizonError::NonfiniteTerminal(
                state.to_string(),
            ));
        }
        if terminal.insert(state.clone(), *value).is_some() {
            return Err(JointFiniteHorizonError::DuplicateTerminal(
                state.to_string(),
            ));
        }
    }
    let mut state_sets = Vec::with_capacity(plan.stages.len() + 1);
    for (index, stage) in plan.stages.iter().enumerate() {
        if stage.states.is_empty() || stage.states.len() > MAX_STATES {
            return Err(JointFiniteHorizonError::StateCount { stage: index });
        }
        let mut ids = BTreeSet::new();
        for state in &stage.states {
            control.checkpoint(/*completed_operations*/ 0)?;
            if !ids.insert(state.state_id.clone()) {
                return Err(JointFiniteHorizonError::DuplicateState {
                    stage: index,
                    state: state.state_id.to_string(),
                });
            }
            if state.actions.is_empty() || state.actions.len() > MAX_ACTIONS {
                return Err(JointFiniteHorizonError::ActionCount {
                    stage: index,
                    state: state.state_id.to_string(),
                });
            }
            let mut actions = BTreeSet::new();
            for action in &state.actions {
                if !actions.insert(action) {
                    return Err(JointFiniteHorizonError::DuplicateAction {
                        stage: index,
                        state: state.state_id.to_string(),
                        action: action.to_string(),
                    });
                }
            }
        }
        state_sets.push(ids);
    }
    state_sets.push(terminal.keys().cloned().collect());
    let mut bytes = b"hepta.bellman.joint-finite-plan.v1".to_vec();
    push_id(&mut bytes, &plan.plan_id);
    bytes.extend_from_slice(plan.contract_digest.as_array());
    bytes.extend_from_slice(&plan.eta.to_bits().to_be_bytes());
    bytes.extend_from_slice(&(terminal.len() as u64).to_be_bytes());
    for (state, value) in &terminal {
        push_id(&mut bytes, state);
        bytes.extend_from_slice(&value.to_bits().to_be_bytes());
    }
    bytes.extend_from_slice(&(plan.stages.len() as u64).to_be_bytes());
    let mut prepared = PreparedPlan {
        input_digest: Digest32::ZERO,
        stage_digests: Vec::new(),
        state_work: Vec::new(),
        total_work: 0,
        terminal: terminal.into_iter().collect(),
    };
    for (index, stage) in plan.stages.iter().enumerate() {
        let mut stage_bytes = b"hepta.bellman.joint-finite-stage-spec.v1".to_vec();
        stage_bytes.extend_from_slice(&(index as u64).to_be_bytes());
        stage_bytes.extend_from_slice(stage.model.digest().as_array());
        stage_bytes.extend_from_slice(&(stage.states.len() as u64).to_be_bytes());
        let mut state_work = Vec::with_capacity(stage.states.len());
        for state in &stage.states {
            push_id(&mut stage_bytes, &state.state_id);
            stage_bytes.extend_from_slice(&(state.actions.len() as u64).to_be_bytes());
            let mut work = 0_u64;
            for action in &state.actions {
                control.checkpoint(prepared.total_work)?;
                push_id(&mut stage_bytes, action);
                let law = predict_joint_transition(stage.model, &state.state_id, action).map_err(
                    |source| JointFiniteHorizonError::Model {
                        stage: index,
                        state: state.state_id.to_string(),
                        action: action.to_string(),
                        source,
                    },
                )?;
                let action_work = (law.atoms.len() as u64)
                    .checked_mul(3)
                    .ok_or(JointFiniteHorizonError::Arithmetic)?;
                prepared.total_work = prepared
                    .total_work
                    .checked_add(action_work)
                    .ok_or(JointFiniteHorizonError::Arithmetic)?;
                work = work
                    .checked_add(action_work)
                    .ok_or(JointFiniteHorizonError::Arithmetic)?;
                control.checkpoint(prepared.total_work)?;
                for atom in &law.atoms {
                    if !state_sets[index + 1].contains(&atom.next_state_id) {
                        return Err(JointFiniteHorizonError::MissingSuccessor {
                            stage: index,
                            state: state.state_id.to_string(),
                            action: action.to_string(),
                            successor: atom.next_state_id.to_string(),
                        });
                    }
                }
            }
            state_work.push(work);
        }
        let stage_digest = Digest32::of_bytes(&stage_bytes);
        bytes.extend_from_slice(stage_digest.as_array());
        prepared.stage_digests.push(stage_digest);
        prepared.state_work.push(state_work);
    }
    prepared.input_digest = Digest32::of_bytes(&bytes);
    control.checkpoint(prepared.total_work)?;
    Ok(prepared)
}

#[cfg(test)]
#[path = "joint_finite_horizon_tests.rs"]
mod tests;
