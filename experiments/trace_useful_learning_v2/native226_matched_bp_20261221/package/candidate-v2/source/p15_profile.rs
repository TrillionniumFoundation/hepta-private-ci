//! New 226-number research profile. No old model wire-format compatibility.
//! Upper gains are stored as actual effective values, without inverse softplus.
//! All physics and temporal ordering use the pinned reflected law.
#![forbid(unsafe_code)]

use crate::hcsn_qvi::{self, State, ACTIVE, AGE, CELLS, HIGH, LOW, MAX_SEQUENCE_STEPS, RELAXATION, SPAN};
use crate::network::{self, Forward, Network, Step};
use crate::reflected_ops::{self, reflected_law_step, validate_reflected_state, Fields};

pub const PROFILE: &str =
    "hepta.hcsn.reflected-network.p15.226parameter.upper-effective-gain.research.v1";
pub const PARAMETERS: usize = 226;
pub const GAIN_MIN: f64 = 1e-8;
pub type Coefficients = [[f64; 23]; 4];
pub type Features = [[f64; 23]; 4];

#[derive(Debug)]
pub enum Error {
    Original(network::Error),
    Field(reflected_ops::Error),
    Kernel(hcsn_qvi::Error),
    Io(std::io::Error),
    Invalid(&'static str),
}
impl From<network::Error> for Error {
    fn from(value: network::Error) -> Self { Self::Original(value) }
}
impl From<reflected_ops::Error> for Error {
    fn from(value: reflected_ops::Error) -> Self { Self::Field(value) }
}
impl From<hcsn_qvi::Error> for Error {
    fn from(value: hcsn_qvi::Error) -> Self { Self::Kernel(value) }
}
impl From<std::io::Error> for Error {
    fn from(value: std::io::Error) -> Self { Self::Io(value) }
}
impl std::fmt::Display for Error {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        write!(f, "{PROFILE}: {self:?}")
    }
}
impl std::error::Error for Error {}
pub type Result<T> = std::result::Result<T, Error>;

pub fn old_index(upper: usize, column: usize) -> usize {
    assert!(upper < 4 && column < 8);
    match column {
        0 => 24 + upper,
        1 => 48 + upper,
        2..=5 => 52 + 4 * upper + column - 2,
        6 => 36 + 2 * upper,
        7 => 37 + 2 * upper,
        _ => unreachable!(),
    }
}
fn softplus(value: f64) -> f64 {
    value.max(0.0) + (-value.abs()).exp().ln_1p()
}
fn bounded_boundary(raw: f64) -> f64 {
    let fraction = network::sigmoid(raw);
    if fraction <= 0.5 {
        LOW + SPAN * fraction
    } else {
        HIGH - SPAN * (1.0 - fraction)
    }
}
fn normalized(state: &State) -> [f64; CELLS] {
    state.boundary.map(|b| 2.0 * (b - LOW) / SPAN - 1.0)
}

/// Ordered X=[1,self,lower0..3,-Call,Risk], then P15 on clipped X[1..6].
/// Each product uses one ordinary binary64 multiplication. No target/ID input.
fn row(normalized: &[f64; CELLS], observations: [f64; 2], upper: usize)
    -> Result<([f64; 23], [i8; 5])>
{
    let mut result = [0.0; 23];
    result[0] = 1.0;
    result[1] = normalized[4 + upper];
    result[2..6].copy_from_slice(&normalized[..4]);
    result[6] = -observations[0];
    result[7] = observations[1];
    if result[..8].iter().any(|x| !x.is_finite()) {
        return Err(Error::Invalid("nonfinite actual eight-column observation"));
    }
    let mut clipped = [0.0; 5];
    let mut flags = [0; 5];
    for j in 0..5 {
        let value = result[1 + j];
        (clipped[j], flags[j]) = if value < -1.0 {
            (-1.0, -1)
        } else if value > 1.0 {
            (1.0, 1)
        } else {
            (value, 0) // retains signed zero; finite inputs already required
        };
    }
    let mut k = 8;
    for i in 0..5 {
        for j in i..5 {
            result[k] = clipped[i] * clipped[j];
            k += 1;
        }
    }
    if k != 23 || result.iter().any(|x| !x.is_finite()) {
        return Err(Error::Invalid("nonfinite P15 feature or wrong pair count"));
    }
    Ok((result, flags))
}

/// Read-only observation of an already completed original step, using OLD state.
pub fn features_for_original_step(old: &State, step: &Step) -> Result<Features> {
    validate_reflected_state(old)?;
    let n = normalized(old);
    let mut result = [[0.0; 23]; 4];
    for upper in 0..4 {
        result[upper] = row(&n, step.observations[4 + upper], upper)?.0;
    }
    Ok(result)
}

#[derive(Clone, Debug)]
pub struct ControlStep {
    pub native: Step,
    pub features: Features,
    pub clip_flags: [[i8; 5]; 4],
}
#[derive(Default, Clone, Debug)]
pub struct Work {
    pub initial_attempts: u64,
    pub initial_completed: u64,
    pub step_attempts: u64,
    pub steps_completed: u64,
    pub completed_feature_rows: u64,
    pub completed_feature_products: u64,
    pub completed_extension_terms: u64,
}

#[derive(Clone, Debug)]
pub struct Network226 {
    values: [f64; PARAMETERS],
    gains: [[f64; 2]; CELLS],
    fields: Fields,
}
impl Network226 {
    fn embedded_values(original: &Network) -> [f64; PARAMETERS] {
        let mut result = [0.0; PARAMETERS];
        result[..166].copy_from_slice(original.parameters());
        for upper in 0..4 {
            // Actual gain bits from the original native constructor, not inversion.
            result[36 + 2 * upper] = original.gains()[4 + upper][0];
            result[37 + 2 * upper] = original.gains()[4 + upper][1];
        }
        result
    }

    pub fn embed_original(original: &Network) -> Result<Self> {
        Self::from_profile_values(Self::embedded_values(original))
    }

    pub fn from_fixed_edit(original: &Network, selected: &Coefficients) -> Result<Self> {
        if selected.iter().flatten().any(|v| !v.is_finite())
            || selected.iter().any(|r| r[6] < GAIN_MIN || r[7] < GAIN_MIN) {
            return Err(Error::Invalid("fixed selected coefficients invalid"));
        }
        let mut values = Self::embedded_values(original);
        for upper in 0..4 {
            for column in 0..8 {
                values[old_index(upper, column)] = selected[upper][column];
            }
            values[166 + 15 * upper..181 + 15 * upper]
                .copy_from_slice(&selected[upper][8..23]);
        }
        let candidate = Self::from_profile_values(values)?;
        if !candidate.frozen134_equal(original.parameters())
            || candidate.coefficients().iter().flatten().zip(selected.iter().flatten())
                .any(|(a, b)| a.to_bits() != b.to_bits()) {
            return Err(Error::Invalid("fixed support or selected bytes changed"));
        }
        Ok(candidate)
    }

    /// This layout is new: indices 36..43 hold EFFECTIVE upper gains.
    /// Lower gain indices 28..35 retain their original raw-softplus meaning.
    pub fn from_profile_values(values: [f64; PARAMETERS]) -> Result<Self> {
        if values.iter().any(|v| !v.is_finite()) {
            return Err(Error::Invalid("nonfinite 226-parameter value"));
        }
        let mut gains = [[0.0; 2]; CELLS];
        for cell in 0..CELLS {
            for channel in 0..2 {
                gains[cell][channel] = if cell < 4 {
                    softplus(values[28 + 2 * cell + channel])
                } else {
                    values[28 + 2 * cell + channel]
                };
                if !gains[cell][channel].is_finite()
                    || gains[cell][channel] <= 0.0
                    || (cell >= 4 && gains[cell][channel] < GAIN_MIN) {
                    return Err(Error::Invalid("invalid actual gain"));
                }
            }
        }
        Ok(Self { values, gains, fields: Fields::new()? })
    }

    pub fn parameters(&self) -> &[f64; PARAMETERS] { &self.values }
    pub fn coefficients(&self) -> Coefficients {
        std::array::from_fn(|upper| std::array::from_fn(|column| {
            if column < 8 { self.values[old_index(upper, column)] }
            else { self.values[166 + 15 * upper + column - 8] }
        }))
    }
    pub fn frozen134_equal(&self, original: &[f64; 166]) -> bool {
        let mut mutable = [false; 166];
        for upper in 0..4 {
            for column in 0..8 { mutable[old_index(upper, column)] = true; }
        }
        (0..166).all(|i| mutable[i] || self.values[i].to_bits() == original[i].to_bits())
    }
    pub fn nonzero_extension_terms_per_step(&self) -> u64 {
        self.values[166..].iter().filter(|x| **x != 0.0).count() as u64
    }
    pub fn initial_state(&self) -> Result<State> {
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

    /// All eight controllers still read the same OLD state.
    pub fn step(&self, state: &State, input: [f64; 5]) -> Result<ControlStep> {
        if input.iter().any(|v| !v.is_finite()) {
            return Err(Error::Invalid("nonfinite external input"));
        }
        validate_reflected_state(state)?;
        let n = normalized(state);
        let mut observations = [[0.0; 2]; CELLS];
        let mut drive = [0.0; CELLS];
        let mut target = [0.0; CELLS];
        let mut velocity = [0.0; CELLS];
        let mut features = [[0.0; 23]; 4];
        let mut clip_flags = [[0; 5]; 4];
        for cell in 0..CELLS {
            observations[cell] = self.fields.observations(state, cell)?;
            let mut value = self.values[20 + cell];
            if cell < 4 {
                for (column, entry) in input.iter().enumerate() {
                    value += entry * self.values[5 * cell + column];
                }
            }
            // Preserve the original arithmetic order for the original eight terms.
            value += -self.gains[cell][0] * observations[cell][0]
                + self.gains[cell][1] * observations[cell][1];
            value += self.values[44 + cell] * n[cell];
            if cell >= 4 {
                for (lower, entry) in n[..4].iter().enumerate() {
                    value += entry * self.values[52 + 4 * (cell - 4) + lower];
                }
                let upper = cell - 4;
                (features[upper], clip_flags[upper]) = row(&n, observations[cell], upper)?;
                for column in 0..15 {
                    let coefficient = self.values[166 + 15 * upper + column];
                    // Skipping both signed zeros preserves the exact old path.
                    if coefficient != 0.0 {
                        value += coefficient * features[upper][8 + column];
                    }
                }
            }
            if !value.is_finite() {
                return Err(Error::Invalid("nonfinite actual drive"));
            }
            drive[cell] = value;
            target[cell] = bounded_boundary(value);
            velocity[cell] = RELAXATION * (target[cell] - state.boundary[cell]);
        }
        let result = reflected_law_step(state, velocity)?;
        Ok(ControlStep {
            native: Step {
                state: result.state, observations, drive, target, velocity,
                events: result.lower_events, returned_upper: result.returned_upper,
            },
            features, clip_flags,
        })
    }

    /// Observer receives the initial state, then each completed true law step.
    /// No supplied trajectory is accepted. Observer I/O is included in timed work.
    /// On failure its existing output prefix remains; partial-step internals unknown.
    pub fn forward_observed<F>(
        &self, inputs: &[[f64; 5]], work: &mut Work, mut observe: F
    ) -> Result<Forward>
    where F: FnMut(usize, &State, Option<&ControlStep>) -> Result<()>
    {
        if inputs.is_empty() || inputs.len() > MAX_SEQUENCE_STEPS {
            return Err(Error::Invalid("invalid sequence length"));
        }
        work.initial_attempts += 1;
        let mut state = self.initial_state()?;
        work.initial_completed += 1;
        observe(0, &state, None)?;
        let mut accumulated = [0.0; 4];
        let mut event_count = [0.0; CELLS];
        let mut returned_upper_total = [0.0; CELLS];
        let mut maximum_mass_error = 0.0_f64;
        let mut minimum_probability = 1.0_f64;
        for (tick, input) in inputs.iter().enumerate() {
            work.step_attempts += 1;
            let controlled = self.step(&state, *input)?;
            work.steps_completed += 1;
            work.completed_feature_rows += 4;
            work.completed_feature_products += 60;
            work.completed_extension_terms += self.nonzero_extension_terms_per_step();
            let step = &controlled.native;
            observe(tick + 1, &step.state, Some(&controlled))?;
            for cell in 0..CELLS {
                event_count[cell] += step.events[cell];
                returned_upper_total[cell] += step.returned_upper[cell];
                maximum_mass_error =
                    maximum_mass_error.max((step.state.mass(cell) - 1.0).abs());
                for value in step.state.active[cell].iter()
                    .chain(step.state.age[cell].iter())
                    .chain(std::iter::once(&step.state.escape[cell])) {
                    minimum_probability = minimum_probability.min(*value);
                }
            }
            for (upper, value) in accumulated.iter_mut().enumerate() {
                *value += 2.0 * (step.state.boundary[4 + upper] - LOW) / SPAN - 1.0;
            }
            state = step.state.clone();
        }
        let mut features = [0.0; 8];
        for upper in 0..4 {
            features[upper] = accumulated[upper] / inputs.len() as f64;
            features[upper + 4] = 2.0 * (state.boundary[4 + upper] - LOW) / SPAN - 1.0;
        }
        let mut logits = [0.0; 10];
        for (out, value) in logits.iter_mut().enumerate() {
            *value = self.values[156 + out];
            for (feature, entry) in features.iter().enumerate() {
                *value += entry * self.values[76 + feature * 10 + out];
            }
            if !value.is_finite() {
                return Err(Error::Invalid("nonfinite actual logit"));
            }
        }
        Ok(Forward {
            profile: PROFILE, state, features, logits, event_count,
            returned_upper_total, maximum_mass_error, minimum_probability,
            trace: Vec::new(), // observer retains the prescribed evidence
        })
    }
}

// Isolated matched92 BP candidate; original forward bytes above are unchanged.
#[path = "p15_reverse.rs"]
pub(crate) mod reverse;
