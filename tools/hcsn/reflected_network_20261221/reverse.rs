//! Single-sweep reverse sensitivities of the coupled reflected network.
//! This module never calls old Model::forward, old phase fields, JVPs, or FD.
#![forbid(unsafe_code)]

#[path = "reverse_law.rs"]
pub(crate) mod reverse_law;
#[path = "reverse_phase.rs"]
pub(crate) mod reverse_phase;

use crate::hcsn_qvi::State;
use crate::hcsn_qvi::ACTIVE;
use crate::hcsn_qvi::AGE;
use crate::hcsn_qvi::CELLS;
use crate::hcsn_qvi::LOW;
use crate::hcsn_qvi::PARAMETERS;
use crate::hcsn_qvi::RELAXATION;
use crate::hcsn_qvi::SPAN;
use crate::network::sigmoid;
use crate::network::sigmoid_slope;
use crate::network::Error;
use crate::network::Forward;
use crate::network::Network;
use crate::network::TraceMode;
use reverse_law::deposit_derivative;
use reverse_law::law_pullback;
use reverse_law::StateCotangent;
use reverse_phase::phase_pullback;

#[derive(Clone, Debug)]
pub struct Gradients {
    pub parameters: [f64; PARAMETERS],
    pub inputs: Vec<[f64; 5]>,
    pub reverse_steps: usize,
}

/// Binds a retained primal to the same immutable network and inputs.
pub struct Linearization<'a> {
    network: &'a Network,
    inputs: &'a [[f64; 5]],
    initial: State,
    primal: Forward,
}
impl<'a> Linearization<'a> {
    pub fn new(network: &'a Network, inputs: &'a [[f64; 5]]) -> Result<Self, Error> {
        Ok(Self {
            network,
            inputs,
            initial: network.initial_state()?,
            primal: network.forward(inputs, TraceMode::Retain)?,
        })
    }

    pub fn primal(&self) -> &Forward {
        &self.primal
    }

    /// Pull logits back to all166 parameters and all T-by5 inputs in one sweep.
    /// Analytic field derivatives approximate the sealed near-zero polynomial
    /// branch to its truncation accuracy; this is not an exact C2 software claim.
    pub fn pullback(&self, logits_cotangent: &[f64; 10]) -> Result<Gradients, Error> {
        if self.inputs.is_empty()
            || self.primal.trace.len() != self.inputs.len()
            || logits_cotangent.iter().any(|value| !value.is_finite())
        {
            return Err(Error::InvalidInput);
        }
        let values = self.network.parameters();
        let mut output = Gradients {
            parameters: [0.0; PARAMETERS],
            inputs: vec![[0.0; 5]; self.inputs.len()],
            reverse_steps: 0,
        };
        let mut feature_bar = [0.0_f64; 8];
        for (out, bar) in logits_cotangent.iter().enumerate() {
            output.parameters[156 + out] += bar;
            for (feature, entry) in feature_bar.iter_mut().enumerate() {
                let parameter = 76 + feature * 10 + out;
                output.parameters[parameter] += self.primal.features[feature] * bar;
                *entry += values[parameter] * bar;
            }
        }
        let mut cotangent = StateCotangent::zero();
        for upper in 0..4 {
            cotangent.boundary[4 + upper] = 2.0 * feature_bar[4 + upper] / SPAN;
        }
        for time in (0..self.inputs.len()).rev() {
            let step = &self.primal.trace[time];
            let state = if time == 0 {
                &self.initial
            } else {
                &self.primal.trace[time - 1].state
            };
            for upper in 0..4 {
                cotangent.boundary[4 + upper] +=
                    2.0 * feature_bar[upper] / (SPAN * self.inputs.len() as f64);
            }
            let (mut previous, velocity_bar) =
                law_pullback(state, &step.state, &step.velocity, &cotangent)?;
            for cell in 0..CELLS {
                previous.boundary[cell] -= RELAXATION * velocity_bar[cell];
                let drive_bar =
                    RELAXATION * SPAN * sigmoid_slope(step.drive[cell]) * velocity_bar[cell];
                output.parameters[20 + cell] += drive_bar;
                if cell < 4 {
                    for column in 0..5 {
                        let parameter = 5 * cell + column;
                        output.parameters[parameter] += drive_bar * self.inputs[time][column];
                        output.inputs[time][column] += drive_bar * values[parameter];
                    }
                }
                let normalized = 2.0 * (state.boundary[cell] - LOW) / SPAN - 1.0;
                output.parameters[44 + cell] += drive_bar * normalized;
                previous.boundary[cell] += drive_bar * values[44 + cell] * 2.0 / SPAN;
                if cell >= 4 {
                    for lower in 0..4 {
                        let parameter = 52 + 4 * (cell - 4) + lower;
                        let normalized = 2.0 * (state.boundary[lower] - LOW) / SPAN - 1.0;
                        output.parameters[parameter] += drive_bar * normalized;
                        previous.boundary[lower] += drive_bar * values[parameter] * 2.0 / SPAN;
                    }
                }
                let mut observation_bar = [0.0_f64; 2];
                for (channel, entry) in observation_bar.iter_mut().enumerate() {
                    let parameter = 28 + 2 * cell + channel;
                    let signed_bar = if channel == 0 { -drive_bar } else { drive_bar };
                    output.parameters[parameter] +=
                        signed_bar * sigmoid(values[parameter]) * step.observations[cell][channel];
                    *entry = signed_bar * self.network.gains()[cell][channel];
                }
                let phase = phase_pullback(self.network.fields(), state, cell, observation_bar)?;
                previous.boundary[cell] += phase.boundary;
                for j in 0..ACTIVE {
                    previous.active[cell][j] += phase.active[j];
                }
                for j in 0..AGE {
                    previous.age[cell][j] += phase.age[j];
                }
            }
            if !previous.finite() {
                return Err(Error::NonfiniteComputation);
            }
            cotangent = previous;
            output.reverse_steps += 1;
        }
        for cell in 0..CELLS {
            let derivative = deposit_derivative(self.initial.boundary[cell])?;
            let mut boundary_bar = cotangent.boundary[cell];
            for (j, value) in derivative.iter().enumerate() {
                boundary_bar += cotangent.active[cell][j] * value;
            }
            output.parameters[68 + cell] += SPAN * sigmoid_slope(values[68 + cell]) * boundary_bar;
        }
        if output
            .parameters
            .iter()
            .chain(output.inputs.iter().flatten())
            .any(|value| !value.is_finite())
        {
            return Err(Error::NonfiniteComputation);
        }
        Ok(output)
    }
}
