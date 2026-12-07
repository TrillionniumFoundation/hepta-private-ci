//! Bounded native port of the frozen FP32 Thomas/escape/reset substep.
//! Supplied rates are data, not evidence for a nonlinear rate law or authority.
//! No clipping, mass normalization, feedback, exp/tanh, fitting or adoption occurs.

use std::error::Error;
use std::fmt;

use codex_hepta_types::AuthorityPosture;

pub const HCSN_POPULATION_STEP_PROFILE_V1: &str = "hepta.hcsn.population-step26-age2.native-f32.v1";
const GRID: usize = 26;
const STATE: usize = 28;
const DT: f32 = f32::from_bits(0x3ccc_cccd);
const MAX_RATE: f32 = 4096.0;
const RESET: [f32; GRID] = [
    0.0, 0.0, 0.25, 0.0, 0.0, 0.0, 0.0, 0.5, 0.0, 0.0, 0.0, 0.0, 0.25, 0.0, 0.0, 0.0, 0.0, 0.0,
    0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0,
];

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum HcsnPopulationErrorV1 {
    StateDomain,
    RateDomain,
    UpperBoundary,
    Numerical,
}

impl fmt::Display for HcsnPopulationErrorV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}
impl Error for HcsnPopulationErrorV1 {}

/// Finite nonnegative state with a conservative real mass bound of two.
/// The bound is checked on every result; it is not a mass-conservation claim.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct HcsnPopulationStateV1 {
    values: [f32; STATE],
}

impl HcsnPopulationStateV1 {
    pub fn new(values: [f32; STATE]) -> Result<Self, HcsnPopulationErrorV1> {
        let mut mass_upper = 0.0_f64;
        for value in values {
            if !value.is_finite() || value < 0.0 {
                return Err(HcsnPopulationErrorV1::StateDomain);
            }
            mass_upper = (mass_upper + f64::from(value)).next_up();
        }
        if mass_upper > 2.0 {
            return Err(HcsnPopulationErrorV1::StateDomain);
        }
        Ok(Self { values })
    }

    /// Exact dyadic reset of the pinned 26-grid source.
    pub fn reset() -> Self {
        let mut values = [0.0; STATE];
        values[..GRID].copy_from_slice(&RESET);
        Self { values }
    }

    pub fn values(&self) -> &[f32; STATE] {
        &self.values
    }
}

/// Bounded actual binary32 rates. Their relation to a continuous Bernoulli
/// law must be established separately. The top active boundary is reflecting.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct HcsnPopulationRatesV1 {
    up: [f32; GRID],
    down: [f32; GRID],
}

impl HcsnPopulationRatesV1 {
    pub fn new(up: [f32; GRID], down: [f32; GRID]) -> Result<Self, HcsnPopulationErrorV1> {
        if up
            .iter()
            .chain(&down)
            .any(|value| !value.is_finite() || !(0.0..=MAX_RATE).contains(value))
        {
            return Err(HcsnPopulationErrorV1::RateDomain);
        }
        if up[GRID - 1] != 0.0 {
            return Err(HcsnPopulationErrorV1::UpperBoundary);
        }
        Ok(Self { up, down })
    }
}

/// Actual bounded intermediate values, captured without a second solver.
/// Exact rational verification interprets these f32 bit patterns as reals.
#[derive(Clone, Debug, PartialEq)]
pub struct HcsnPopulationTraceV1 {
    pub dt: f32,
    pub diagonal: [f32; GRID],
    pub lower: [f32; GRID - 1],
    pub upper: [f32; GRID - 1],
    pub factors: [f32; GRID - 1],
    pub eliminated_diagonal: [f32; GRID],
    pub eliminated_rhs: [f32; GRID],
    pub solved: [f32; GRID],
    pub reset_products: [f32; GRID],
    pub event_rate: f32,
}

#[derive(Clone, Debug, PartialEq)]
pub struct HcsnPopulationStepV1 {
    pub state: HcsnPopulationStateV1,
    pub trace: HcsnPopulationTraceV1,
    pub authority: AuthorityPosture,
}

/// Native scalar binary32 port of backend.py solve32 + the non-tanh step32
/// branch. Each multiplication/addition remains separate; no FMA is requested.
/// Nonfinite arithmetic and an unprovable state admission bound are refused.
pub fn step_hcsn_population_v1(
    state: &HcsnPopulationStateV1,
    rates: &HcsnPopulationRatesV1,
) -> Result<HcsnPopulationStepV1, HcsnPopulationErrorV1> {
    let initial_diagonal = std::array::from_fn(|i| 1.0 + DT * (rates.up[i] + rates.down[i]));
    let lower: [f32; GRID - 1] = std::array::from_fn(|i| -DT * rates.up[i]);
    let upper: [f32; GRID - 1] = std::array::from_fn(|i| -DT * rates.down[i + 1]);
    let mut diagonal = initial_diagonal;
    let mut value: [f32; GRID] = std::array::from_fn(|i| state.values[i]);
    let mut factors = [0.0; GRID - 1];
    for i in 1..GRID {
        let factor = lower[i - 1] / diagonal[i - 1];
        factors[i - 1] = factor;
        diagonal[i] -= factor * upper[i - 1];
        value[i] -= factor * value[i - 1];
        if !factor.is_finite()
            || !diagonal[i].is_finite()
            || diagonal[i] <= 0.0
            || !value[i].is_finite()
        {
            return Err(HcsnPopulationErrorV1::Numerical);
        }
    }
    let eliminated_rhs = value;
    value[GRID - 1] /= diagonal[GRID - 1];
    for i in (0..GRID - 1).rev() {
        value[i] = (value[i] - upper[i] * value[i + 1]) / diagonal[i];
    }
    if value.iter().any(|v| !v.is_finite() || *v < 0.0) {
        return Err(HcsnPopulationErrorV1::Numerical);
    }
    let reset_products = RESET.map(|weight| weight * state.values[GRID]);
    let event_rate = DT * rates.down[0];
    let event = event_rate * value[0];
    let next = std::array::from_fn(|i| match i {
        0..GRID => value[i] + reset_products[i],
        GRID => state.values[GRID + 1],
        _ => event,
    });
    Ok(HcsnPopulationStepV1 {
        state: HcsnPopulationStateV1::new(next)?,
        trace: HcsnPopulationTraceV1 {
            dt: DT,
            diagonal: initial_diagonal,
            lower,
            upper,
            factors,
            eliminated_diagonal: diagonal,
            eliminated_rhs,
            solved: value,
            reset_products,
            event_rate,
        },
        authority: AuthorityPosture::DENY_ALL,
    })
}

#[cfg(test)]
#[path = "hcsn_population_tests.rs"]
mod tests;
