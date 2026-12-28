//! Finite empirical filtering with hidden net reward and observed labels.
//!
//! Ordinary and risk posteriors use the same joint count law. Separate log
//! masses retain physical history probability and cumulative exponential reward.
//! This pure research primitive does not train a model, choose an action,
//! authenticate the declared state semantics or grant execution authority.

use std::error::Error;
use std::fmt;

use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::push_id;

#[path = "risk_finite_horizon.rs"]
mod risk_finite_horizon;
pub use risk_finite_horizon::RiskFiniteHorizonDecisionV1;
pub use risk_finite_horizon::RiskFiniteHorizonError;
pub use risk_finite_horizon::RiskFiniteHorizonRequestV1;
pub use risk_finite_horizon::plan_finite_risk_v1;

/// Shared index spaces; the nonzero contract digest declares their meanings.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct RiskFilterShapeV1 {
    pub states: usize,
    pub actions: usize,
    pub observations: usize,
}

/// One positive-count atom of P(net reward, successor, observation | state, action).
/// Counts are normalized separately for every (state, action), not globally.
#[derive(Clone, Debug, PartialEq)]
pub struct RiskObservationAtomV1 {
    pub state: usize,
    pub action: usize,
    pub successor: usize,
    pub observation: usize,
    pub count: u32,
    pub net_reward: f64,
}

/// Immutable complete empirical kernel, with one fixed positive risk parameter.
#[derive(Clone, Debug, PartialEq)]
pub struct FrozenRiskObservationModelV1 {
    digest: Digest32,
    shape: RiskFilterShapeV1,
    eta: f64,
    atoms: Vec<RiskObservationAtomV1>,
    totals: Vec<u64>,
}

/// Normalized physical/risk information plus their unnormalized log masses.
/// Private fields prevent rebinding a state to another model or risk parameter.
#[derive(Clone, Debug, PartialEq)]
pub struct RiskInformationStateV1 {
    model_digest: Digest32,
    ordinary: Vec<f64>,
    risk: Vec<f64>,
    log_history_probability: f64,
    log_risk_mass: f64,
}

impl RiskInformationStateV1 {
    pub fn ordinary_posterior(&self) -> &[f64] {
        &self.ordinary
    }

    pub fn risk_posterior(&self) -> &[f64] {
        &self.risk
    }

    /// log P(observed history), not a second factor to multiply into risk updates.
    pub fn log_history_probability(&self) -> f64 {
        self.log_history_probability
    }

    /// log E[exp(-eta * cumulative net reward) 1{observed history}].
    pub fn log_risk_mass(&self) -> f64 {
        self.log_risk_mass
    }

    pub fn model_digest(&self) -> Digest32 {
        self.model_digest
    }

    pub fn authority(&self) -> AuthorityPosture {
        AuthorityPosture::DENY_ALL
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum RiskFilterError {
    InvalidShape,
    InvalidRisk,
    MissingContract,
    InvalidAtom,
    IncompleteSupport { state: usize, action: usize },
    CountOverflow,
    InvalidPrior,
    ModelMismatch,
    UnknownAction,
    UnknownObservation,
    ImpossibleObservation,
    PositiveMassUnderflow,
    NumericalFailure(&'static str),
}

impl fmt::Display for RiskFilterError {
    fn fmt(&self, output: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(output, "{self:?}")
    }
}

impl Error for RiskFilterError {}

impl FrozenRiskObservationModelV1 {
    /// Freeze at most 64 states, 16 actions, 64 observations and 16,384 atoms.
    /// Every state/action cell must have positive support; absent observations
    /// remain distinguishable from positive mass lost in floating arithmetic.
    /// The contract binds index encodings and net-reward units as declarations.
    pub fn new(
        model_id: StableId,
        contract_digest: Digest32,
        shape: RiskFilterShapeV1,
        eta: f64,
        mut atoms: Vec<RiskObservationAtomV1>,
    ) -> Result<Self, RiskFilterError> {
        if !(1..=64).contains(&shape.states)
            || !(1..=16).contains(&shape.actions)
            || !(1..=64).contains(&shape.observations)
            || atoms.is_empty()
            || atoms.len() > 16_384
        {
            return Err(RiskFilterError::InvalidShape);
        }
        if !eta.is_finite() || eta <= 0.0 {
            return Err(RiskFilterError::InvalidRisk);
        }
        if contract_digest.is_zero() {
            return Err(RiskFilterError::MissingContract);
        }
        let mut totals = vec![0_u64; shape.states * shape.actions];
        for atom in &atoms {
            if atom.state >= shape.states
                || atom.successor >= shape.states
                || atom.action >= shape.actions
                || atom.observation >= shape.observations
                || atom.count == 0
                || !atom.net_reward.is_finite()
            {
                return Err(RiskFilterError::InvalidAtom);
            }
            let total = &mut totals[atom.state * shape.actions + atom.action];
            *total = total
                .checked_add(u64::from(atom.count))
                .ok_or(RiskFilterError::CountOverflow)?;
        }
        for state in 0..shape.states {
            for action in 0..shape.actions {
                if totals[state * shape.actions + action] == 0 {
                    return Err(RiskFilterError::IncompleteSupport { state, action });
                }
            }
        }
        atoms.sort_by_key(|atom| {
            (
                atom.state,
                atom.action,
                atom.observation,
                atom.successor,
                atom.net_reward.to_bits(),
                atom.count,
            )
        });
        let mut bytes = b"hepta.risk-information-state.joint-count-law.f64.v1\0".to_vec();
        push_id(&mut bytes, &model_id);
        bytes.extend_from_slice(contract_digest.as_array());
        bytes.extend_from_slice(&eta.to_bits().to_be_bytes());
        for dimension in [shape.states, shape.actions, shape.observations, atoms.len()] {
            bytes.extend_from_slice(&(dimension as u64).to_be_bytes());
        }
        for atom in &atoms {
            for index in [atom.state, atom.action, atom.successor, atom.observation] {
                bytes.extend_from_slice(&(index as u64).to_be_bytes());
            }
            bytes.extend_from_slice(&atom.count.to_be_bytes());
            bytes.extend_from_slice(&atom.net_reward.to_bits().to_be_bytes());
        }
        Ok(Self {
            digest: Digest32::of_bytes(&bytes),
            shape,
            eta,
            atoms,
            totals,
        })
    }

    pub fn digest(&self) -> Digest32 {
        self.digest
    }

    /// Normalize finite nonnegative prior masses; all-zero input is rejected.
    /// Initial cumulative reward is zero, so the two posteriors coincide.
    pub fn initial_state(&self, prior: &[f64]) -> Result<RiskInformationStateV1, RiskFilterError> {
        if prior.len() != self.shape.states
            || prior.iter().any(|mass| !mass.is_finite() || *mass < 0.0)
            || !prior.iter().any(|mass| *mass > 0.0)
        {
            return Err(RiskFilterError::InvalidPrior);
        }
        let logs = prior.iter().map(|mass| mass.ln()).collect::<Vec<_>>();
        let (ordinary, _) = normalize_log_masses(&logs)?;
        Ok(RiskInformationStateV1 {
            model_digest: self.digest,
            risk: ordinary.clone(),
            ordinary,
            log_history_probability: 0.0,
            log_risk_mass: 0.0,
        })
    }

    /// Observe one label after a chosen action, returning a new information state.
    /// Log-sum-exp avoids exponentiating the absolute cumulative reward; loss of
    /// a positive centered/normalized term to zero is rejected. Roundoff remains:
    /// this profile supplies no numerical or population error bound.
    pub fn observe(
        &self,
        previous: &RiskInformationStateV1,
        action: usize,
        observation: usize,
    ) -> Result<RiskInformationStateV1, RiskFilterError> {
        if previous.model_digest != self.digest {
            return Err(RiskFilterError::ModelMismatch);
        }
        if action >= self.shape.actions {
            return Err(RiskFilterError::UnknownAction);
        }
        if observation >= self.shape.observations {
            return Err(RiskFilterError::UnknownObservation);
        }
        let mut physical = vec![Vec::new(); self.shape.states];
        let mut tilted = vec![Vec::new(); self.shape.states];
        let observed = self
            .atoms
            .iter()
            .filter(|atom| atom.action == action && atom.observation == observation)
            .collect::<Vec<_>>();
        if !observed
            .iter()
            .any(|atom| previous.ordinary[atom.state] > 0.0)
        {
            return Err(RiskFilterError::ImpossibleObservation);
        }
        // Center the reward before adding log probabilities. A huge common
        // reward must not round away the relative posterior information.
        let reward_center = observed
            .iter()
            .filter(|atom| previous.risk[atom.state] > 0.0)
            .map(|atom| atom.net_reward)
            .fold(f64::INFINITY, f64::min);
        let absolute_scale = finite(self.eta * reward_center, "absolute risk exponent")?;
        if reward_center != 0.0 && absolute_scale == 0.0 {
            return Err(RiskFilterError::NumericalFailure("risk exponent underflow"));
        }
        // A complete observation event has physical mass exactly one. With a
        // common reward on the full positive risk support its tilted mass is
        // exactly exp(-eta * reward). Prove these identities from all kernel
        // atoms, rather than treating a small computed increment as zero.
        let complete_physical_event = self
            .atoms
            .iter()
            .filter(|atom| atom.action == action && previous.ordinary[atom.state] > 0.0)
            .all(|atom| atom.observation == observation);
        let complete_constant_reward = self
            .atoms
            .iter()
            .filter(|atom| atom.action == action && previous.risk[atom.state] > 0.0)
            .all(|atom| atom.observation == observation && atom.net_reward == reward_center);
        for atom in observed {
            let count_probability = f64::from(atom.count)
                / self.totals[atom.state * self.shape.actions + action] as f64;
            let log_probability = count_probability.ln();
            if previous.ordinary[atom.state] > 0.0 {
                physical[atom.successor].push(previous.ordinary[atom.state].ln() + log_probability);
            }
            if previous.risk[atom.state] > 0.0 {
                let reward_delta = finite(atom.net_reward - reward_center, "reward difference")?;
                let reward_scale = finite(self.eta * reward_delta, "risk exponent")?;
                if reward_delta != 0.0 && reward_scale == 0.0 {
                    return Err(RiskFilterError::NumericalFailure("risk exponent underflow"));
                }
                tilted[atom.successor].push(finite(
                    previous.risk[atom.state].ln() + log_probability - reward_scale,
                    "tilted log weight",
                )?);
            }
        }
        let physical = physical
            .iter()
            .map(|terms| log_sum_exp(terms))
            .collect::<Result<Vec<_>, _>>()?;
        let tilted = tilted
            .iter()
            .map(|terms| log_sum_exp(terms))
            .collect::<Result<Vec<_>, _>>()?;
        let (ordinary, log_observation) = normalize_log_masses(&physical)?;
        let (risk, relative_log_tilt) = normalize_log_masses(&tilted)?;
        let log_observation = if complete_physical_event {
            0.0
        } else {
            log_observation
        };
        let log_tilt = if complete_constant_reward {
            -absolute_scale
        } else {
            add_log_mass(-absolute_scale, relative_log_tilt)?
        };
        Ok(RiskInformationStateV1 {
            model_digest: self.digest,
            ordinary,
            risk,
            log_history_probability: add_log_mass(
                previous.log_history_probability,
                log_observation,
            )?,
            log_risk_mass: add_log_mass(previous.log_risk_mass, log_tilt)?,
        })
    }
}

fn finite(value: f64, operation: &'static str) -> Result<f64, RiskFilterError> {
    if value.is_finite() {
        Ok(value)
    } else {
        Err(RiskFilterError::NumericalFailure(operation))
    }
}

fn log_sum_exp(terms: &[f64]) -> Result<f64, RiskFilterError> {
    let center = terms.iter().copied().fold(f64::NEG_INFINITY, f64::max);
    if center == f64::NEG_INFINITY {
        return Ok(center);
    }
    let (mut sum, mut correction) = (0.0_f64, 0.0_f64);
    for term in terms.iter().filter(|term| **term != f64::NEG_INFINITY) {
        let weight = finite(*term - center, "centered log weight")?.exp();
        if weight == 0.0 {
            return Err(RiskFilterError::PositiveMassUnderflow);
        }
        let next = sum + weight;
        correction += if sum >= weight {
            (sum - next) + weight
        } else {
            (weight - next) + sum
        };
        sum = next;
    }
    finite(center + (sum + correction).ln(), "log-sum-exp")
}

fn normalize_log_masses(logs: &[f64]) -> Result<(Vec<f64>, f64), RiskFilterError> {
    let center = logs.iter().copied().fold(f64::NEG_INFINITY, f64::max);
    if center == f64::NEG_INFINITY {
        return Err(RiskFilterError::ImpossibleObservation);
    }
    let centered = logs
        .iter()
        .map(|value| {
            if *value == f64::NEG_INFINITY {
                Ok(f64::NEG_INFINITY)
            } else {
                finite(*value - center, "normalized centered weight")
            }
        })
        .collect::<Result<Vec<_>, _>>()?;
    let relative_normalizer = log_sum_exp(&centered)?;
    let mut posterior = Vec::with_capacity(logs.len());
    for log_mass in &centered {
        let mass = if *log_mass == f64::NEG_INFINITY {
            0.0
        } else {
            (*log_mass - relative_normalizer).exp()
        };
        if *log_mass != f64::NEG_INFINITY && mass == 0.0 {
            return Err(RiskFilterError::PositiveMassUnderflow);
        }
        posterior.push(finite(mass, "normalized mass")?);
    }
    Ok((posterior, add_log_mass(center, relative_normalizer)?))
}

fn add_log_mass(left: f64, right: f64) -> Result<f64, RiskFilterError> {
    let sum = finite(left + right, "log mass addition")?;
    if (right != 0.0 && sum == left) || (left != 0.0 && sum == right) {
        return Err(RiskFilterError::NumericalFailure(
            "log mass increment rounded away",
        ));
    }
    Ok(sum)
}

#[cfg(test)]
#[path = "risk_information_state_tests.rs"]
mod tests;
