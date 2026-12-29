//! Finite stationary NDU research model; no production policy activation.
use std::error::Error as StdError;
use std::fmt;

use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;

use crate::MomentContinuationAtomV1;
use crate::MomentNduError;
use crate::MomentNduProfileV1;
use crate::WorkControlV1;
use crate::moment_ndu;

/// One outcome of the declared exact count law, using the frozen state order.
#[derive(Clone, Debug, PartialEq)]
pub struct MomentNduTransitionV1 {
    pub count: u32,
    pub next_state: usize,
}

/// One legal action; reward is a rate and is multiplied by delta exactly once.
#[derive(Clone, Debug, PartialEq)]
pub struct MomentNduActionV1 {
    pub reward: f64,
    pub transitions: Vec<MomentNduTransitionV1>,
}

/// Nonempty action lists are ordered; equal F64 backups choose the first action.
#[derive(Clone, Debug, PartialEq)]
pub struct FrozenMomentNduModelV1 {
    profile: MomentNduProfileV1,
    states: Vec<Vec<MomentNduActionV1>>,
    digest: Digest32,
}

impl FrozenMomentNduModelV1 {
    /// Freeze at most 128 states, 16 actions/state, 128 atoms/action and 16384 atoms total.
    pub fn new(
        profile: MomentNduProfileV1,
        states: Vec<Vec<MomentNduActionV1>>,
    ) -> Result<Self, StationaryNduError> {
        if states.is_empty() || states.len() > 128 {
            return Err(StationaryNduError::InvalidModel);
        }
        let mut bytes = b"hepta.stationary-moment-ndu.count-model.v1".to_vec();
        bytes.extend_from_slice(profile.digest().as_array());
        bytes.extend_from_slice(&(states.len() as u64).to_be_bytes());
        let mut total_atoms = 0;
        for actions in &states {
            if actions.is_empty() || actions.len() > 16 {
                return Err(StationaryNduError::InvalidModel);
            }
            bytes.extend_from_slice(&(actions.len() as u64).to_be_bytes());
            for action in actions {
                if !action.reward.is_finite()
                    || action.reward < -profile.parameters.reward_bound
                    || action.reward > 0.0
                    || action.transitions.is_empty()
                    || action.transitions.len() > 128
                {
                    return Err(StationaryNduError::InvalidModel);
                }
                total_atoms += action.transitions.len();
                if total_atoms > 16_384 {
                    return Err(StationaryNduError::InvalidModel);
                }
                bytes.extend_from_slice(&action.reward.to_bits().to_be_bytes());
                bytes.extend_from_slice(&(action.transitions.len() as u64).to_be_bytes());
                let mut total_count = 0_u64;
                for atom in &action.transitions {
                    if atom.next_state >= states.len() {
                        return Err(StationaryNduError::InvalidModel);
                    }
                    total_count += u64::from(atom.count);
                    bytes.extend_from_slice(&atom.count.to_be_bytes());
                    bytes.extend_from_slice(&(atom.next_state as u64).to_be_bytes());
                }
                if total_count == 0 || total_count > 1_000_000_000 {
                    return Err(StationaryNduError::InvalidModel);
                }
            }
        }
        Ok(Self {
            profile,
            states,
            digest: Digest32::of_bytes(&bytes),
        })
    }

    #[must_use]
    pub fn digest(&self) -> Digest32 {
        self.digest
    }
}

#[derive(Clone, Copy, Debug, PartialEq)]
pub struct StationaryNduOptionsV1 {
    pub maximum_sweeps: u32,
    pub bellman_tolerance: f64,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum StationaryNduStatusV1 {
    ObservedToleranceMet,
    SweepLimitReached,
}

/// The policy maximizes observed F64 action backups for values_f64; the residual
/// compares bellman_values_f64 with those same values, not the following iterate.
#[derive(Clone, Debug, PartialEq)]
pub struct StationaryNduEstimateV1 {
    pub model_digest: Digest32,
    pub values_f64: Vec<f64>,
    pub bellman_values_f64: Vec<f64>,
    pub greedy_action_indices: Vec<usize>,
    pub status: StationaryNduStatusV1,
    pub residual_history_f64: Vec<f64>,
    pub final_root_error_estimate_max_f64: f64,
    /// Conditional real-arithmetic expressions; complete F64 error is additional.
    pub ideal_value_error_if_exact_f64: f64,
    pub ideal_policy_loss_if_exact_f64: f64,
    pub completed_operations: u64,
    pub numerical_error_bound: Option<f64>,
    pub authority: AuthorityPosture,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum StationaryNduError {
    InvalidModel,
    InvalidOptions,
    Backup(MomentNduError),
}

impl fmt::Display for StationaryNduError {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}
impl StdError for StationaryNduError {}

/// Start at the upper value bound 0 and apply the frozen Bellman map. Every
/// action and sweep shares one monotonically increasing host work counter.
pub fn solve_stationary_moment_ndu_controlled_v1(
    model: &FrozenMomentNduModelV1,
    options: StationaryNduOptionsV1,
    control: &WorkControlV1,
) -> Result<StationaryNduEstimateV1, StationaryNduError> {
    if options.maximum_sweeps == 0
        || options.maximum_sweeps > 10_000
        || !options.bellman_tolerance.is_finite()
        || options.bellman_tolerance <= 0.0
    {
        return Err(StationaryNduError::InvalidOptions);
    }
    let mut completed = 0;
    moment_ndu::tick(control, &mut completed).map_err(StationaryNduError::Backup)?;
    let mut values = vec![0.0; model.states.len()];
    let mut residual_history = Vec::new();
    for sweep in 0..options.maximum_sweeps {
        let mut updated = Vec::with_capacity(values.len());
        let mut policy = Vec::with_capacity(values.len());
        let mut root_error = 0.0_f64;
        for actions in &model.states {
            let mut best = f64::NEG_INFINITY;
            let mut selected = 0;
            for (index, action) in actions.iter().enumerate() {
                let atoms: Vec<_> = action
                    .transitions
                    .iter()
                    .map(|atom| MomentContinuationAtomV1 {
                        count: atom.count,
                        value: values[atom.next_state],
                    })
                    .collect();
                let estimate = moment_ndu::evaluate(
                    &model.profile,
                    &atoms,
                    action.reward,
                    control,
                    &mut completed,
                )
                .map_err(StationaryNduError::Backup)?;
                root_error = root_error.max(estimate.residual_error_estimate_f64);
                if estimate.value_f64 > best {
                    best = estimate.value_f64;
                    selected = index;
                }
            }
            updated.push(best);
            policy.push(selected);
        }
        let residual = values
            .iter()
            .zip(&updated)
            .map(|(old, new)| (new - old).abs())
            .fold(0.0_f64, f64::max);
        residual_history.push(residual);
        let tolerance_met = residual <= options.bellman_tolerance;
        if tolerance_met || sweep + 1 == options.maximum_sweeps {
            let c = model.profile.contraction;
            moment_ndu::tick(control, &mut completed).map_err(StationaryNduError::Backup)?;
            return Ok(StationaryNduEstimateV1 {
                model_digest: model.digest,
                values_f64: values,
                bellman_values_f64: updated,
                greedy_action_indices: policy,
                status: if tolerance_met {
                    StationaryNduStatusV1::ObservedToleranceMet
                } else {
                    StationaryNduStatusV1::SweepLimitReached
                },
                residual_history_f64: residual_history,
                final_root_error_estimate_max_f64: root_error,
                ideal_value_error_if_exact_f64: residual / (1.0 - c),
                ideal_policy_loss_if_exact_f64: 2.0 * c * residual / (1.0 - c),
                completed_operations: completed,
                numerical_error_bound: None,
                authority: AuthorityPosture::DENY_ALL,
            });
        }
        values = updated;
    }
    Err(StationaryNduError::InvalidOptions)
}

#[path = "stationary_ndu_enclosure.rs"]
mod enclosure;
pub use enclosure::StationaryNduEnclosureV1;
pub use enclosure::enclose_stationary_moment_ndu_controlled_v1;

#[path = "stationary_ndu_policy_interval.rs"]
mod policy_interval;
pub use policy_interval::StationaryPolicyIntervalEstimateV1;
pub use policy_interval::StationaryPolicyIntervalOptionsV1;
pub use policy_interval::StationaryPolicyIntervalStatusV1;
pub use policy_interval::improve_stationary_policy_interval_controlled_v1;

#[cfg(test)]
#[path = "stationary_ndu_tests.rs"]
mod tests;
