//! Two physical C4 generators with a complete, correlated sixteen-state belief.
//! The Rust P32 axis propagator is reused; no marginal-product approximation.

use serde::Deserialize;

use crate::CellExecutionError;
use crate::phase_belief_cell::propagate;

pub(super) const MAX_GAP: u64 = (1 << 53) - 1;
const FLOOR: f64 = 1.0 / ((1_u64 << 24) as f64);

#[derive(Clone, Debug, Deserialize, Eq, PartialEq)]
#[serde(deny_unknown_fields)]
pub(super) struct PhasePairNumeric {
    schema: String,
    pub(super) rate_bits: [u32; 2],
    // Channel F then C; each stores actual correct and wrong F32 probabilities.
    pub(super) correct_wrong_bits: [[u32; 2]; 2],
    pub(super) max_gap_micros: u64,
    pub(super) forecast_horizon_micros: u64,
}

impl PhasePairNumeric {
    pub(super) fn parse(bytes: &[u8]) -> Result<Self, CellExecutionError> {
        if bytes.is_empty() || bytes.len() > 8192 {
            return Err(CellExecutionError::InvalidDefinition);
        }
        let numeric: Self =
            serde_json::from_slice(bytes).map_err(|_| CellExecutionError::InvalidDefinition)?;
        let rates = numeric.rate_bits.map(f32::from_bits);
        if numeric.schema != "hepta.phase-pair.numeric.v1"
            || rates
                .iter()
                .any(|r| !r.is_finite() || !(1.0e-6..=1.0e6).contains(r))
            || rates[0] <= rates[1]
            || !(1..=MAX_GAP).contains(&numeric.max_gap_micros)
            || numeric.forecast_horizon_micros > MAX_GAP
        {
            return Err(CellExecutionError::InvalidDefinition);
        }
        for pair in numeric.correct_wrong_bits {
            let values = pair.map(|bits| f64::from(f32::from_bits(bits)));
            if values.iter().any(|v| !(FLOOR..=1.0 - FLOOR).contains(v))
                || values[0] + values[1] != 1.0
            {
                return Err(CellExecutionError::InvalidDefinition);
            }
        }
        Ok(numeric)
    }

    pub(super) fn propagate(
        &self,
        prior: [f64; 16],
        micros: u64,
    ) -> Result<[f64; 16], CellExecutionError> {
        if micros == 0 {
            return Ok(prior);
        }
        let mut transitions = [[[0.0; 4]; 4]; 2];
        for (axis, matrix) in transitions.iter_mut().enumerate() {
            let rate = f64::from(f32::from_bits(self.rate_bits[axis]));
            let weights = propagate([1.0, 0.0, 0.0, 0.0], rate, micros)?;
            for (origin, row) in matrix.iter_mut().enumerate() {
                for (destination, value) in row.iter_mut().enumerate() {
                    *value = weights[(destination + 4 - origin) % 4];
                }
            }
        }
        // Preserve row mass. Normalizing each p4 slice would discard correlation.
        let mut after_fast = [0.0; 16];
        for a in 0..4 {
            for j in 0..4 {
                for i in 0..4 {
                    after_fast[4 * a + j] += prior[4 * i + j] * transitions[0][i][a];
                }
            }
        }
        let mut after_slow = [0.0; 16];
        for a in 0..4 {
            for b in 0..4 {
                for j in 0..4 {
                    after_slow[4 * a + b] += after_fast[4 * a + j] * transitions[1][j][b];
                }
            }
        }
        normalize(after_slow).map(|(probabilities, _)| probabilities)
    }

    pub(super) fn observe(
        &self,
        prior: [f64; 16],
        observations: [i8; 2],
        micros: u64,
    ) -> Result<([f64; 16], f64), CellExecutionError> {
        if observations.iter().any(|v| !(-1..=1).contains(v)) {
            return Err(CellExecutionError::StateTransitionRejected);
        }
        let mut posterior = self.propagate(prior, micros)?;
        for (index, mass) in posterior.iter_mut().enumerate() {
            let fast_positive = index / 4 < 2;
            let same_sign = fast_positive == (index % 4 < 2);
            for (channel, &observation) in observations.iter().enumerate() {
                if observation != 0 {
                    let expected_positive = [fast_positive, same_sign][channel];
                    let incorrect = usize::from((observation > 0) != expected_positive);
                    *mass *= f64::from(f32::from_bits(self.correct_wrong_bits[channel][incorrect]));
                }
            }
        }
        normalize(posterior)
    }
}

fn normalize(mut probabilities: [f64; 16]) -> Result<([f64; 16], f64), CellExecutionError> {
    let evidence: f64 = probabilities.iter().sum();
    if !evidence.is_finite()
        || evidence <= 0.0
        || probabilities
            .iter()
            .any(|v| !v.is_finite() || v.is_sign_negative())
    {
        return Err(CellExecutionError::StateTransitionRejected);
    }
    for value in &mut probabilities {
        *value /= evidence;
    }
    if probabilities
        .iter()
        .any(|v| !v.is_finite() || !(0.0..=1.0).contains(v))
    {
        return Err(CellExecutionError::StateTransitionRejected);
    }
    Ok((probabilities, evidence))
}
