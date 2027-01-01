//! Bounded implicit NDU for a declared finite count law. F64 point estimates
//! carry observed residuals, not a bound on all floating-point roundoff.

use std::error::Error as StdError;
use std::fmt;

use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;

use crate::WorkControlError;
use crate::WorkControlV1;

const MAX_ATOMS: usize = 1_024;
const MAX_COUNT: u64 = 1_000_000_000;

/// Real-model parameters; continuation is in [-bound, 0], reward in [-reward_bound, 0].
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct MomentNduParametersV1 {
    pub delta: f64,
    pub rho: f64,
    pub lambda: f64,
    pub beta: f64,
    pub bound: f64,
    pub reward_bound: f64,
}

/// Frozen sufficient monotonicity, range and contraction conditions.
/// Admission uses F64 comparisons; it does not authenticate a learned model.
#[derive(Clone, Debug, PartialEq)]
pub struct MomentNduProfileV1 {
    pub(crate) parameters: MomentNduParametersV1,
    pub(crate) contraction: f64,
    digest: Digest32,
}

impl MomentNduProfileV1 {
    pub fn new(parameters: MomentNduParametersV1) -> Result<Self, MomentNduError> {
        let p = parameters;
        let words = [p.delta, p.rho, p.lambda, p.beta, p.bound, p.reward_bound];
        if words.iter().any(|value| !value.is_finite() || *value < 0.0)
            || !(1e-8..=1e6).contains(&p.delta)
            || !(1e-8..=1e6).contains(&p.bound)
            || p.rho <= p.lambda
            || p.rho > 1e6
            || p.reward_bound > 1e6
            || p.beta * p.bound > 1.0
        {
            return Err(MomentNduError::InvalidProfile);
        }
        let margin = (p.rho - p.lambda) * p.bound
            - p.reward_bound
            - p.beta * p.bound * p.bound / (8.0 * p.delta);
        let contraction = 1.0 / (1.0 + p.delta * (p.rho - p.lambda));
        if margin <= 0.0 || !(0.0..1.0).contains(&contraction) {
            return Err(MomentNduError::InvalidProfile);
        }
        let mut bytes = b"hepta.moment-ndu.profile.sufficient-range.v1".to_vec();
        for value in words {
            bytes.extend_from_slice(&value.to_bits().to_be_bytes());
        }
        Ok(Self {
            parameters,
            contraction,
            digest: Digest32::of_bytes(&bytes),
        })
    }

    #[must_use]
    pub fn digest(&self) -> Digest32 {
        self.digest
    }

    #[must_use]
    pub fn contraction_f64(&self) -> f64 {
        self.contraction
    }
}

/// Integer weights declare the exact rational law count/sum(count).
/// Zero-count atoms are permitted; their values must still lie in the domain.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct MomentContinuationAtomV1 {
    pub count: u32,
    pub value: f64,
}

/// Numerical diagnostics for one implicit backup, with all source words bound.
#[derive(Clone, Debug, PartialEq)]
pub struct MomentNduEstimateV1 {
    pub profile_digest: Digest32,
    pub law_digest: Digest32,
    pub value_f64: f64,
    pub mean_f64: f64,
    pub variance_f64: f64,
    pub implicit_residual_abs_f64: f64,
    /// Residual divided by the real-model lower derivative. Roundoff is additional.
    pub residual_error_estimate_f64: f64,
    pub bisection_steps: u32,
    pub completed_operations: u64,
    pub numerical_error_bound: Option<f64>,
    pub authority: AuthorityPosture,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum MomentNduError {
    InvalidProfile,
    InvalidLaw,
    ContinuationOutsideRange,
    RewardOutsideRange,
    NumericalFailure(&'static str),
    WorkControl(WorkControlError),
}

impl fmt::Display for MomentNduError {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}
impl StdError for MomentNduError {}

/// Solve H(u)=E[Y]-beta*delta*(sqrt(1+Var(Y)/delta)-1)+delta*reward.
/// H(u)=(1+delta*rho)*u+delta*lambda*log(cosh(u)). This computes complete
/// conditional innovation energy Var(Y)/delta, without choosing a shock basis.
pub fn evaluate_moment_ndu_controlled_v1(
    profile: &MomentNduProfileV1,
    atoms: &[MomentContinuationAtomV1],
    reward: f64,
    control: &WorkControlV1,
) -> Result<MomentNduEstimateV1, MomentNduError> {
    evaluate(profile, atoms, reward, control, &mut 0)
}

pub(crate) fn evaluate(
    profile: &MomentNduProfileV1,
    atoms: &[MomentContinuationAtomV1],
    reward: f64,
    control: &WorkControlV1,
    completed: &mut u64,
) -> Result<MomentNduEstimateV1, MomentNduError> {
    control
        .checkpoint(*completed)
        .map_err(MomentNduError::WorkControl)?;
    let p = profile.parameters;
    if atoms.is_empty() || atoms.len() > MAX_ATOMS {
        return Err(MomentNduError::InvalidLaw);
    }
    if !reward.is_finite() || reward < -p.reward_bound || reward > 0.0 {
        return Err(MomentNduError::RewardOutsideRange);
    }
    let mut count_sum = 0_u64;
    let mut bytes = b"hepta.moment-ndu.count-law.v1".to_vec();
    bytes.extend_from_slice(profile.digest.as_array());
    bytes.extend_from_slice(&reward.to_bits().to_be_bytes());
    bytes.extend_from_slice(&(atoms.len() as u64).to_be_bytes());
    let mut first = CompensatedSum::default();
    for atom in atoms {
        tick(control, completed)?;
        if !atom.value.is_finite() || atom.value < -p.bound || atom.value > 0.0 {
            return Err(MomentNduError::ContinuationOutsideRange);
        }
        count_sum += u64::from(atom.count);
        first.add(f64::from(atom.count) * atom.value);
        bytes.extend_from_slice(&atom.count.to_be_bytes());
        bytes.extend_from_slice(&atom.value.to_bits().to_be_bytes());
    }
    if count_sum == 0 || count_sum > MAX_COUNT {
        return Err(MomentNduError::InvalidLaw);
    }
    let mean = first.total() / count_sum as f64;
    let mut second = CompensatedSum::default();
    for atom in atoms {
        tick(control, completed)?;
        second.add(f64::from(atom.count) * (atom.value - mean).powi(2));
    }
    let variance = second.total() / count_sum as f64;
    let penalty = p.beta * variance / ((1.0 + variance / p.delta).sqrt() + 1.0);
    let rhs = mean - penalty + p.delta * reward;
    let h = |value: f64| (1.0 + p.delta * p.rho) * value + p.delta * p.lambda * log_cosh(value);
    let (mut lower, mut upper) = (-p.bound, 0.0);
    let lower_h = h(lower);
    if !rhs.is_finite() || !lower_h.is_finite() || lower_h > rhs || rhs > 0.0 {
        return Err(MomentNduError::NumericalFailure("root bracket"));
    }
    let mut steps = 0;
    for _ in 0..128 {
        tick(control, completed)?;
        let middle = lower + (upper - lower) * 0.5;
        if middle == lower || middle == upper {
            break;
        }
        steps += 1;
        let middle_h = h(middle);
        if middle_h < rhs {
            lower = middle;
        } else {
            upper = middle;
        }
    }
    let value = if (h(lower) - rhs).abs() < (h(upper) - rhs).abs() {
        lower
    } else {
        upper
    };
    let residual = (h(value) - rhs).abs();
    tick(control, completed)?;
    Ok(MomentNduEstimateV1 {
        profile_digest: profile.digest,
        law_digest: Digest32::of_bytes(&bytes),
        value_f64: value,
        mean_f64: mean,
        variance_f64: variance,
        implicit_residual_abs_f64: residual,
        residual_error_estimate_f64: residual * profile.contraction,
        bisection_steps: steps,
        completed_operations: *completed,
        numerical_error_bound: None,
        authority: AuthorityPosture::DENY_ALL,
    })
}

pub(crate) fn tick(control: &WorkControlV1, completed: &mut u64) -> Result<(), MomentNduError> {
    *completed = completed
        .checked_add(1)
        .ok_or(MomentNduError::NumericalFailure("work overflow"))?;
    control
        .checkpoint(*completed)
        .map_err(MomentNduError::WorkControl)
}

fn log_cosh(value: f64) -> f64 {
    let magnitude = value.abs();
    if magnitude <= 0.5 {
        (0.5 * magnitude.exp_m1().powi(2) / magnitude.exp()).ln_1p()
    } else {
        magnitude + (-2.0 * magnitude).exp().ln_1p() - std::f64::consts::LN_2
    }
}

#[derive(Default)]
struct CompensatedSum {
    sum: f64,
    correction: f64,
}

impl CompensatedSum {
    fn add(&mut self, value: f64) {
        let next = self.sum + value;
        self.correction += if self.sum.abs() >= value.abs() {
            (self.sum - next) + value
        } else {
            (value - next) + self.sum
        };
        self.sum = next;
    }

    fn total(&self) -> f64 {
        self.sum + self.correction
    }
}

#[path = "moment_ndu_range_v2.rs"]
mod range_v2;

#[cfg(test)]
#[path = "moment_ndu_tests.rs"]
mod tests;
