//! Independent, untrained reflected-upper research profile with fixed L.
//! No HCSNQ001 model decoding, controller, or old phase-field reuse.
#![forbid(unsafe_code)]

use crate::hcsn_qvi::State;
use crate::hcsn_qvi::ACTIVE;
use crate::hcsn_qvi::AGE;
use crate::hcsn_qvi::CELLS;
use crate::hcsn_qvi::DT;
use crate::hcsn_qvi::HIGH;
use crate::hcsn_qvi::LENGTH;
use crate::hcsn_qvi::LOW;
use crate::hcsn_qvi::MU;
use crate::hcsn_qvi::Q;
use crate::hcsn_qvi::R;
use crate::hcsn_qvi::RESET;
use crate::hcsn_qvi::SIGMA;
use crate::hcsn_qvi::SPACING;
use crate::hcsn_qvi::TAU;
use crate::hcsn_qvi::{self};

pub const PROFILE: &str = "hepta.hcsn.reflected-upper.fixed-L.research.v1";
const DIFFUSION: f64 = 0.5 * SIGMA * SIGMA;

#[derive(Debug)]
pub enum Error {
    Kernel(hcsn_qvi::Error),
    NonzeroEscape,
    InvalidCoordinate,
    InvalidCell,
    NonfiniteField,
}
impl From<hcsn_qvi::Error> for Error {
    fn from(error: hcsn_qvi::Error) -> Self {
        Self::Kernel(error)
    }
}
impl std::fmt::Display for Error {
    fn fmt(&self, formatter: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        write!(formatter, "{PROFILE} rejected: {self:?}")
    }
}
impl std::error::Error for Error {}

#[derive(Clone, Copy, Debug)]
pub struct Point {
    pub call: f64,
    pub call_dy: f64,
    pub call_dyy: f64,
    pub hit: f64,
    pub hit_dy: f64,
    pub hit_dyy: f64,
    pub one_minus_hit: f64,
    pub risk_shape: f64,
    pub risk_shape_dy: f64,
    pub risk_shape_dyy: f64,
}

#[derive(Clone, Debug)]
pub struct Phase {
    pub intercept: f64,
    pub reset_value: f64,
    pub reset_cost: f64,
    pub amplitude: f64,
    pub mfpt_reset: f64,
    pub event_rate: f64,
    pub reset_cost_db: f64,
    pub event_rate_db: f64,
    pub call_active: [f64; ACTIVE],
    pub risk_active: [f64; ACTIVE],
    pub call_age: [f64; AGE],
    pub risk_age: [f64; AGE],
}

#[derive(Clone, Debug)]
pub struct Fields {
    k_plus: f64,
    k_minus: f64,
    a: f64,
    b_weight: f64,
    a_at_upper: f64,
    hit_denominator: f64,
    hit_plus_weight: f64,
    delta: f64,
    missing: f64,
    pub call_scale: f64,
    call_dyy_zero: f64,
    call_active: [f64; ACTIVE],
    shape_active: [f64; ACTIVE],
}

// Analytically remove the first-order term before floating-point evaluation.
fn exp_remainder(z: f64) -> f64 {
    if z.abs() > 0.5 {
        return z.exp_m1() - z;
    }
    let mut term = 0.5 * z * z;
    let mut sum = term;
    for n in 3..=24 {
        term *= z / n as f64;
        sum += term;
    }
    sum
}

impl Fields {
    pub fn new() -> Result<Self, Error> {
        let discriminant = (MU * MU + 4.0 * DIFFUSION * R).sqrt();
        let k_plus = (-MU + discriminant) / (2.0 * DIFFUSION);
        let k_minus = -R / (DIFFUSION * k_plus);
        let rho = ((k_minus - k_plus) * LENGTH).exp();
        let a_at_upper = -((k_minus * LENGTH).exp_m1()) / -(((k_minus - k_plus) * LENGTH).exp_m1());
        let a = a_at_upper * (-k_plus * LENGTH).exp();
        let hit_denominator = k_plus - k_minus * rho;
        let mut fields = Self {
            k_plus,
            k_minus,
            a,
            b_weight: 1.0 - a,
            a_at_upper,
            hit_denominator,
            hit_plus_weight: -k_minus * rho / hit_denominator,
            delta: (-R * TAU).exp(),
            missing: -(-R * TAU).exp_m1(),
            call_scale: 0.0,
            call_dyy_zero: 0.0,
            call_active: [0.0; ACTIVE],
            shape_active: [0.0; ACTIVE],
        };
        fields.call_scale = fields.point(LENGTH)?.call;
        fields.call_dyy_zero = fields.point(0.0)?.call_dyy;
        if fields.call_scale <= 0.0 {
            return Err(Error::NonfiniteField);
        }
        for j in 0..ACTIVE {
            let point = fields.point((j as f64 + 0.5) * SPACING)?;
            fields.call_active[j] = point.call / fields.call_scale;
            fields.shape_active[j] = point.risk_shape;
        }
        Ok(fields)
    }

    pub fn point(&self, y: f64) -> Result<Point, Error> {
        if !y.is_finite() || !(0.0..=LENGTH).contains(&y) {
            return Err(Error::InvalidCoordinate);
        }
        let kp = self.k_plus;
        let km = self.k_minus;
        let minus_exp = (km * y).exp();
        let plus_weighted = self.a_at_upper * (kp * (y - LENGTH)).exp();
        let call = -Q / R
            * (self.a * exp_remainder(kp * y) / kp + self.b_weight * exp_remainder(km * y) / km);
        let call_dy = if y <= 0.5 * LENGTH {
            -Q / R * (self.a * (kp * y).exp_m1() + self.b_weight * (km * y).exp_m1())
        } else {
            -Q / R
                * (self.a_at_upper * (kp * (y - LENGTH)).exp_m1()
                    + self.b_weight * (km * LENGTH).exp() * (km * (y - LENGTH)).exp_m1())
        };
        let call_dyy = -Q / R * (kp * plus_weighted + km * self.b_weight * minus_exp);
        let gap_exp = ((km - kp) * (LENGTH - y)).exp();
        let hit = minus_exp * (kp - km * gap_exp) / self.hit_denominator;
        let hit_dy =
            kp * km / self.hit_denominator * minus_exp * -(((km - kp) * (LENGTH - y)).exp_m1());
        let hit_dyy = kp * km / self.hit_denominator * minus_exp * (km - kp * gap_exp);
        // The positive-root exponential is bounded by exp(kp*L) < 6e14
        // in this fixed-constant profile. No arbitrary-parameter API is implied.
        let one_minus_hit = -(kp / self.hit_denominator * (km * y).exp_m1()
            + self.hit_plus_weight * (kp * y).exp_m1());
        let risk_shape = hit * (2.0 - hit);
        let risk_shape_dy = 2.0 * one_minus_hit * hit_dy;
        let risk_shape_dyy = 2.0 * one_minus_hit * hit_dyy - 2.0 * hit_dy * hit_dy;
        let point = Point {
            call,
            call_dy,
            call_dyy,
            hit,
            hit_dy,
            hit_dyy,
            one_minus_hit,
            risk_shape,
            risk_shape_dy,
            risk_shape_dyy,
        };
        if [
            call,
            call_dy,
            call_dyy,
            hit,
            hit_dy,
            hit_dyy,
            one_minus_hit,
            risk_shape,
            risk_shape_dy,
            risk_shape_dyy,
        ]
        .iter()
        .any(|v| !v.is_finite())
        {
            return Err(Error::NonfiniteField);
        }
        Ok(point)
    }

    pub fn phase(&self, boundary: f64) -> Result<Phase, Error> {
        if !boundary.is_finite() || !(LOW..=HIGH).contains(&boundary) {
            return Err(Error::InvalidCoordinate);
        }
        let gap = RESET - boundary;
        let reset = self.point(gap)?;
        let intercept = (Q * boundary + DIFFUSION * self.call_dyy_zero) / R;
        let reset_value = intercept + reset.call;
        let reset_cost = self.delta * reset_value - intercept;
        let amplitude =
            self.missing / (self.missing + self.delta * reset.one_minus_hit * reset.one_minus_hit);
        let mfpt_reset = -gap / MU
            + DIFFUSION / (MU * MU)
                * (MU * (LENGTH - gap) / DIFFUSION).exp()
                * (MU * gap / DIFFUSION).exp_m1();
        let event_rate = 1.0 / (TAU + mfpt_reset);
        let mfpt_dgap = (MU * (LENGTH - gap) / DIFFUSION).exp_m1() / MU;
        let reset_cost_db = -self.missing * Q / R - self.delta * reset.call_dy;
        let event_rate_db = event_rate * event_rate * mfpt_dgap;
        let call_age = std::array::from_fn(|j| {
            let waiting = (-R * (j as f64 + 0.5) * DT).exp();
            (waiting * reset_value - intercept) / self.call_scale
        });
        let risk_age = std::array::from_fn(|j| {
            (-R * (j as f64 + 0.5) * DT).exp() * amplitude * reset.risk_shape
        });
        let risk_active = self.shape_active.map(|value| amplitude * value);
        if [
            intercept,
            reset_value,
            reset_cost,
            amplitude,
            mfpt_reset,
            event_rate,
            reset_cost_db,
            event_rate_db,
        ]
        .iter()
        .chain(call_age.iter())
        .chain(risk_age.iter())
        .chain(risk_active.iter())
        .any(|v| !v.is_finite())
        {
            return Err(Error::NonfiniteField);
        }
        Ok(Phase {
            intercept,
            reset_value,
            reset_cost,
            amplitude,
            mfpt_reset,
            event_rate,
            reset_cost_db,
            event_rate_db,
            call_active: self.call_active,
            risk_active,
            call_age,
            risk_age,
        })
    }

    pub fn observations(&self, state: &State, cell: usize) -> Result<[f64; 2], Error> {
        if cell >= CELLS {
            return Err(Error::InvalidCell);
        }
        validate_reflected_state(state)?;
        let phase = self.phase(state.boundary[cell])?;
        let mut observations = [0.0_f64; 2];
        for j in 0..ACTIVE {
            observations[0] += state.active[cell][j] * phase.call_active[j];
            observations[1] += state.active[cell][j] * phase.risk_active[j];
        }
        for j in 0..AGE {
            observations[0] += state.age[cell][j] * phase.call_age[j];
            observations[1] += state.age[cell][j] * phase.risk_age[j];
        }
        if observations.iter().any(|v| !v.is_finite()) {
            return Err(Error::NonfiniteField);
        }
        Ok(observations)
    }
}

pub fn validate_reflected_state(state: &State) -> Result<(), Error> {
    state.validate()?;
    if state.escape.iter().any(|escape| *escape != 0.0) {
        return Err(Error::NonzeroEscape);
    }
    Ok(())
}

#[derive(Clone, Debug)]
pub struct ReflectedStep {
    pub state: State,
    pub lower_events: [f64; CELLS],
    pub returned_upper: [f64; CELLS],
}

/// Return the pinned kernel's newly removed top mass to the last active bin.
/// Lower events, exact FIFO shifting, and new-frame reset are untouched.
pub fn reflected_law_step(state: &State, velocity: [f64; CELLS]) -> Result<ReflectedStep, Error> {
    validate_reflected_state(state)?;
    let (mut next, lower_events) = hcsn_qvi::law_step(state, velocity)?;
    let returned_upper = next.escape;
    for (cell, returned) in returned_upper.iter().enumerate() {
        next.active[cell][ACTIVE - 1] += returned;
        next.escape[cell] = 0.0;
    }
    validate_reflected_state(&next)?;
    Ok(ReflectedStep {
        state: next,
        lower_events,
        returned_upper,
    })
}
