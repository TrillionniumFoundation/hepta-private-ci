//! Additive research-only CPU inference for the pinned 166-parameter QVI model.
//! No selection, admission, publication, activation or HCSNPD01 compatibility.
#![forbid(unsafe_code)]

pub const CELLS: usize = 8;
pub const ACTIVE: usize = 40;
pub const AGE: usize = 8;
pub const PARAMETERS: usize = 166;
pub const MODEL_BYTES: usize = 1526;
/// Bounded temporal execution/trace allocation; independent of PD01.
pub const MAX_SEQUENCE_STEPS: usize = 16_384;
pub const MU: f64 = -0.5;
pub const SIGMA: f64 = 0.25;
pub const R: f64 = 0.5;
pub const Q: f64 = 1.0;
pub const RESET: f64 = 0.2;
pub const TAU: f64 = 0.1;
pub const LOW: f64 = -0.45;
pub const HIGH: f64 = -0.05;
pub const SPAN: f64 = HIGH - LOW;
pub const RELAXATION: f64 = 1.5;
pub const LENGTH: f64 = 2.0;
pub const SPACING: f64 = 0.05;
pub const DT: f64 = TAU / AGE as f64;
pub const SCHEMA_PROFILE: &str =
    "hepta.hcsn.qvi.v1.HCSNQ001.f64le.166-parameters.8-cells.40-active.8-age.10-logits";
pub const RUNTIME_PROFILE: &str =
    "hepta.hcsn.qvi.v1.full-law-qvi.euler-fifo.b3-new-frame.dt-0.0125.boundary-only";
pub const DEVICE_PROFILE: &str = "hepta.hcsn.qvi.v1.native-cpu.f64.exp-expm1-ln1p.no-quantization";
pub const OBJECTIVE_PROFILE: &str = "hepta.hcsn.qvi.v1.ten-class-logits";
pub const COMPATIBILITY_PROFILE: &str = "hepta.hcsn.qvi.v1.external-normalized-5-features.1-through-16384-steps.learned-initial-boundary";
pub const NORMALIZATION_PROFILE: &str =
    "hepta.hcsn.qvi.v1.external-normalized-f64-5-features.no-input-transform";
const MAGIC: &[u8; 8] = b"HCSNQ001";
const CONSTANTS: [f64; 11] = [
    MU, SIGMA, R, Q, RESET, TAU, LOW, HIGH, RELAXATION, LENGTH, SPACING,
];
const SHAPES: [(u16, u16, u16, u32); 7] = [
    (2, 4, 5, 20),
    (1, 8, 1, 8),
    (2, 8, 2, 16),
    (1, 24, 1, 24),
    (1, 8, 1, 8),
    (2, 8, 10, 80),
    (1, 10, 1, 10),
];

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum Error {
    Length,
    Magic,
    Version,
    ScalarType,
    ParameterCount,
    Topology,
    Shape,
    Constants,
    NonfiniteParameter,
    NonpositiveGain,
    InvalidInput,
    InvalidState,
    InvalidBoundary,
    InvalidVelocity,
    NumericalFailure,
}
impl std::fmt::Display for Error {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        write!(f, "HCSNQ001 rejected: {self:?}")
    }
}
impl std::error::Error for Error {}

fn sigmoid(x: f64) -> f64 {
    let e = (-x.abs()).exp();
    if x >= 0.0 {
        1.0 / (1.0 + e)
    } else {
        e / (1.0 + e)
    }
}
fn softplus(x: f64) -> f64 {
    x.max(0.0) + (-x.abs()).exp().ln_1p()
}
fn kappa() -> f64 {
    ((MU * MU + 2.0 * R * SIGMA * SIGMA).sqrt() + MU) / (SIGMA * SIGMA)
}

struct Reader<'a> {
    data: &'a [u8],
    position: usize,
}
impl<'a> Reader<'a> {
    fn take<const N: usize>(&mut self) -> Result<[u8; N], Error> {
        let end = self.position.checked_add(N).ok_or(Error::Length)?;
        let raw = self.data.get(self.position..end).ok_or(Error::Length)?;
        self.position = end;
        raw.try_into().map_err(|_| Error::Length)
    }
    fn u16(&mut self) -> Result<u16, Error> {
        Ok(u16::from_be_bytes(self.take()?))
    }
    fn u32(&mut self) -> Result<u32, Error> {
        Ok(u32::from_be_bytes(self.take()?))
    }
    fn f64(&mut self) -> Result<f64, Error> {
        Ok(f64::from_le_bytes(self.take()?))
    }
}

#[derive(Clone, Debug)]
struct PhaseFields {
    k: f64,
    call_scale: f64,
    call: [f64; ACTIVE],
    psi: [f64; ACTIVE],
    waiting: [f64; AGE],
    delta: f64,
    missing: f64,
}
impl PhaseFields {
    fn new() -> Self {
        let k = kappa();
        let call_scale = Q / (R * k) * (k * LENGTH + (-k * LENGTH).exp_m1());
        let call = std::array::from_fn(|j| {
            let y = (j as f64 + 0.5) * SPACING;
            Q / (R * k) * (k * y + (-k * y).exp_m1()) / call_scale
        });
        let psi = std::array::from_fn(|j| {
            let y = (j as f64 + 0.5) * SPACING;
            let e = (-k * y).exp();
            e * (2.0 - e)
        });
        Self {
            k,
            call_scale,
            call,
            psi,
            waiting: std::array::from_fn(|j| (-R * (j as f64 + 0.5) * DT).exp()),
            delta: (-R * TAU).exp(),
            missing: -(-R * TAU).exp_m1(),
        }
    }
}
/// Whether to retain complete per-step states for scientific replay.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum TraceMode {
    Omit,
    Retain,
}

#[derive(Clone, Debug)]
pub struct Model {
    values: [f64; PARAMETERS],
    gains: [[f64; 2]; CELLS],
    fields: PhaseFields,
}
impl Model {
    pub fn decode(data: &[u8]) -> Result<Self, Error> {
        if data.len() != MODEL_BYTES {
            return Err(Error::Length);
        }
        let mut r = Reader { data, position: 0 };
        if &r.take::<8>()? != MAGIC {
            return Err(Error::Magic);
        }
        if r.u32()? != 1 {
            return Err(Error::Version);
        }
        if r.u32()? != 1 {
            return Err(Error::ScalarType);
        }
        if r.u32()? != 7 || r.u32()? != 166 {
            return Err(Error::ParameterCount);
        }
        if r.u32()? != 1 {
            return Err(Error::Topology);
        }
        for expected in [8, 4, 5, 10, 40, 8] {
            if r.u16()? != expected {
                return Err(Error::Shape);
            }
        }
        for expected in CONSTANTS {
            if r.f64()?.to_bits() != expected.to_bits() {
                return Err(Error::Constants);
            }
        }
        for (rank, dim0, dim1, count) in SHAPES {
            if r.u16()? != rank || r.u16()? != dim0 || r.u16()? != dim1 || r.u32()? != count {
                return Err(Error::Shape);
            }
        }
        let mut values = [0.0; PARAMETERS];
        for x in &mut values {
            *x = r.f64()?
        }
        if r.position != data.len() {
            return Err(Error::Length);
        }
        Self::from_parameters(values)
    }
    pub fn from_parameters(values: [f64; PARAMETERS]) -> Result<Self, Error> {
        if values.iter().any(|x| !x.is_finite()) {
            return Err(Error::NonfiniteParameter);
        }
        let mut gains = [[0.0; 2]; CELLS];
        for (cell, row) in gains.iter_mut().enumerate() {
            for (channel, x) in row.iter_mut().enumerate() {
                *x = softplus(values[28 + 2 * cell + channel]);
                if !x.is_finite() || *x <= 0.0 {
                    return Err(Error::NonpositiveGain);
                }
            }
        }
        Ok(Self {
            values,
            gains,
            fields: PhaseFields::new(),
        })
    }
    pub fn parameters(&self) -> &[f64; PARAMETERS] {
        &self.values
    }
    pub fn encode(&self) -> Vec<u8> {
        let mut out = MAGIC.to_vec();
        for x in [1_u32, 1, 7, 166, 1] {
            out.extend_from_slice(&x.to_be_bytes())
        }
        for x in [8_u16, 4, 5, 10, 40, 8] {
            out.extend_from_slice(&x.to_be_bytes())
        }
        for x in CONSTANTS {
            out.extend_from_slice(&x.to_le_bytes())
        }
        for (rank, dim0, dim1, count) in SHAPES {
            for x in [rank, dim0, dim1] {
                out.extend_from_slice(&x.to_be_bytes())
            }
            out.extend_from_slice(&count.to_be_bytes())
        }
        for x in self.values {
            out.extend_from_slice(&x.to_le_bytes())
        }
        out
    }
    pub fn initial_state(&self) -> Result<State, Error> {
        let mut result = State {
            boundary: [0.0; CELLS],
            active: [[0.0; ACTIVE]; CELLS],
            age: [[0.0; AGE]; CELLS],
            escape: [0.0; CELLS],
        };
        for cell in 0..CELLS {
            result.boundary[cell] = LOW + SPAN * sigmoid(self.values[68 + cell]);
            result.active[cell] = deposit(result.boundary[cell])?
        }
        result.validate()?;
        Ok(result)
    }
    /// All cells read the old boundary vector. Only boundary messages cross a
    /// layer; Call/Risk law observations stay within their own cell.
    pub fn step(&self, state: &State, input: [f64; 5]) -> Result<Step, Error> {
        if input.iter().any(|x| !x.is_finite()) {
            return Err(Error::InvalidInput);
        }
        state.validate()?;
        let normalized = state.boundary.map(|b| 2.0 * (b - LOW) / SPAN - 1.0);
        let mut observations = [[0.0; 2]; CELLS];
        let mut drive = [0.0; CELLS];
        let mut target = [0.0; CELLS];
        let mut velocity = [0.0; CELLS];
        for cell in 0..CELLS {
            observations[cell] = phase_observations_with_fields(state, cell, &self.fields)?;
            let mut value = self.values[20 + cell];
            if cell < 4 {
                for (column, x) in input.iter().enumerate() {
                    value += *x * self.values[5 * cell + column]
                }
            }
            value += -self.gains[cell][0] * observations[cell][0]
                + self.gains[cell][1] * observations[cell][1];
            value += self.values[44 + cell] * normalized[cell];
            if cell >= 4 {
                for (lower, b) in normalized[..4].iter().enumerate() {
                    value += *b * self.values[52 + 4 * (cell - 4) + lower]
                }
            }
            if !value.is_finite() {
                return Err(Error::NumericalFailure);
            }
            drive[cell] = value;
            target[cell] = LOW + SPAN * sigmoid(value);
            velocity[cell] = RELAXATION * (target[cell] - state.boundary[cell]);
        }
        let (next, events) = law_step(state, velocity)?;
        Ok(Step {
            state: next,
            observations,
            drive,
            target,
            velocity,
            events,
        })
    }
    pub fn forward(&self, inputs: &[[f64; 5]], trace_mode: TraceMode) -> Result<Output, Error> {
        self.forward_from_state(&self.initial_state()?, inputs, trace_mode)
    }
    /// Runs the unchanged transport/reset/readout kernel from a validated law.
    /// Callers own the initial-law identity and its corresponding pullback.
    pub fn forward_from_state(
        &self,
        initial: &State,
        inputs: &[[f64; 5]],
        trace_mode: TraceMode,
    ) -> Result<Output, Error> {
        if inputs.is_empty() || inputs.len() > MAX_SEQUENCE_STEPS {
            return Err(Error::InvalidInput);
        }
        initial.validate()?;
        let mut state = initial.clone();
        let mut accumulated = [0.0; 4];
        let mut event_count = [0.0; CELLS];
        let mut trace = Vec::new();
        let mut maximum_mass_error = 0.0_f64;
        let mut minimum_probability = 1.0_f64;
        for input in inputs {
            let step = self.step(&state, *input)?;
            for (cell, count) in event_count.iter_mut().enumerate() {
                *count += step.events[cell];
                maximum_mass_error = maximum_mass_error.max((step.state.mass(cell) - 1.0).abs());
                for value in step.state.active[cell]
                    .iter()
                    .chain(step.state.age[cell].iter())
                {
                    minimum_probability = minimum_probability.min(*value)
                }
            }
            for (j, value) in accumulated.iter_mut().enumerate() {
                *value += 2.0 * (step.state.boundary[4 + j] - LOW) / SPAN - 1.0
            }
            state = step.state.clone();
            if trace_mode == TraceMode::Retain {
                trace.push(step)
            }
        }
        let mut features = [0.0; 8];
        for j in 0..4 {
            features[j] = accumulated[j] / inputs.len() as f64;
            features[j + 4] = 2.0 * (state.boundary[4 + j] - LOW) / SPAN - 1.0
        }
        let mut logits = [0.0; 10];
        for (out, value) in logits.iter_mut().enumerate() {
            *value = self.values[156 + out];
            for (feature, x) in features.iter().enumerate() {
                *value += *x * self.values[76 + feature * 10 + out]
            }
            if !value.is_finite() {
                return Err(Error::NumericalFailure);
            }
        }
        Ok(Output {
            state,
            features,
            logits,
            event_count,
            maximum_mass_error,
            minimum_probability,
            trace,
        })
    }
}

#[derive(Clone, Debug)]
pub struct State {
    pub boundary: [f64; CELLS],
    pub active: [[f64; ACTIVE]; CELLS],
    pub age: [[f64; AGE]; CELLS],
    pub escape: [f64; CELLS],
}
impl State {
    pub fn mass(&self, cell: usize) -> f64 {
        self.active[cell].iter().sum::<f64>()
            + self.age[cell].iter().sum::<f64>()
            + self.escape[cell]
    }
    pub fn validate(&self) -> Result<(), Error> {
        for cell in 0..CELLS {
            let b = self.boundary[cell];
            if !b.is_finite() || !(LOW - 2e-14..=HIGH + 2e-14).contains(&b) {
                return Err(Error::InvalidBoundary);
            }
            if self.active[cell]
                .iter()
                .chain(self.age[cell].iter())
                .chain(std::iter::once(&self.escape[cell]))
                .any(|x| !x.is_finite() || *x < -2e-14)
                || (self.mass(cell) - 1.0).abs() > 1e-9
            {
                return Err(Error::InvalidState);
            }
        }
        Ok(())
    }
}
#[derive(Clone, Debug)]
pub struct Step {
    pub state: State,
    pub observations: [[f64; 2]; CELLS],
    pub drive: [f64; CELLS],
    pub target: [f64; CELLS],
    pub velocity: [f64; CELLS],
    pub events: [f64; CELLS],
}
#[derive(Clone, Debug)]
pub struct Output {
    pub state: State,
    pub features: [f64; 8],
    pub logits: [f64; 10],
    pub event_count: [f64; CELLS],
    pub maximum_mass_error: f64,
    pub minimum_probability: f64,
    pub trace: Vec<Step>,
}

/// Cardinal cubic B3 deposition, normalized only for floating point partition.
pub fn deposit(boundary: f64) -> Result<[f64; ACTIVE], Error> {
    let gap = RESET - boundary;
    if !boundary.is_finite() || gap <= 2.0 * SPACING || gap >= LENGTH - 2.0 * SPACING {
        return Err(Error::InvalidBoundary);
    }
    let coordinate = gap / SPACING - 0.5;
    let base = coordinate.floor() as isize;
    let t = coordinate - base as f64;
    let weights = [
        (1.0 - t).powi(3) / 6.0,
        (3.0 * t.powi(3) - 6.0 * t.powi(2) + 4.0) / 6.0,
        (-3.0 * t.powi(3) + 3.0 * t.powi(2) + 3.0 * t + 1.0) / 6.0,
        t.powi(3) / 6.0,
    ];
    let mut out = [0.0; ACTIVE];
    for (j, w) in weights.iter().enumerate() {
        let index = base - 1 + j as isize;
        if index < 0 || index >= ACTIVE as isize {
            return Err(Error::InvalidBoundary);
        }
        out[index as usize] = *w
    }
    let total = out.iter().sum::<f64>();
    for x in &mut out {
        *x /= total
    }
    Ok(out)
}

pub fn phase_observations(state: &State, cell: usize) -> Result<[f64; 2], Error> {
    phase_observations_with_fields(state, cell, &PhaseFields::new())
}
fn phase_observations_with_fields(
    state: &State,
    cell: usize,
    fields: &PhaseFields,
) -> Result<[f64; 2], Error> {
    if cell >= CELLS {
        return Err(Error::InvalidState);
    }
    let k = fields.k;
    let b = state.boundary[cell];
    let gap = RESET - b;
    let hit = (-k * gap).exp();
    let psi_reset = hit * (2.0 - hit);
    let amplitude = fields.missing / (1.0 - fields.delta * psi_reset);
    let intervention = Q / R * (b + SIGMA * SIGMA * k / (2.0 * R));
    let reset_value = intervention + Q / (R * k) * (k * gap + (-k * gap).exp_m1());
    let call_scale = fields.call_scale;
    let mut call = 0.0;
    let mut risk_active = 0.0;
    for j in 0..ACTIVE {
        call += state.active[cell][j] * fields.call[j];
        risk_active += state.active[cell][j] * fields.psi[j]
    }
    let mut risk = amplitude * risk_active;
    for j in 0..AGE {
        let wait = fields.waiting[j];
        call += state.age[cell][j] * (wait * reset_value - intervention) / call_scale;
        risk += state.age[cell][j] * wait * (amplitude * psi_reset)
    }
    if !call.is_finite() || !risk.is_finite() {
        return Err(Error::NumericalFailure);
    }
    Ok([call, risk])
}

/// Explicit Euler on active drift-diffusion and the exact remaining-age queue.
/// The reset release is deposited in the NEW boundary frame; top loss is kept
/// in a separate escape ledger. There is no scalar hazard collapse or exp(dt Q).
pub fn law_step(state: &State, velocity: [f64; CELLS]) -> Result<(State, [f64; CELLS]), Error> {
    state.validate()?;
    let mut next = State {
        boundary: [0.0; CELLS],
        active: [[0.0; ACTIVE]; CELLS],
        age: [[0.0; AGE]; CELLS],
        escape: state.escape,
    };
    let mut events = [0.0; CELLS];
    let diffusion = 0.5 * SIGMA * SIGMA;
    let kill = 2.0 * diffusion / (SPACING * SPACING);
    for cell in 0..CELLS {
        let v = velocity[cell];
        if !v.is_finite() || v.abs() > RELAXATION * SPAN + 2e-14 {
            return Err(Error::InvalidVelocity);
        }
        let b_new = state.boundary[cell] + DT * v;
        if !(LOW - 2e-14..=HIGH + 2e-14).contains(&b_new) {
            return Err(Error::InvalidBoundary);
        }
        next.boundary[cell] = b_new;
        let relative = MU - v;
        let right = diffusion / (SPACING * SPACING) + relative / (2.0 * SPACING);
        let left = diffusion / (SPACING * SPACING) - relative / (2.0 * SPACING);
        if left < 0.0 || right < 0.0 {
            return Err(Error::NumericalFailure);
        }
        for j in 0..ACTIVE {
            let mass = state.active[cell][j];
            let outgoing =
                (if j < ACTIVE - 1 { right } else { kill }) + (if j > 0 { left } else { kill });
            let stay = 1.0 - DT * outgoing;
            if stay < 0.0 {
                return Err(Error::NumericalFailure);
            }
            next.active[cell][j] += mass * stay;
            if j < ACTIVE - 1 {
                next.active[cell][j + 1] += DT * right * mass
            } else {
                next.escape[cell] += DT * kill * mass
            }
            if j > 0 {
                next.active[cell][j - 1] += DT * left * mass
            } else {
                events[cell] = DT * kill * mass;
                next.age[cell][AGE - 1] = events[cell]
            }
        }
        let weights = deposit(b_new)?;
        for (j, weight) in weights.iter().enumerate() {
            next.active[cell][j] += state.age[cell][0] * weight
        }
        next.age[cell][..AGE - 1].copy_from_slice(&state.age[cell][1..]);
    }
    next.validate()?;
    Ok((next, events))
}
