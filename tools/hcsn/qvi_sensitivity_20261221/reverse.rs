//! Reverse sensitivities of the unchanged HCSNQ001 discrete probability law.
//!
//! One reverse sweep transposes every stored primal step. Its work is
//! O(T * CELLS * (ACTIVE + AGE)), without a sweep per parameter or input.
//! This differentiates the implemented finite-volume/FIFO scheme; it is not
//! a claim about the error of that scheme against a continuous-time PDE.
use crate::hcsn_qvi::{
    self as qvi, ACTIVE, AGE, CELLS, DT, Error, LOW, PARAMETERS, Q, R, RELAXATION, RESET, SIGMA,
    SPACING, SPAN,
};
use crate::tangent::{
    Linearization, StateTangent, deposit_derivative, sigmoid, sigmoid_derivative,
};

#[derive(Clone, Debug)]
pub struct ReverseOutput {
    pub parameters: [f64; PARAMETERS],
    pub inputs: Vec<[f64; 5]>,
}

impl Linearization<'_> {
    /// Pulls a logits cotangent back to all parameters and all input samples.
    ///
    /// The retained primal trace is reused. Auxiliary reverse state is fixed
    /// size, apart from the requested T-by-5 input-gradient output. The shared
    /// StateTangent storage below holds Euclidean cotangents, not JVPs.
    pub fn vjp(&self, logits_cotangent: &[f64; 10]) -> Result<ReverseOutput, Error> {
        if self.inputs.is_empty()
            || self.primal.trace.len() != self.inputs.len()
            || logits_cotangent.iter().any(|x| !x.is_finite())
        {
            return Err(Error::InvalidInput);
        }
        let values = self.model.parameters();
        let mut result = ReverseOutput {
            parameters: [0.0; PARAMETERS],
            inputs: vec![[0.0; 5]; self.inputs.len()],
        };
        let mut feature_bar = [0.0; 8];
        for (out, &bar) in logits_cotangent.iter().enumerate() {
            result.parameters[156 + out] += bar;
            for (j, feature) in feature_bar.iter_mut().enumerate() {
                let p = 76 + j * 10 + out;
                result.parameters[p] += self.primal.features[j] * bar;
                *feature += values[p] * bar;
            }
        }
        let mut cotangent = StateTangent::zero();
        for j in 0..4 {
            cotangent.boundary[4 + j] = 2.0 * feature_bar[j + 4] / SPAN;
        }
        let diffusion = 0.5 * SIGMA * SIGMA;
        let kill = 2.0 * diffusion / (SPACING * SPACING);
        for time in (0..self.inputs.len()).rev() {
            let step = &self.primal.trace[time];
            let state = if time == 0 {
                &self.initial
            } else {
                &self.primal.trace[time - 1].state
            };
            for j in 0..4 {
                cotangent.boundary[4 + j] +=
                    2.0 * feature_bar[j] / (SPAN * self.inputs.len() as f64);
            }
            let mut previous = StateTangent::zero();
            previous.escape = cotangent.escape;
            for cell in 0..CELLS {
                // Reset release lives in the NEW frame. Its boundary pullback
                // must reach both the old boundary and the boundary velocity.
                let weights = qvi::deposit(step.state.boundary[cell])?;
                let derivative = deposit_derivative(step.state.boundary[cell])?;
                let mut boundary_bar = cotangent.boundary[cell];
                for j in 0..ACTIVE {
                    previous.age[cell][0] += cotangent.active[cell][j] * weights[j];
                    boundary_bar += state.age[cell][0] * cotangent.active[cell][j] * derivative[j];
                }
                for j in 0..AGE - 1 {
                    previous.age[cell][j + 1] += cotangent.age[cell][j];
                }
                let mut velocity_bar = DT * boundary_bar;
                let relative = qvi::MU - step.velocity[cell];
                let right = diffusion / (SPACING * SPACING) + relative / (2.0 * SPACING);
                let left = diffusion / (SPACING * SPACING) - relative / (2.0 * SPACING);
                for j in 0..ACTIVE {
                    let mass = state.active[cell][j];
                    let bar = cotangent.active[cell][j];
                    let outgoing = (if j < ACTIVE - 1 { right } else { kill })
                        + (if j > 0 { left } else { kill });
                    previous.active[cell][j] += bar * (1.0 - DT * outgoing);
                    if j < ACTIVE - 1 {
                        previous.active[cell][j] += DT * right * cotangent.active[cell][j + 1];
                        velocity_bar -=
                            DT * mass * (cotangent.active[cell][j + 1] - bar) / (2.0 * SPACING);
                    } else {
                        previous.active[cell][j] += DT * kill * cotangent.escape[cell];
                    }
                    if j > 0 {
                        previous.active[cell][j] += DT * left * cotangent.active[cell][j - 1];
                        velocity_bar +=
                            DT * mass * (cotangent.active[cell][j - 1] - bar) / (2.0 * SPACING);
                    } else {
                        previous.active[cell][j] += DT * kill * cotangent.age[cell][AGE - 1];
                    }
                }
                previous.boundary[cell] += boundary_bar - RELAXATION * velocity_bar;
                let drive_bar =
                    RELAXATION * SPAN * sigmoid_derivative(step.drive[cell]) * velocity_bar;
                result.parameters[20 + cell] += drive_bar;
                if cell < 4 {
                    for j in 0..5 {
                        let p = 5 * cell + j;
                        result.parameters[p] += drive_bar * self.inputs[time][j];
                        result.inputs[time][j] += drive_bar * values[p];
                    }
                }
                let normalized = 2.0 * (state.boundary[cell] - LOW) / SPAN - 1.0;
                result.parameters[44 + cell] += drive_bar * normalized;
                previous.boundary[cell] += drive_bar * values[44 + cell] * 2.0 / SPAN;
                if cell >= 4 {
                    for lower in 0..4 {
                        let p = 52 + 4 * (cell - 4) + lower;
                        let normalized = 2.0 * (state.boundary[lower] - LOW) / SPAN - 1.0;
                        result.parameters[p] += drive_bar * normalized;
                        previous.boundary[lower] += drive_bar * values[p] * 2.0 / SPAN;
                    }
                }
                let mut observation_bar = [0.0; 2];
                for (channel, bar) in observation_bar.iter_mut().enumerate() {
                    let p = 28 + 2 * cell + channel;
                    let signed_drive = if channel == 0 { -drive_bar } else { drive_bar };
                    result.parameters[p] +=
                        signed_drive * sigmoid(values[p]) * step.observations[cell][channel];
                    let gain = values[p].max(0.0) + (-values[p].abs()).exp().ln_1p();
                    *bar = signed_drive * gain;
                }
                let field = &self.fields;
                let gap = RESET - state.boundary[cell];
                let hit = (-field.k * gap).exp();
                let psi_reset = hit * (2.0 - hit);
                let amplitude = field.missing / (1.0 - field.delta * psi_reset);
                let intervention =
                    Q / R * (state.boundary[cell] + SIGMA * SIGMA * field.k / (2.0 * R));
                let reset =
                    intervention + Q / (R * field.k) * (field.k * gap + (-field.k * gap).exp_m1());
                let boundary_derivative = field.observation_boundary(state, cell);
                previous.boundary[cell] += observation_bar[0] * boundary_derivative[0]
                    + observation_bar[1] * boundary_derivative[1];
                for j in 0..ACTIVE {
                    previous.active[cell][j] += observation_bar[0] * field.call[j]
                        + observation_bar[1] * amplitude * field.psi[j];
                }
                for j in 0..AGE {
                    previous.age[cell][j] += observation_bar[0]
                        * (field.waiting[j] * reset - intervention)
                        / field.scale
                        + observation_bar[1] * field.waiting[j] * amplitude * psi_reset;
                }
            }
            if previous
                .boundary
                .iter()
                .chain(previous.active.iter().flatten())
                .chain(previous.age.iter().flatten())
                .chain(previous.escape.iter())
                .any(|x| !x.is_finite())
            {
                return Err(Error::NumericalFailure);
            }
            cotangent = previous;
        }
        // Initial mass is deposited at the parameterized initial boundary.
        for cell in 0..CELLS {
            let derivative = deposit_derivative(self.initial.boundary[cell])?;
            let mut boundary_bar = cotangent.boundary[cell];
            for (j, value) in derivative.iter().enumerate() {
                boundary_bar += cotangent.active[cell][j] * value;
            }
            result.parameters[68 + cell] +=
                SPAN * sigmoid_derivative(values[68 + cell]) * boundary_bar;
        }
        if result
            .parameters
            .iter()
            .chain(result.inputs.iter().flatten())
            .any(|x| !x.is_finite())
        {
            return Err(Error::NumericalFailure);
        }
        Ok(result)
    }
}
