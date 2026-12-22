//! Coupled reflected research network. Old-layout arrays are explicit initializers,
//! not compatible model bytes. The physics and the reflected profile are fixed.
#![forbid(unsafe_code)]

use crate::hcsn_qvi::State;
use crate::hcsn_qvi::ACTIVE;
use crate::hcsn_qvi::AGE;
use crate::hcsn_qvi::CELLS;
use crate::hcsn_qvi::HIGH;
use crate::hcsn_qvi::LOW;
use crate::hcsn_qvi::MAX_SEQUENCE_STEPS;
use crate::hcsn_qvi::PARAMETERS;
use crate::hcsn_qvi::RELAXATION;
use crate::hcsn_qvi::SPAN;
use crate::hcsn_qvi::{self};
use crate::reflected_ops::reflected_law_step;
use crate::reflected_ops::validate_reflected_state;
use crate::reflected_ops::Fields;
use crate::reflected_ops::{self};

pub const PROFILE: &str =
    "hepta.hcsn.reflected-network.fixed-physics.8cell-166parameter.research.v1";

#[derive(Debug)]
pub enum Error {
    FieldLaw(reflected_ops::Error),
    Kernel(hcsn_qvi::Error),
    NonfiniteParameter,
    NonpositiveGain,
    InvalidInput,
    NonfiniteComputation,
}
impl From<reflected_ops::Error> for Error {
    fn from(error: reflected_ops::Error) -> Self {
        Self::FieldLaw(error)
    }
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

pub(crate) fn sigmoid(value: f64) -> f64 {
    let exponential = (-value.abs()).exp();
    if value >= 0.0 {
        1.0 / (1.0 + exponential)
    } else {
        exponential / (1.0 + exponential)
    }
}
pub(crate) fn sigmoid_slope(value: f64) -> f64 {
    let exponential = (-value.abs()).exp();
    exponential / (1.0 + exponential).powi(2)
}
fn softplus(value: f64) -> f64 {
    value.max(0.0) + (-value.abs()).exp().ln_1p()
}
fn bounded_boundary(raw: f64) -> f64 {
    let fraction = sigmoid(raw);
    if fraction <= 0.5 {
        LOW + SPAN * fraction
    } else {
        HIGH - SPAN * (1.0 - fraction)
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum TraceMode {
    Omit,
    Retain,
}

#[derive(Clone, Debug)]
pub struct Step {
    pub state: State,
    pub observations: [[f64; 2]; CELLS],
    pub drive: [f64; CELLS],
    pub target: [f64; CELLS],
    pub velocity: [f64; CELLS],
    pub events: [f64; CELLS],
    pub returned_upper: [f64; CELLS],
}

#[derive(Clone, Debug)]
pub struct Forward {
    pub profile: &'static str,
    pub state: State,
    pub features: [f64; 8],
    pub logits: [f64; 10],
    pub event_count: [f64; CELLS],
    pub returned_upper_total: [f64; CELLS],
    pub maximum_mass_error: f64,
    pub minimum_probability: f64,
    pub trace: Vec<Step>,
}

#[derive(Clone, Debug)]
pub struct Network {
    values: [f64; PARAMETERS],
    gains: [[f64; 2]; CELLS],
    fields: Fields,
}
impl Network {
    /// Import a numerical starting point in the declared 166-number layout.
    /// This makes no claim of compatibility with any previous model profile.
    pub fn from_research_initializer(values: [f64; PARAMETERS]) -> Result<Self, Error> {
        if values.iter().any(|value| !value.is_finite()) {
            return Err(Error::NonfiniteParameter);
        }
        let mut gains = [[0.0_f64; 2]; CELLS];
        for (cell, row) in gains.iter_mut().enumerate() {
            for (channel, gain) in row.iter_mut().enumerate() {
                *gain = softplus(values[28 + 2 * cell + channel]);
                if !gain.is_finite() || *gain <= 0.0 {
                    return Err(Error::NonpositiveGain);
                }
            }
        }
        Ok(Self {
            values,
            gains,
            fields: Fields::new()?,
        })
    }

    pub fn parameters(&self) -> &[f64; PARAMETERS] {
        &self.values
    }
    pub(crate) fn gains(&self) -> &[[f64; 2]; CELLS] {
        &self.gains
    }
    pub(crate) fn fields(&self) -> &Fields {
        &self.fields
    }

    pub fn initial_state(&self) -> Result<State, Error> {
        let mut state = State {
            boundary: [0.0; CELLS],
            active: [[0.0; ACTIVE]; CELLS],
            age: [[0.0; AGE]; CELLS],
            escape: [0.0; CELLS],
        };
        for cell in 0..CELLS {
            state.boundary[cell] = bounded_boundary(self.values[68 + cell]);
            state.active[cell] = hcsn_qvi::deposit(state.boundary[cell])?;
        }
        validate_reflected_state(&state)?;
        Ok(state)
    }

    /// Every controller reads the same old state, including cross-layer inputs.
    pub fn step(&self, state: &State, input: [f64; 5]) -> Result<Step, Error> {
        if input.iter().any(|value| !value.is_finite()) {
            return Err(Error::InvalidInput);
        }
        validate_reflected_state(state)?;
        let normalized = state.boundary.map(|b| 2.0 * (b - LOW) / SPAN - 1.0);
        let mut observations = [[0.0_f64; 2]; CELLS];
        let mut drive = [0.0_f64; CELLS];
        let mut target = [0.0_f64; CELLS];
        let mut velocity = [0.0_f64; CELLS];
        for cell in 0..CELLS {
            observations[cell] = self.fields.observations(state, cell)?;
            let mut value = self.values[20 + cell];
            if cell < 4 {
                for (column, entry) in input.iter().enumerate() {
                    value += entry * self.values[5 * cell + column];
                }
            }
            value += -self.gains[cell][0] * observations[cell][0]
                + self.gains[cell][1] * observations[cell][1];
            value += self.values[44 + cell] * normalized[cell];
            if cell >= 4 {
                for (lower, entry) in normalized[..4].iter().enumerate() {
                    value += entry * self.values[52 + 4 * (cell - 4) + lower];
                }
            }
            if !value.is_finite() {
                return Err(Error::NonfiniteComputation);
            }
            drive[cell] = value;
            target[cell] = bounded_boundary(value);
            velocity[cell] = RELAXATION * (target[cell] - state.boundary[cell]);
        }
        let result = reflected_law_step(state, velocity)?;
        Ok(Step {
            state: result.state,
            observations,
            drive,
            target,
            velocity,
            events: result.lower_events,
            returned_upper: result.returned_upper,
        })
    }

    pub fn forward(&self, inputs: &[[f64; 5]], trace_mode: TraceMode) -> Result<Forward, Error> {
        if inputs.is_empty() || inputs.len() > MAX_SEQUENCE_STEPS {
            return Err(Error::InvalidInput);
        }
        let mut state = self.initial_state()?;
        let mut accumulated = [0.0_f64; 4];
        let mut event_count = [0.0_f64; CELLS];
        let mut returned_upper_total = [0.0_f64; CELLS];
        let mut maximum_mass_error = 0.0_f64;
        let mut minimum_probability = 1.0_f64;
        let mut trace = Vec::new();
        for input in inputs {
            let step = self.step(&state, *input)?;
            for cell in 0..CELLS {
                event_count[cell] += step.events[cell];
                returned_upper_total[cell] += step.returned_upper[cell];
                maximum_mass_error = maximum_mass_error.max((step.state.mass(cell) - 1.0).abs());
                for value in step.state.active[cell]
                    .iter()
                    .chain(step.state.age[cell].iter())
                    .chain(std::iter::once(&step.state.escape[cell]))
                {
                    minimum_probability = minimum_probability.min(*value);
                }
            }
            for (upper, value) in accumulated.iter_mut().enumerate() {
                *value += 2.0 * (step.state.boundary[4 + upper] - LOW) / SPAN - 1.0;
            }
            state = step.state.clone();
            if trace_mode == TraceMode::Retain {
                trace.push(step);
            }
        }
        let mut features = [0.0_f64; 8];
        for upper in 0..4 {
            features[upper] = accumulated[upper] / inputs.len() as f64;
            features[upper + 4] = 2.0 * (state.boundary[4 + upper] - LOW) / SPAN - 1.0;
        }
        let mut logits = [0.0_f64; 10];
        for (out, value) in logits.iter_mut().enumerate() {
            *value = self.values[156 + out];
            for (feature, entry) in features.iter().enumerate() {
                *value += entry * self.values[76 + feature * 10 + out];
            }
            if !value.is_finite() {
                return Err(Error::NonfiniteComputation);
            }
        }
        Ok(Forward {
            profile: PROFILE,
            state,
            features,
            logits,
            event_count,
            returned_upper_total,
            maximum_mass_error,
            minimum_probability,
            trace,
        })
    }
}
