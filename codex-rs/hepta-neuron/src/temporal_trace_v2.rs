//! Versioned high-precision trace state for the shared Cell owner and replay journal.

use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;

use crate::CellCheckpointV1;
use crate::CellExecutionError;
use crate::CellKernelFrontierV1;
use crate::CellKernelSignalV1;
use crate::CellKernelTickV1;
use crate::CellKernelV1;
use crate::NeuronRuntimeConfigV1;
use crate::cell_kernel::sealed;

const H: i64 = 8 * (1 << 24);
const FRACTION_BITS: u32 = 37;
const F: i128 = 1_i128 << FRACTION_BITS;
const STATE_LIMIT: i128 = 1_i128 << 64;
const MAX_TAU_MICROS: u64 = 86_400_000_000;

/// Implicit-Euler trace with 37 extra fractional bits and toward-zero division.
/// With identical drives, clocks and initialization, dt >= 1 limits internal
/// roundoff against unquantized implicit Euler to (MAX_TAU_MICROS + 1)/2^37
/// Q24 LSBs. Q24 output projection adds less than one LSB: total < 1.629.
/// This is not a continuous-time error bound or a strict-contraction claim.
/// V1 checkpoints are never converted or accepted as V2 history.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct TemporalTraceConfigV2 {
    pub model_digest: Digest32,
    pub normalization_digest: Digest32,
    pub generation: Generation,
    pub width: usize,
    pub time_constant_micros: u64,
}

impl TemporalTraceConfigV2 {
    pub fn digest(&self) -> Result<Digest32, CellExecutionError> {
        if self.model_digest.is_zero()
            || self.normalization_digest.is_zero()
            || !(1..=256).contains(&self.width)
            || !(1..=MAX_TAU_MICROS).contains(&self.time_constant_micros)
        {
            return Err(CellExecutionError::InvalidDefinition);
        }
        let mut bytes = b"hepta.cell.temporal-trace.config.v2".to_vec();
        bytes.extend_from_slice(self.model_digest.as_array());
        bytes.extend_from_slice(self.normalization_digest.as_array());
        for value in [
            self.generation.get(),
            self.width as u64,
            self.time_constant_micros,
            u64::from(FRACTION_BITS),
        ] {
            bytes.extend_from_slice(&value.to_be_bytes());
        }
        Ok(Digest32::of_bytes(&bytes))
    }
}

/// A single trace vector and replay lineage. This layout has no Sparse
/// thresholds, eligibility or inhibition. Validated transitions and the private
/// exact split-genesis codec are its only constructors.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct TemporalTraceCheckpointV2 {
    config: Digest32,
    scope: Digest32,
    objective: Digest32,
    body: Digest32,
    predecessor: Digest32,
    input: Digest32,
    sequence: u64,
    monotonic_micros: u64,
    trace_q61: Vec<i128>,
    digest: Digest32,
}

impl TemporalTraceCheckpointV2 {
    /// Authoritative Q61 state; one Q24 LSB is 2^37 stored units.
    pub fn trace_q61(&self) -> &[i128] {
        &self.trace_q61
    }

    /// A read-only projection, never the state used by the next transition.
    pub fn trace_q24(&self) -> impl ExactSizeIterator<Item = i64> + '_ {
        // Private construction and frontier validation bound the quotient by H.
        self.trace_q61.iter().map(|value| (*value / F) as i64)
    }

    pub fn monotonic_micros(&self) -> u64 {
        self.monotonic_micros
    }

    fn calculate_digest(&self) -> Digest32 {
        let mut bytes = b"hepta.cell.temporal-trace.checkpoint.v2".to_vec();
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
            self.trace_q61.len() as u64,
        ] {
            bytes.extend_from_slice(&value.to_be_bytes());
        }
        for value in &self.trace_q61 {
            bytes.extend_from_slice(&value.to_be_bytes());
        }
        Digest32::of_bytes(&bytes)
    }
}

impl sealed::Checkpoint for TemporalTraceCheckpointV2 {}

impl CellCheckpointV1 for TemporalTraceCheckpointV2 {
    fn digest(&self) -> Digest32 {
        self.digest
    }
    fn sequence(&self) -> u64 {
        self.sequence
    }
    fn bounded_encoded_bytes(&self) -> usize {
        7 * 32 + 3 * 8 + self.trace_q61.len() * 16
    }
}

impl sealed::Kernel for TemporalTraceConfigV2 {}

impl CellKernelV1 for TemporalTraceConfigV2 {
    type Checkpoint = TemporalTraceCheckpointV2;

    fn validate_runtime(&self, runtime: &NeuronRuntimeConfigV1) -> Result<(), CellExecutionError> {
        runtime
            .validate_kernel_binding(
                self.generation,
                self.model_digest,
                self.normalization_digest,
                Ok(self.digest()?),
                self.width,
            )
            .map_err(|_| CellExecutionError::InvalidDefinition)
    }

    fn validate_frontier(
        &self,
        frontier: &CellKernelFrontierV1,
        previous: Option<&TemporalTraceCheckpointV2>,
    ) -> Result<(), CellExecutionError> {
        let config = self.digest()?;
        if frontier.scope.is_zero()
            || frontier.objective.is_zero()
            || frontier.body.is_zero()
            || frontier.monotonic_micros == 0
        {
            return Err(CellExecutionError::StateTransitionRejected);
        }
        if let Some(prior) = previous {
            if prior.config != config
                || prior.scope != frontier.scope
                || prior.objective != frontier.objective
                || prior.body != frontier.body
                || prior.sequence.checked_add(1) != Some(frontier.sequence)
                || frontier.monotonic_micros <= prior.monotonic_micros
                || prior.trace_q61.len() != self.width
                || prior
                    .trace_q61
                    .iter()
                    .any(|value| !(-STATE_LIMIT..=STATE_LIMIT).contains(value))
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
        previous: Option<&TemporalTraceCheckpointV2>,
    ) -> Result<(TemporalTraceCheckpointV2, CellKernelSignalV1), CellExecutionError> {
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
        if input.ndu_digest.is_zero()
            || input.input_digest.is_zero()
            || input.drive_q24.len() != self.width
            || input.prediction_q24.len() != self.width
            || input
                .drive_q24
                .iter()
                .chain(&input.prediction_q24)
                .any(|value| !(-H..=H).contains(value))
        {
            return Err(CellExecutionError::StateTransitionRejected);
        }
        let trace_q61 = match previous {
            None => input
                .drive_q24
                .iter()
                .map(|&drive| i128::from(drive) * F)
                .collect(),
            Some(prior) => {
                let tau = i128::from(self.time_constant_micros);
                let dt = i128::from(input.monotonic_micros - prior.monotonic_micros);
                prior
                    .trace_q61
                    .iter()
                    .zip(&input.drive_q24)
                    .map(|(&old, &drive)| integrate_q61(old, i128::from(drive) * F, tau, dt))
                    .collect()
            }
        };
        let mut binding = input.ndu_digest.as_array().to_vec();
        binding.extend_from_slice(input.input_digest.as_array());
        for value in input.drive_q24.iter().chain(&input.prediction_q24) {
            binding.extend_from_slice(&value.to_be_bytes());
        }
        let mut checkpoint = TemporalTraceCheckpointV2 {
            config: self.digest()?,
            scope: input.scope_digest,
            objective: input.objective_digest,
            body: input.body_digest,
            predecessor: previous.map_or(Digest32::ZERO, CellCheckpointV1::digest),
            input: Digest32::of_bytes(&binding),
            sequence: input.sequence,
            monotonic_micros: input.monotonic_micros,
            trace_q61,
            digest: Digest32::ZERO,
        };
        checkpoint.digest = checkpoint.calculate_digest();
        let trace_q24: Vec<i64> = checkpoint.trace_q24().collect();
        let prediction_error_q24 = trace_q24
            .iter()
            .zip(&input.prediction_q24)
            .map(|(&trace, &prediction)| (trace - prediction).abs())
            .sum::<i64>()
            / self.width as i64;
        let active_fraction_ppm =
            (trace_q24.iter().filter(|&&value| value > 0).count() * 1_000_000 / self.width) as u32;
        Ok((
            checkpoint,
            CellKernelSignalV1 {
                activation_q24: trace_q24,
                active_fraction_ppm,
                prediction_error_q24,
                projection_count: 0,
            },
        ))
    }
}

// Callers validate |old|, |drive| <= 2^64, tau <= MAX_TAU_MICROS and dt >= 1.
// tau * (old - drive) is strictly below 2^102; tau + dt is below 2^65.
// Avoid dt * drive, which can overflow i128 at a valid extreme clock interval.
fn integrate_q61(old: i128, drive: i128, tau: i128, dt: i128) -> i128 {
    let denominator = tau + dt;
    let numerator = tau * (old - drive);
    let quotient = numerator / denominator;
    let remainder = numerator % denominator;
    let base = drive + quotient;
    // base + remainder/denominator needs one correction when signs differ.
    // Truncating only the quotient would not round the complete value to zero.
    if base > 0 && remainder < 0 {
        base - 1
    } else if base < 0 && remainder > 0 {
        base + 1
    } else {
        base
    }
}

#[path = "temporal_trace_v2_codec.rs"]
mod codec;

#[cfg(test)]
#[path = "temporal_trace_v2_tests.rs"]
mod tests;
