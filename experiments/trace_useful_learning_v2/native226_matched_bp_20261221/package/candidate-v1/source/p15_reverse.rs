//! Reverse of the actual immutable Native226 primal, restricted to 92 controls.
//! No supplied trace, target, or old166 gradient may construct this object.
#![forbid(unsafe_code)]
use super::{Coefficients, ControlStep, Error, Network226, Result, Work, GAIN_MIN};
use crate::hcsn_qvi::{State, ACTIVE, AGE, CELLS, MAX_SEQUENCE_STEPS, RELAXATION, SPAN};
use crate::network::{Forward, Network, sigmoid_slope};
use crate::reverse_law::{law_pullback, StateCotangent};
use crate::reverse_phase::phase_pullback;

#[derive(Clone, Debug)]
pub struct Gradient92 {
    pub coefficients: Coefficients,
    pub reverse_steps: usize,
    pub clip_endpoint_visits: usize,
}

/// Private fields bind every saved state to this exact borrowed model/input.
/// Reusing a pullback is permitted; changing model/trace is not exposed.
pub struct Linearization226<'a> {
    network: &'a Network226,
    inputs: &'a [[f64; 5]],
    initial: State,
    steps: Vec<ControlStep>,
    primal: Forward,
}
impl<'a> Linearization226<'a> {
    pub fn new(
        network: &'a Network226, inputs: &'a [[f64; 5]], work: &mut Work,
    ) -> Result<Self> {
        if inputs.is_empty() || inputs.len() > MAX_SEQUENCE_STEPS {
            return Err(Error::Invalid("invalid226 sequence before trace allocation"));
        }
        let mut initial = None;
        let mut steps = Vec::with_capacity(inputs.len());
        let primal = network.forward_observed(inputs, work, |tick, state, controlled| {
            match controlled {
                None if tick == 0 && initial.is_none() => initial = Some(state.clone()),
                Some(step) if tick == steps.len() + 1 => steps.push(step.clone()),
                _ => return Err(Error::Invalid("unexpected actual observer sequence")),
            }
            Ok(())
        })?;
        if steps.len() != inputs.len() {
            return Err(Error::Invalid("incomplete actual primal"));
        }
        Ok(Self {
            network, inputs,
            initial: initial.ok_or(Error::Invalid("missing actual initial state"))?,
            steps, primal,
        })
    }

    pub fn primal(&self) -> &Forward { &self.primal }
    pub fn initial(&self) -> &State { &self.initial }
    pub fn steps(&self) -> &[ControlStep] { &self.steps }

    /// Chosen clip derivative is 1 for the original flags==0 branch, including
    /// exactly +/-1. Those endpoints are NOT claimed two-sided differentiable.
    pub fn pullback92(&self, logits_bar: &[f64; 10]) -> Result<Gradient92> {
        if logits_bar.iter().any(|x| !x.is_finite())
            || self.inputs.is_empty() || self.steps.len() != self.inputs.len() {
            return Err(Error::Invalid("invalid actual226 pullback input"));
        }
        let values = self.network.parameters();
        let mut result = Gradient92 {
            coefficients: [[0.0; 23]; 4], reverse_steps: 0, clip_endpoint_visits: 0,
        };
        // The 90 readout parameters stay fixed, but their state derivative stays.
        let feature_bar: [f64; 8] = std::array::from_fn(|i|
            (0..10).map(|j| values[76 + 10*i + j] * logits_bar[j]).sum());
        let mut cotangent = StateCotangent::zero();
        for upper in 0..4 {
            cotangent.boundary[4 + upper] = 2.0 * feature_bar[4 + upper] / SPAN;
        }
        for time in (0..self.inputs.len()).rev() {
            let controlled = &self.steps[time];
            let step = &controlled.native;
            let old = if time == 0 { &self.initial }
                      else { &self.steps[time - 1].native.state };
            // Mean features observe POST-step state; final feature seed is above.
            for upper in 0..4 {
                cotangent.boundary[4 + upper] +=
                    2.0 * feature_bar[upper] / (SPAN * self.inputs.len() as f64);
            }
            let (mut previous, velocity_bar) =
                law_pullback(old, &step.state, &step.velocity, &cotangent)?;
            for cell in 0..CELLS {
                previous.boundary[cell] -= RELAXATION * velocity_bar[cell];
                let drive_bar = RELAXATION * SPAN * sigmoid_slope(step.drive[cell])
                              * velocity_bar[cell];
                // Existing linear self/lower terms remain unclipped.
                previous.boundary[cell] += drive_bar * values[44 + cell] * 2.0 / SPAN;
                if cell >= 4 {
                    let upper = cell - 4;
                    let row = &controlled.features[upper];
                    for column in 0..23 {
                        // Deliberately NOT gated on coefficient != 0:
                        // all 60 zero-initialized new coordinates can learn.
                        result.coefficients[upper][column] += drive_bar * row[column];
                    }
                    for lower in 0..4 {
                        previous.boundary[lower] += drive_bar
                            * values[52 + 4*upper + lower] * 2.0 / SPAN;
                    }
                    let flags = controlled.clip_flags[upper];
                    let clipped: [f64; 5] = std::array::from_fn(|i| match flags[i] {
                        -1 => -1.0, 1 => 1.0, _ => row[1+i],
                    });
                    let mut polynomial_bar = [0.0; 5];
                    let mut column = 0;
                    for i in 0..5 {
                        for j in i..5 {
                            let coefficient = values[166 + 15*upper + column];
                            if i == j {
                                polynomial_bar[i] += 2.0 * coefficient * clipped[i];
                            } else {
                                polynomial_bar[i] += coefficient * clipped[j];
                                polynomial_bar[j] += coefficient * clipped[i];
                            }
                            column += 1;
                        }
                    }
                    for i in 0..5 {
                        if row[1+i].abs() == 1.0 { result.clip_endpoint_visits += 1; }
                        if flags[i] == 0 {
                            let index = if i == 0 { cell } else { i - 1 };
                            previous.boundary[index] +=
                                drive_bar * polynomial_bar[i] * 2.0 / SPAN;
                        }
                    }
                }
                // Effective gains have no upper raw-softplus Jacobian.
                // The lower gains remain original/frozen, but their state chain
                // still propagates, as does the upper Call/Risk dependency.
                let observation_bar = [
                    -drive_bar * self.network.gains[cell][0],
                     drive_bar * self.network.gains[cell][1],
                ];
                let phase = phase_pullback(&self.network.fields, old, cell, observation_bar)?;
                previous.boundary[cell] += phase.boundary;
                for j in 0..ACTIVE { previous.active[cell][j] += phase.active[j]; }
                for j in 0..AGE { previous.age[cell][j] += phase.age[j]; }
            }
            if !previous.finite() { return Err(Error::Invalid("nonfinite state adjoint")); }
            cotangent = previous;
            result.reverse_steps += 1;
        }
        // Initial parameters and all other134 are fixed. No update is returned
        // for them. This does not cut any intermediate dynamic state chain.
        if result.coefficients.iter().flatten().any(|x| !x.is_finite()) {
            return Err(Error::Invalid("nonfinite92 gradient"));
        }
        Ok(result)
    }

    /// P15 CLIP flags only; NOT a signature of all law/phase/software branches.
    /// The qualification driver records additional actual numerical piece facts.
    pub fn branch_signature(&self) -> Vec<i8> {
        self.steps.iter().flat_map(|s| s.clip_flags.iter().flatten().copied()).collect()
    }
}

/// No full226 writable optimizer state escapes; only this explicit92 block.
pub fn projected_step92(
    original: &Network, current: &Network226, gradient: &Coefficients, rate: f64,
) -> Result<Network226> {
    if !rate.is_finite() || rate <= 0.0
        || gradient.iter().flatten().any(|x| !x.is_finite())
        || !current.frozen134_equal(original.parameters()) {
        return Err(Error::Invalid("invalid projected92 step"));
    }
    let mut next = current.coefficients();
    for upper in 0..4 {
        for column in 0..23 {
            let raw = next[upper][column] - rate * gradient[upper][column];
            if !raw.is_finite() { return Err(Error::Invalid("nonfinite optimizer proposal")); }
            next[upper][column] = if column == 6 || column == 7 {
                raw.max(GAIN_MIN)
            } else { raw };
        }
    }
    Network226::from_fixed_edit(original, &next)
}
