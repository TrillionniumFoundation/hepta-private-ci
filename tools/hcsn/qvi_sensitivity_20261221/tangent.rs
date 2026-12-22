//! Forward sensitivities of the existing HCSNQ001 discrete probability law.
//! The primal trajectory is evaluated by the original, unchanged Rust module.
use crate::hcsn_qvi::{
    self as qvi, ACTIVE, AGE, CELLS, DT, Error, LENGTH, LOW, Model, Output, PARAMETERS, Q, R,
    RELAXATION, RESET, SIGMA, SPACING, SPAN, State, TAU, TraceMode,
};

#[derive(Clone, Debug)]
pub struct StateTangent {
    pub boundary: [f64; CELLS],
    pub active: [[f64; ACTIVE]; CELLS],
    pub age: [[f64; AGE]; CELLS],
    pub escape: [f64; CELLS],
}
impl StateTangent {
    pub fn zero() -> Self {
        Self {
            boundary: [0.0; CELLS],
            active: [[0.0; ACTIVE]; CELLS],
            age: [[0.0; AGE]; CELLS],
            escape: [0.0; CELLS],
        }
    }
    pub fn mass(&self, cell: usize) -> f64 {
        self.active[cell].iter().sum::<f64>()
            + self.age[cell].iter().sum::<f64>()
            + self.escape[cell]
    }
    fn finite(&self) -> bool {
        self.boundary
            .iter()
            .chain(self.active.iter().flatten())
            .chain(self.age.iter().flatten())
            .chain(self.escape.iter())
            .all(|x| x.is_finite())
    }
}

#[derive(Clone, Debug)]
pub struct DirectionalOutput {
    pub state: StateTangent,
    pub features: [f64; 8],
    pub logits: [f64; 10],
    pub event_count: [f64; CELLS],
    pub maximum_mass_tangent: f64,
}

pub fn sigmoid(x: f64) -> f64 {
    let e = (-x.abs()).exp();
    if x >= 0.0 {
        1.0 / (1.0 + e)
    } else {
        e / (1.0 + e)
    }
}
pub fn sigmoid_derivative(x: f64) -> f64 {
    let e = (-x.abs()).exp();
    e / (1.0 + e).powi(2)
}
fn softplus(x: f64) -> f64 {
    x.max(0.0) + (-x.abs()).exp().ln_1p()
}

/// Includes differentiation of the stored normalization, including at B3 knots.
pub fn deposit_derivative(boundary: f64) -> Result<[f64; ACTIVE], Error> {
    qvi::deposit(boundary)?;
    let coordinate = (RESET - boundary) / SPACING - 0.5;
    let base = coordinate.floor() as isize;
    let t = coordinate - base as f64;
    let w = [
        (1.0 - t).powi(3) / 6.0,
        (3.0 * t.powi(3) - 6.0 * t * t + 4.0) / 6.0,
        (-3.0 * t.powi(3) + 3.0 * t * t + 3.0 * t + 1.0) / 6.0,
        t.powi(3) / 6.0,
    ];
    let dw = [
        -(1.0 - t).powi(2) / 2.0,
        1.5 * t * t - 2.0 * t,
        -1.5 * t * t + t + 0.5,
        t * t / 2.0,
    ]
    .map(|v| -v / SPACING);
    let total = w.iter().sum::<f64>();
    let dtotal = dw.iter().sum::<f64>();
    let mut out = [0.0; ACTIVE];
    for j in 0..4 {
        out[(base - 1 + j as isize) as usize] = (dw[j] * total - w[j] * dtotal) / (total * total);
    }
    Ok(out)
}

pub struct Fields {
    pub k: f64,
    pub scale: f64,
    pub call: [f64; ACTIVE],
    pub psi: [f64; ACTIVE],
    pub waiting: [f64; AGE],
    pub delta: f64,
    pub missing: f64,
}
impl Fields {
    pub fn new() -> Self {
        let k = ((qvi::MU * qvi::MU + 2.0 * R * SIGMA * SIGMA).sqrt() + qvi::MU) / (SIGMA * SIGMA);
        let scale = Q / (R * k) * (k * LENGTH + (-k * LENGTH).exp_m1());
        Self {
            k,
            scale,
            call: std::array::from_fn(|j| {
                let y = (j as f64 + 0.5) * SPACING;
                Q / (R * k) * (k * y + (-k * y).exp_m1()) / scale
            }),
            psi: std::array::from_fn(|j| {
                let e = (-k * (j as f64 + 0.5) * SPACING).exp();
                e * (2.0 - e)
            }),
            waiting: std::array::from_fn(|j| (-R * (j as f64 + 0.5) * DT).exp()),
            delta: (-R * TAU).exp(),
            missing: -(-R * TAU).exp_m1(),
        }
    }
    /// Derivative with respect to boundary; active and age masses stay fixed.
    pub fn observation_boundary(&self, state: &State, cell: usize) -> [f64; 2] {
        let gap = RESET - state.boundary[cell];
        let hit = (-self.k * gap).exp();
        let psi = hit * (2.0 - hit);
        let dpsi = 2.0 * self.k * hit * (1.0 - hit);
        let denominator = 1.0 - self.delta * psi;
        let amplitude = self.missing / denominator;
        let da = amplitude * self.delta * dpsi / denominator;
        let mut dc = 0.0;
        let mut dr = 0.0;
        for j in 0..ACTIVE {
            dr += state.active[cell][j] * da * self.psi[j];
        }
        for j in 0..AGE {
            dc += state.age[cell][j] * (self.waiting[j] * Q / R * hit - Q / R) / self.scale;
            dr += state.age[cell][j] * self.waiting[j] * (da * psi + amplitude * dpsi);
        }
        [dc, dr]
    }
    pub fn observation_tangent(
        &self,
        state: &State,
        tangent: &StateTangent,
        cell: usize,
    ) -> [f64; 2] {
        let gap = RESET - state.boundary[cell];
        let hit = (-self.k * gap).exp();
        let psi = hit * (2.0 - hit);
        let amplitude = self.missing / (1.0 - self.delta * psi);
        let intervention = Q / R * (state.boundary[cell] + SIGMA * SIGMA * self.k / (2.0 * R));
        let reset = intervention + Q / (R * self.k) * (self.k * gap + (-self.k * gap).exp_m1());
        let mut out = self
            .observation_boundary(state, cell)
            .map(|x| x * tangent.boundary[cell]);
        for j in 0..ACTIVE {
            out[0] += tangent.active[cell][j] * self.call[j];
            out[1] += tangent.active[cell][j] * amplitude * self.psi[j];
        }
        for j in 0..AGE {
            out[0] += tangent.age[cell][j] * (self.waiting[j] * reset - intervention) / self.scale;
            out[1] += tangent.age[cell][j] * self.waiting[j] * amplitude * psi;
        }
        out
    }
}

/// Stores one original primal trajectory; repeated directions reuse it.
pub struct Linearization<'a> {
    pub model: &'a Model,
    pub inputs: &'a [[f64; 5]],
    pub initial: State,
    pub primal: Output,
    pub fields: Fields,
}
impl<'a> Linearization<'a> {
    pub fn new(model: &'a Model, inputs: &'a [[f64; 5]]) -> Result<Self, Error> {
        Ok(Self {
            model,
            inputs,
            initial: model.initial_state()?,
            primal: model.forward(inputs, TraceMode::Retain)?,
            fields: Fields::new(),
        })
    }
    pub fn jvp(
        &self,
        direction: &[f64; PARAMETERS],
        input_direction: &[[f64; 5]],
    ) -> Result<DirectionalOutput, Error> {
        if input_direction.len() != self.inputs.len()
            || direction
                .iter()
                .chain(input_direction.iter().flatten())
                .any(|x| !x.is_finite())
        {
            return Err(Error::InvalidInput);
        }
        let values = self.model.parameters();
        let mut tangent = StateTangent::zero();
        for cell in 0..CELLS {
            tangent.boundary[cell] =
                SPAN * sigmoid_derivative(values[68 + cell]) * direction[68 + cell];
            tangent.active[cell] = deposit_derivative(self.initial.boundary[cell])?
                .map(|x| x * tangent.boundary[cell]);
        }
        let mut features = [0.0; 8];
        let mut event_count = [0.0; CELLS];
        let mut max_mass = 0.0_f64;
        for (time, step) in self.primal.trace.iter().enumerate() {
            let state = if time == 0 {
                &self.initial
            } else {
                &self.primal.trace[time - 1].state
            };
            let normalized = state.boundary.map(|b| 2.0 * (b - LOW) / SPAN - 1.0);
            let dn = tangent.boundary.map(|b| 2.0 * b / SPAN);
            let mut dv = [0.0; CELLS];
            for cell in 0..CELLS {
                let observations = step.observations[cell];
                let d_obs = self.fields.observation_tangent(state, &tangent, cell);
                let mut dd = direction[20 + cell];
                if cell < 4 {
                    for j in 0..5 {
                        dd += direction[5 * cell + j] * self.inputs[time][j]
                            + values[5 * cell + j] * input_direction[time][j];
                    }
                }
                for channel in 0..2 {
                    let p = 28 + 2 * cell + channel;
                    let sign = if channel == 0 { -1.0 } else { 1.0 };
                    dd += sign
                        * (sigmoid(values[p]) * direction[p] * observations[channel]
                            + softplus(values[p]) * d_obs[channel]);
                }
                dd += direction[44 + cell] * normalized[cell] + values[44 + cell] * dn[cell];
                if cell >= 4 {
                    for lower in 0..4 {
                        let p = 52 + 4 * (cell - 4) + lower;
                        dd += direction[p] * normalized[lower] + values[p] * dn[lower];
                    }
                }
                dv[cell] = RELAXATION
                    * (SPAN * sigmoid_derivative(step.drive[cell]) * dd - tangent.boundary[cell]);
            }
            let mut next = StateTangent::zero();
            next.escape = tangent.escape;
            let diffusion = 0.5 * SIGMA * SIGMA;
            let kill = 2.0 * diffusion / (SPACING * SPACING);
            for cell in 0..CELLS {
                next.boundary[cell] = tangent.boundary[cell] + DT * dv[cell];
                let relative = qvi::MU - step.velocity[cell];
                let right = diffusion / (SPACING * SPACING) + relative / (2.0 * SPACING);
                let left = diffusion / (SPACING * SPACING) - relative / (2.0 * SPACING);
                let dr = -dv[cell] / (2.0 * SPACING);
                let dl = -dr;
                for j in 0..ACTIVE {
                    let mass = state.active[cell][j];
                    let dm = tangent.active[cell][j];
                    let outgoing = (if j < ACTIVE - 1 { right } else { kill })
                        + (if j > 0 { left } else { kill });
                    let dout =
                        (if j < ACTIVE - 1 { dr } else { 0.0 }) + (if j > 0 { dl } else { 0.0 });
                    next.active[cell][j] += dm * (1.0 - DT * outgoing) - mass * DT * dout;
                    if j < ACTIVE - 1 {
                        next.active[cell][j + 1] += DT * (dr * mass + right * dm);
                    } else {
                        next.escape[cell] += DT * kill * dm;
                    }
                    if j > 0 {
                        next.active[cell][j - 1] += DT * (dl * mass + left * dm);
                    } else {
                        let de = DT * kill * dm;
                        next.age[cell][AGE - 1] = de;
                        event_count[cell] += de;
                    }
                }
                let deposit = qvi::deposit(step.state.boundary[cell])?;
                let ddeposit = deposit_derivative(step.state.boundary[cell])?;
                for j in 0..ACTIVE {
                    next.active[cell][j] += tangent.age[cell][0] * deposit[j]
                        + state.age[cell][0] * ddeposit[j] * next.boundary[cell];
                }
                next.age[cell][..AGE - 1].copy_from_slice(&tangent.age[cell][1..]);
                max_mass = max_mass.max(next.mass(cell).abs());
            }
            if !next.finite() {
                return Err(Error::NumericalFailure);
            }
            for j in 0..4 {
                features[j] += 2.0 * next.boundary[4 + j] / SPAN;
            }
            tangent = next;
        }
        for j in 0..4 {
            features[j] /= self.inputs.len() as f64;
            features[j + 4] = 2.0 * tangent.boundary[4 + j] / SPAN;
        }
        let mut logits = [0.0; 10];
        for out in 0..10 {
            logits[out] = direction[156 + out];
            for j in 0..8 {
                let p = 76 + j * 10 + out;
                logits[out] += features[j] * values[p] + self.primal.features[j] * direction[p];
            }
        }
        if logits
            .iter()
            .chain(features.iter())
            .chain(event_count.iter())
            .any(|x| !x.is_finite())
        {
            return Err(Error::NumericalFailure);
        }
        Ok(DirectionalOutput {
            state: tangent,
            features,
            logits,
            event_count,
            maximum_mass_tangent: max_mass,
        })
    }
}
