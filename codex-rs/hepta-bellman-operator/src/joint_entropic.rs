//! Fixed-eta empirical backup from an immutable fitted joint model.
//! Outcome is this node's NET reward; fees are already included exactly once.
//! Target/contract digests preserve declarations, not owner authentication.
//! No STOP, innovation, clock, reset, population bound or general NDU driver.

use std::collections::BTreeMap;
use std::error::Error as StdError;
use std::fmt;

use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::StableId;

use crate::JointWorldModelPredictionV1;
use crate::JointWorldModelV1;
use crate::WorkControlError;
use crate::WorkControlV1;
use crate::WorldModelError;
use crate::predict_joint_transition;
use crate::push_id;
use crate::world_model::MAX_COMPATIBILITY_SAMPLES;

const MAX_ATOMS: usize = 1_024;
const SCHEME: &str = "empirical-count-law.fixed-eta-entropic.f64-point.v1";

/// Immutable target: risk, declared reward contract, and bounded continuation map.
/// Canonical state order and exact F64 words enter the digest.
#[derive(Clone, Debug, PartialEq)]
pub struct FrozenJointEntropicTargetV1 {
    id: StableId,
    digest: Digest32,
    contract_digest: Digest32,
    eta: f64,
    values: BTreeMap<StableId, f64>,
}

impl FrozenJointEntropicTargetV1 {
    pub fn new(
        id: StableId,
        contract_digest: Digest32,
        eta: f64,
        entries: Vec<(StableId, f64)>,
    ) -> Result<Self, JointEntropicError> {
        if !eta.is_finite() || eta <= 0.0 {
            return Err(JointEntropicError::InvalidEta);
        }
        if contract_digest.is_zero() {
            return Err(JointEntropicError::EmptyContractDigest);
        }
        if entries.is_empty() || entries.len() > MAX_COMPATIBILITY_SAMPLES {
            return Err(JointEntropicError::ContinuationLimit);
        }
        let mut values = BTreeMap::new();
        for (state, value) in entries {
            if !value.is_finite() {
                return Err(JointEntropicError::NonfiniteContinuation);
            }
            if values.insert(state.clone(), value).is_some() {
                return Err(JointEntropicError::DuplicateContinuation(state.to_string()));
            }
        }
        let mut bytes = b"hepta.bellman-operator.frozen-joint-entropic-target.v1".to_vec();
        push_id(&mut bytes, &id);
        bytes.extend_from_slice(contract_digest.as_array());
        bytes.extend_from_slice(&eta.to_bits().to_be_bytes());
        bytes.extend_from_slice(&(values.len() as u64).to_be_bytes());
        for (state, value) in &values {
            push_id(&mut bytes, state);
            bytes.extend_from_slice(&value.to_bits().to_be_bytes());
        }
        Ok(Self { id, digest: Digest32::of_bytes(&bytes), contract_digest, eta, values })
    }
}

/// Point estimate plus detached source inspection; never an authenticated policy.
#[derive(Clone, Debug, PartialEq)]
pub struct JointEntropicEstimateV1 {
    pub scheme: &'static str,
    pub source: JointWorldModelPredictionV1,
    pub target_id: StableId,
    pub target_digest: Digest32,
    pub contract_digest: Digest32,
    pub eta: f64,
    pub value_f64: f64,
    /// Source atom order; approximate sensitivities with the empirical law fixed.
    pub tilted_weights_f64: Vec<f64>,
    pub weight_sum_f64: f64,
    pub numerical_error_bound: Option<f64>,
    pub population_error_bound: Option<f64>,
    pub output_digest: Digest32,
    pub authority: AuthorityPosture,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum JointEntropicError {
    InvalidEta,
    EmptyContractDigest,
    ContinuationLimit,
    NonfiniteContinuation,
    DuplicateContinuation(String),
    MissingContinuation(String),
    InvalidCountLaw,
    NumericalFailure(&'static str),
    WorldModel(WorldModelError),
    WorkControl(WorkControlError),
}

impl fmt::Display for JointEntropicError {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}
impl StdError for JointEntropicError {}

/// Use integer count/N directly; public prediction objects are not accepted.
pub fn evaluate_joint_entropic(
    model: &JointWorldModelV1,
    state: &StableId,
    action: &StableId,
    target: &FrozenJointEntropicTargetV1,
) -> Result<JointEntropicEstimateV1, JointEntropicError> {
    evaluate(model, state, action, target, /*control*/ None)
}

/// Shared host deadline/cancellation; three structural work units per joint atom.
pub fn evaluate_joint_entropic_controlled_v1(
    model: &JointWorldModelV1,
    state: &StableId,
    action: &StableId,
    target: &FrozenJointEntropicTargetV1,
    control: &WorkControlV1,
) -> Result<JointEntropicEstimateV1, JointEntropicError> {
    evaluate(model, state, action, target, Some(control))
}

fn evaluate(
    model: &JointWorldModelV1,
    state: &StableId,
    action: &StableId,
    target: &FrozenJointEntropicTargetV1,
    control: Option<&WorkControlV1>,
) -> Result<JointEntropicEstimateV1, JointEntropicError> {
    checkpoint(control, /*completed*/ 0)?;
    let prediction = predict_joint_transition(model, state, action)
        .map_err(JointEntropicError::WorldModel)?;
    let n = prediction.atoms.len();
    let total = prediction.sample_count;
    if n == 0 || n > MAX_ATOMS || total == 0 || total as usize > MAX_COMPATIBILITY_SAMPLES {
        return Err(JointEntropicError::InvalidCountLaw);
    }
    let mut xs = Vec::with_capacity(n);
    let mut count_sum = 0_u32;
    let mut center = f64::INFINITY;
    for (i, atom) in prediction.atoms.iter().enumerate() {
        checkpoint(control, i + 1)?;
        if atom.count == 0 {
            return Err(JointEntropicError::InvalidCountLaw);
        }
        count_sum = count_sum.checked_add(atom.count)
            .ok_or(JointEntropicError::InvalidCountLaw)?;
        let next = target.values.get(&atom.next_state_id)
            .ok_or_else(|| JointEntropicError::MissingContinuation(atom.next_state_id.to_string()))?;
        // Fitted rewards have raw magnitude <= 2^32: this conversion is exact.
        let reward = atom.outcome.raw() as f64 / FixedQ32::ONE.raw() as f64;
        let x = finite(reward + *next, "reward plus continuation")?;
        center = center.min(x);
        xs.push(x);
    }
    if count_sum != total {
        return Err(JointEntropicError::InvalidCountLaw);
    }
    let mut weighted = Vec::with_capacity(n);
    let mut changes = Vec::with_capacity(n);
    for (i, (atom, x)) in prediction.atoms.iter().zip(&xs).enumerate() {
        checkpoint(control, n + i + 1)?;
        let delta = finite(*x - center, "centered outcome")?;
        let exponent = finite(-target.eta * delta, "entropic exponent")?;
        if delta != 0.0 && exponent == 0.0 {
            return Err(JointEntropicError::NumericalFailure("exponent underflow"));
        }
        let weight = finite(exponent.exp(), "exponential")?;
        if weight <= 0.0 {
            return Err(JointEntropicError::NumericalFailure("positive weight underflow"));
        }
        let change = finite(exponent.exp_m1(), "exponential perturbation")?;
        if exponent != 0.0 && change == 0.0 {
            return Err(JointEntropicError::NumericalFailure("partition perturbation underflow"));
        }
        weighted.push(f64::from(atom.count) * weight);
        changes.push(f64::from(atom.count) * change);
    }
    let denominator = sum_finite(weighted.iter().copied())?;
    let change_sum = sum_finite(changes)?;
    let change = change_sum / f64::from(total);
    if change_sum != 0.0 && change == 0.0 {
        return Err(JointEntropicError::NumericalFailure("partition perturbation underflow"));
    }
    let log_partition = if change > -0.5 {
        change.ln_1p()
    } else {
        (denominator / f64::from(total)).ln()
    };
    let value = finite(center - finite(log_partition / target.eta, "scaled log partition")?, "value")?;
    let mut weights = Vec::with_capacity(n);
    for (i, weight) in weighted.into_iter().enumerate() {
        checkpoint(control, 2 * n + i + 1)?;
        let q = finite(weight / denominator, "normalized weight")?;
        if q <= 0.0 {
            return Err(JointEntropicError::NumericalFailure("normalized weight underflow"));
        }
        weights.push(q);
    }
    let weight_sum = sum_finite(weights.iter().copied())?;
    let mut bytes = SCHEME.as_bytes().to_vec();
    for id in [&prediction.model_id, state, action, &target.id] {
        push_id(&mut bytes, id);
    }
    for digest in [prediction.dataset_digest, prediction.model_digest, prediction.estimate_digest,
                   target.digest, target.contract_digest] {
        bytes.extend_from_slice(digest.as_array());
    }
    bytes.extend_from_slice(&total.to_be_bytes());
    for word in [target.eta.to_bits(), value.to_bits(), weight_sum.to_bits(), n as u64] {
        bytes.extend_from_slice(&word.to_be_bytes());
    }
    for q in &weights {
        bytes.extend_from_slice(&q.to_bits().to_be_bytes());
    }
    checkpoint(control, 3 * n)?;
    Ok(JointEntropicEstimateV1 {
        scheme: SCHEME, source: prediction, target_id: target.id.clone(), target_digest: target.digest,
        contract_digest: target.contract_digest, eta: target.eta, value_f64: value,
        tilted_weights_f64: weights, weight_sum_f64: weight_sum, numerical_error_bound: None,
        population_error_bound: None, output_digest: Digest32::of_bytes(&bytes),
        authority: AuthorityPosture::DENY_ALL,
    })
}

fn finite(value: f64, stage: &'static str) -> Result<f64, JointEntropicError> {
    if value.is_finite() { Ok(value) } else { Err(JointEntropicError::NumericalFailure(stage)) }
}

fn sum_finite(values: impl IntoIterator<Item = f64>) -> Result<f64, JointEntropicError> {
    let (mut sum, mut correction) = (0.0_f64, 0.0_f64);
    for value in values {
        let next = finite(sum + value, "sum")?;
        correction += if sum.abs() >= value.abs() { (sum - next) + value } else { (value - next) + sum };
        sum = next;
    }
    finite(sum + correction, "compensated sum")
}

fn checkpoint(control: Option<&WorkControlV1>, completed: usize) -> Result<(), JointEntropicError> {
    if let Some(control) = control {
        control.checkpoint(completed as u64).map_err(JointEntropicError::WorkControl)?;
    }
    Ok(())
}

#[cfg(test)]
#[path = "joint_entropic_tests.rs"]
mod tests;
