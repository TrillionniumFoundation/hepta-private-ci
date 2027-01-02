//! Discrete threshold-matrix Cell; this is not a continuous renewal kernel.
//! Only bounded numeric weights enter the consumer. Program text and effect
//! authority remain outside this module and the existing typed owner.

use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use serde::Deserialize;

use crate::CellCheckpointV1;
use crate::CellExecutionError;
use crate::CellKernelFrontierV1;
use crate::CellKernelSignalV1;
use crate::CellKernelTickV1;
use crate::CellKernelV1;
use crate::NeuronRuntimeConfigV1;
use crate::cell_kernel::sealed;

const Q: i64 = 1 << 24;
const MAX_NUMERIC_BYTES: usize = 128 * 1024;

#[derive(Clone, Debug, Deserialize, Eq, PartialEq)]
#[serde(deny_unknown_fields)]
struct NumericProgram {
    schema: String,
    state_width: usize,
    event_width: usize,
    output_width: usize,
    rule_count: usize,
    initial_state: Vec<u8>,
    guard_weights: Vec<i8>,
    guard_bias: Vec<i16>,
    update_weights: Vec<i8>,
    output_weights: Vec<u8>,
}

/// Source-bound integer matrices with immutable first-matching-row priority.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ProgramCellConfigV1 {
    model_digest: Digest32,
    normalization_digest: Digest32,
    generation: Generation,
    numeric: NumericProgram,
}

impl ProgramCellConfigV1 {
    /// Parse numeric JSON only. The model identity is the exact received bytes,
    /// including whitespace; neither that digest nor the parameters grant trust.
    pub fn parse_numeric(
        bytes: &[u8],
        normalization_digest: Digest32,
        generation: Generation,
    ) -> Result<Self, CellExecutionError> {
        if bytes.is_empty() || bytes.len() > MAX_NUMERIC_BYTES || normalization_digest.is_zero() {
            return Err(CellExecutionError::InvalidDefinition);
        }
        let p: NumericProgram =
            serde_json::from_slice(bytes).map_err(|_| CellExecutionError::InvalidDefinition)?;
        let (n, e, r, o) = (p.state_width, p.event_width, p.rule_count, p.output_width);
        if p.schema != "hepta.program-cell.numeric.v1"
            || !(1..=32).contains(&n)
            || !(1..=16).contains(&e)
            || !(1..=128).contains(&r)
            || !(1..=32).contains(&o)
        {
            return Err(CellExecutionError::InvalidDefinition);
        }
        if p.initial_state.len() != n
            || p.initial_state.iter().any(|&v| v > 1)
            || p.guard_weights.len() != r * (n + e)
            || p.guard_bias.len() != r
            || p.update_weights.len() != n * r
            || p.output_weights.len() != o * r
            || p.update_weights.iter().any(|v| !(-1..=1).contains(v))
            || p.output_weights.iter().any(|&v| v > 1)
        {
            return Err(CellExecutionError::InvalidDefinition);
        }
        for (row, &bias) in p.guard_weights.chunks_exact(n + e).zip(&p.guard_bias) {
            if row[..n].iter().any(|v| !(-1..=1).contains(v))
                || row[n..].iter().any(|&v| v != 0 && v != 1)
                || row[n..].iter().filter(|&&v| v == 1).count() != 1
                || bias != -(row[..n].iter().filter(|&&v| v == 1).count() as i16)
            {
                return Err(CellExecutionError::InvalidDefinition);
            }
        }
        Ok(Self {
            model_digest: Digest32::of_bytes(bytes),
            normalization_digest,
            generation,
            numeric: p,
        })
    }

    pub fn model_digest(&self) -> Digest32 {
        self.model_digest
    }

    pub fn normalization_digest(&self) -> Digest32 {
        self.normalization_digest
    }

    pub fn generation(&self) -> Generation {
        self.generation
    }

    /// Existing runtime drive/prediction and signal width, including zero padding.
    pub fn width(&self) -> usize {
        self.numeric
            .event_width
            .max(self.numeric.state_width + self.numeric.output_width)
    }

    pub fn digest(&self) -> Digest32 {
        let mut bytes = b"hepta.cell.program.config.v1".to_vec();
        bytes.extend_from_slice(self.model_digest.as_array());
        bytes.extend_from_slice(self.normalization_digest.as_array());
        bytes.extend_from_slice(&self.generation.get().to_be_bytes());
        Digest32::of_bytes(&bytes)
    }
}

/// Complete discrete state and original replay frontier; no host state injection.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ProgramCellCheckpointV1 {
    config: Digest32,
    scope: Digest32,
    objective: Digest32,
    body: Digest32,
    predecessor: Digest32,
    input: Digest32,
    sequence: u64,
    monotonic_micros: u64,
    state: Vec<u8>,
    digest: Digest32,
}

impl ProgramCellCheckpointV1 {
    pub fn state_bits(&self) -> &[u8] {
        &self.state
    }

    pub fn monotonic_micros(&self) -> u64 {
        self.monotonic_micros
    }

    fn calculate_digest(&self) -> Digest32 {
        let mut bytes = b"hepta.cell.program.checkpoint.v1".to_vec();
        for digest in [
            self.config,
            self.scope,
            self.objective,
            self.body,
            self.predecessor,
            self.input,
        ] {
            bytes.extend_from_slice(digest.as_array());
        }
        for value in [
            self.sequence,
            self.monotonic_micros,
            self.state.len() as u64,
        ] {
            bytes.extend_from_slice(&value.to_be_bytes());
        }
        bytes.extend_from_slice(&self.state);
        Digest32::of_bytes(&bytes)
    }
}

impl sealed::Checkpoint for ProgramCellCheckpointV1 {}

impl CellCheckpointV1 for ProgramCellCheckpointV1 {
    fn digest(&self) -> Digest32 {
        self.digest
    }
    fn sequence(&self) -> u64 {
        self.sequence
    }
    fn bounded_encoded_bytes(&self) -> usize {
        7 * 32 + 3 * 8 + self.state.len()
    }
}

impl sealed::Kernel for ProgramCellConfigV1 {}

impl CellKernelV1 for ProgramCellConfigV1 {
    type Checkpoint = ProgramCellCheckpointV1;

    fn validate_runtime(&self, runtime: &NeuronRuntimeConfigV1) -> Result<(), CellExecutionError> {
        if runtime.input_feature_dimension != self.numeric.event_width {
            return Err(CellExecutionError::InvalidDefinition);
        }
        runtime
            .validate_kernel_binding(
                self.generation,
                self.model_digest,
                self.normalization_digest,
                Ok(self.digest()),
                self.width(),
            )
            .map_err(|_| CellExecutionError::InvalidDefinition)
    }

    fn validate_frontier(
        &self,
        frontier: &CellKernelFrontierV1,
        previous: Option<&ProgramCellCheckpointV1>,
    ) -> Result<(), CellExecutionError> {
        if frontier.scope.is_zero()
            || frontier.objective.is_zero()
            || frontier.body.is_zero()
            || frontier.monotonic_micros == 0
        {
            return Err(CellExecutionError::StateTransitionRejected);
        }
        if let Some(prior) = previous {
            if prior.config != self.digest()
                || prior.scope != frontier.scope
                || prior.objective != frontier.objective
                || prior.body != frontier.body
                || prior.sequence.checked_add(/*rhs*/ 1) != Some(frontier.sequence)
                || frontier.monotonic_micros <= prior.monotonic_micros
                || prior.state.len() != self.numeric.state_width
                || prior.state.iter().any(|&v| v > 1)
                || prior.calculate_digest() != prior.digest
            {
                return Err(CellExecutionError::StateTransitionRejected);
            }
        } else if frontier.sequence != 1 {
            return Err(CellExecutionError::StateTransitionRejected);
        }
        Ok(())
    }

    fn step(
        &self,
        input: &CellKernelTickV1,
        previous: Option<&ProgramCellCheckpointV1>,
    ) -> Result<(ProgramCellCheckpointV1, CellKernelSignalV1), CellExecutionError> {
        self.validate_frontier(
            &CellKernelFrontierV1 {
                scope: input.scope_digest,
                objective: input.objective_digest,
                body: input.body_digest,
                sequence: input.sequence,
                monotonic_micros: input.monotonic_micros,
            },
            previous,
        )?;
        let p = &self.numeric;
        let width = self.width();
        if input.ndu_digest.is_zero()
            || input.input_digest.is_zero()
            || input.drive_q24.len() != width
            || input.prediction_q24.len() != width
            || input.prediction_q24.iter().any(|&v| v != 0)
            || input.drive_q24[p.event_width..].iter().any(|&v| v != 0)
            || input.drive_q24[..p.event_width]
                .iter()
                .any(|&v| v != 0 && v != Q)
            || input.drive_q24[..p.event_width]
                .iter()
                .filter(|&&v| v == Q)
                .count()
                != 1
        {
            return Err(CellExecutionError::StateTransitionRejected);
        }
        let old = previous.map_or(
            p.initial_state.as_slice(),
            ProgramCellCheckpointV1::state_bits,
        );
        let x: Vec<i64> = old
            .iter()
            .map(|&v| i64::from(v))
            .chain(input.drive_q24[..p.event_width].iter().map(|v| v / Q))
            .collect();
        let mut earlier = 0_i64;
        let active: Vec<i64> = p
            .guard_weights
            .chunks_exact(x.len())
            .zip(&p.guard_bias)
            .map(|(row, &bias)| {
                let score = row
                    .iter()
                    .zip(&x)
                    .map(|(&w, &v)| i64::from(w) * v)
                    .sum::<i64>()
                    + i64::from(bias);
                let gate = i64::from(score >= 1);
                let selected = i64::from(gate - earlier >= 1);
                earlier += gate;
                selected
            })
            .collect();
        let state: Vec<u8> = old
            .iter()
            .enumerate()
            .map(|(j, &s)| {
                let delta = (0..p.rule_count)
                    .map(|r| i64::from(p.update_weights[j * p.rule_count + r]) * active[r])
                    .sum::<i64>();
                u8::from(i64::from(s) + delta >= 1)
            })
            .collect();
        let mut activation: Vec<i64> = state.iter().map(|&v| i64::from(v) * Q).collect();
        activation.extend((0..p.output_width).map(|j| {
            let sum = (0..p.rule_count)
                .map(|r| i64::from(p.output_weights[j * p.rule_count + r]) * active[r])
                .sum::<i64>();
            i64::from(sum >= 1) * Q
        }));
        activation.resize(width, /*value*/ 0);
        let mut binding = input.ndu_digest.as_array().to_vec();
        binding.extend_from_slice(input.input_digest.as_array());
        for value in input.drive_q24.iter().chain(&input.prediction_q24) {
            binding.extend_from_slice(&value.to_be_bytes());
        }
        let mut checkpoint = ProgramCellCheckpointV1 {
            config: self.digest(),
            scope: input.scope_digest,
            objective: input.objective_digest,
            body: input.body_digest,
            predecessor: previous.map_or(Digest32::ZERO, CellCheckpointV1::digest),
            input: Digest32::of_bytes(&binding),
            sequence: input.sequence,
            monotonic_micros: input.monotonic_micros,
            state,
            digest: Digest32::ZERO,
        };
        checkpoint.digest = checkpoint.calculate_digest();
        let signal = CellKernelSignalV1 {
            active_fraction_ppm: (activation.iter().filter(|&&v| v > 0).count() * 1_000_000 / width)
                as u32,
            // Residual to the required zero prediction, not a measured task error.
            prediction_error_q24: activation.iter().sum::<i64>() / width as i64,
            activation_q24: activation,
            projection_count: 0,
        };
        Ok((checkpoint, signal))
    }
}

#[path = "program_cell_clone.rs"]
mod clone;

#[cfg(test)]
#[path = "program_cell_tests.rs"]
mod tests;
