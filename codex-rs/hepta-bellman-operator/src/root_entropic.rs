//! Fixed initial-law aggregation of conditional certainty equivalents.
//! Values must use one fixed positive eta and the same declared net-return contract.
//! This is a detached numerical primitive, not a trained policy or an outcome observer.

use std::collections::BTreeMap;
use std::error::Error as StdError;
use std::fmt;

use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::JointEntropicError;
use crate::WorkControlError;
use crate::WorkControlV1;
use crate::joint_entropic::finite;
use crate::joint_entropic::sum_finite;
use crate::push_id;

const MAX_CONTEXTS: usize = 1_024;

/// Immutable exogenous context distribution with exact positive integer masses.
/// Its provenance and independence from evaluated outcomes remain caller obligations.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct FrozenRootLawV1 {
    masses: BTreeMap<StableId, u32>,
    total_mass: u64,
    digest: Digest32,
}

impl FrozenRootLawV1 {
    pub fn new(entries: Vec<(StableId, u32)>) -> Result<Self, RootEntropicError> {
        if entries.is_empty() || entries.len() > MAX_CONTEXTS {
            return Err(RootEntropicError::ContextLimit);
        }
        let mut masses = BTreeMap::new();
        let mut total_mass = 0_u64;
        for (context, mass) in entries {
            if mass == 0 || masses.insert(context, mass).is_some() {
                return Err(RootEntropicError::InvalidLaw);
            }
            // MAX_CONTEXTS * u32::MAX is below 2^53 and fits u64 exactly.
            total_mass += u64::from(mass);
        }
        let mut bytes = b"hepta.bellman.root-law.v1".to_vec();
        for (context, mass) in &masses {
            push_id(&mut bytes, context);
            bytes.extend_from_slice(&mass.to_be_bytes());
        }
        Ok(Self {
            masses,
            total_mass,
            digest: Digest32::of_bytes(&bytes),
        })
    }
}

/// One context's conditional CE, with explicit numerical and semantic bindings.
/// A source digest identifies evidence; it does not authenticate its meaning.
#[derive(Clone, Debug, PartialEq)]
pub struct RootConditionalValueV1 {
    pub context_id: StableId,
    pub eta: f64,
    pub value_f64: f64,
    pub contract_digest: Digest32,
    pub source_digest: Digest32,
}

/// Root CE and its derivatives with respect to the supplied conditional values.
/// Sensitivities use canonical context order, holding eta and the initial law fixed.
#[derive(Clone, Debug, PartialEq)]
pub struct RootEntropicEstimateV1 {
    pub law_digest: Digest32,
    pub contract_digest: Digest32,
    pub eta: f64,
    pub value_f64: f64,
    pub tilted_context_weights_f64: Vec<(StableId, f64)>,
    pub weight_sum_f64: f64,
    pub structural_work_units: u64,
    pub numerical_error_bound: Option<f64>,
    pub population_error_bound: Option<f64>,
    pub output_digest: Digest32,
    pub authority: AuthorityPosture,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum RootEntropicError {
    ContextLimit,
    InvalidLaw,
    IncompleteValues,
    InvalidValue,
    IncompatibleProfile,
    Numerical(JointEntropicError),
    WorkControl(WorkControlError),
}

impl fmt::Display for RootEntropicError {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}
impl StdError for RootEntropicError {}

impl From<JointEntropicError> for RootEntropicError {
    fn from(error: JointEntropicError) -> Self {
        Self::Numerical(error)
    }
}
impl From<WorkControlError> for RootEntropicError {
    fn from(error: WorkControlError) -> Self {
        Self::WorkControl(error)
    }
}

/// Compute -ln(sum_x rho_x exp(-eta V_x))/eta with complete frozen-law coverage.
/// The derivative is rho_x exp(-eta V_x) / sum_y rho_y exp(-eta V_y).
/// Do not use these weights to omit derivatives of a trainable trajectory law.
/// Three units per context cover validation, exponential and sensitivity passes;
/// tree lookup, hashing and caller work are excluded. The limit is not a time bound
/// or an automatically accumulating budget across calls. No partial output is returned.
pub fn evaluate_root_entropic_controlled_v1(
    law: &FrozenRootLawV1,
    values: &[RootConditionalValueV1],
    control: &WorkControlV1,
) -> Result<RootEntropicEstimateV1, RootEntropicError> {
    control.checkpoint(0)?;
    if values.len() != law.masses.len() {
        return Err(RootEntropicError::IncompleteValues);
    }
    let work = 3 * values.len() as u64;
    control.checkpoint(work)?;
    let eta = values[0].eta;
    let contract_digest = values[0].contract_digest;
    if !eta.is_finite() || eta <= 0.0 || contract_digest.is_zero() {
        return Err(RootEntropicError::InvalidValue);
    }
    let mut ordered = BTreeMap::new();
    let mut center = f64::INFINITY;
    for row in values {
        control.checkpoint(work)?;
        if !row.value_f64.is_finite() || row.source_digest.is_zero() {
            return Err(RootEntropicError::InvalidValue);
        }
        if row.eta.to_bits() != eta.to_bits() || row.contract_digest != contract_digest {
            return Err(RootEntropicError::IncompatibleProfile);
        }
        if !law.masses.contains_key(&row.context_id)
            || ordered.insert(row.context_id.clone(), row).is_some()
        {
            return Err(RootEntropicError::IncompleteValues);
        }
        center = center.min(row.value_f64);
    }
    let mut exponentials = Vec::with_capacity(values.len());
    let mut perturbations = Vec::with_capacity(values.len());
    for (context, mass) in &law.masses {
        control.checkpoint(work)?;
        let delta = finite(ordered[context].value_f64 - center, "root centered value")?;
        let exponent = finite(-eta * delta, "root exponent")?;
        let weight = exponent.exp();
        let change = exponent.exp_m1();
        if !weight.is_normal() || (delta != 0.0 && (!exponent.is_normal() || !change.is_normal())) {
            return Err(
                JointEntropicError::NumericalFailure("root positive mass underflow").into(),
            );
        }
        exponentials.push(f64::from(*mass) * weight);
        perturbations.push(f64::from(*mass) * change);
    }
    let denominator = sum_finite(exponentials.iter().copied())?;
    let change_sum = sum_finite(perturbations)?;
    let change = change_sum / law.total_mass as f64;
    if change_sum != 0.0 && !change.is_normal() {
        return Err(JointEntropicError::NumericalFailure("root perturbation underflow").into());
    }
    let log_partition = if change > -0.5 {
        change.ln_1p()
    } else {
        (denominator / law.total_mass as f64).ln()
    };
    let value = finite(
        center - finite(log_partition / eta, "root scaled log")?,
        "root value",
    )?;
    let mut weights = Vec::with_capacity(values.len());
    let mut bytes = b"hepta.bellman.root-entropic.f64-point.v1".to_vec();
    bytes.extend_from_slice(law.digest.as_array());
    bytes.extend_from_slice(contract_digest.as_array());
    bytes.extend_from_slice(&eta.to_bits().to_be_bytes());
    bytes.extend_from_slice(&value.to_bits().to_be_bytes());
    for ((context, row), weighted_exp) in ordered.iter().zip(exponentials) {
        control.checkpoint(work)?;
        let weight = finite(weighted_exp / denominator, "root normalized weight")?;
        if !weight.is_normal() {
            return Err(JointEntropicError::NumericalFailure("root sensitivity underflow").into());
        }
        push_id(&mut bytes, context);
        bytes.extend_from_slice(row.source_digest.as_array());
        bytes.extend_from_slice(&row.value_f64.to_bits().to_be_bytes());
        bytes.extend_from_slice(&weight.to_bits().to_be_bytes());
        weights.push((context.clone(), weight));
    }
    let weight_sum = sum_finite(weights.iter().map(|(_, weight)| *weight))?;
    control.checkpoint(work)?;
    Ok(RootEntropicEstimateV1 {
        law_digest: law.digest,
        contract_digest,
        eta,
        value_f64: value,
        tilted_context_weights_f64: weights,
        weight_sum_f64: weight_sum,
        structural_work_units: work,
        numerical_error_bound: None,
        population_error_bound: None,
        output_digest: Digest32::of_bytes(&bytes),
        authority: AuthorityPosture::DENY_ALL,
    })
}

#[cfg(test)]
#[path = "root_entropic_tests.rs"]
mod tests;
