//! Clock-aware trace state carried by the shared Cell owner and replay journal.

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

#[cfg(feature = "hia-native")]
#[path = "temporal_trace_native.rs"]
mod native;

/// Implicit-Euler low-pass trace: x' = (tau*x + dt*drive)/(tau+dt), dividing
/// toward zero. A new lineage starts at its first drive. This discrete solver
/// does not claim exact continuous-time or subdivision invariance.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct TemporalTraceConfigV1 {
    pub model_digest: Digest32,
    pub normalization_digest: Digest32,
    pub generation: Generation,
    pub width: usize,
    pub time_constant_micros: u64,
}

impl TemporalTraceConfigV1 {
    pub fn digest(&self) -> Result<Digest32, CellExecutionError> {
        if self.model_digest.is_zero()
            || self.normalization_digest.is_zero()
            || !(1..=256).contains(&self.width)
            || !(1..=86_400_000_000).contains(&self.time_constant_micros)
        {
            return Err(CellExecutionError::InvalidDefinition);
        }
        let mut bytes = b"hepta.cell.temporal-trace.config.v1".to_vec();
        bytes.extend_from_slice(self.model_digest.as_array());
        bytes.extend_from_slice(self.normalization_digest.as_array());
        for value in [
            self.generation.get(),
            self.width as u64,
            self.time_constant_micros,
        ] {
            bytes.extend_from_slice(&value.to_be_bytes());
        }
        Ok(Digest32::of_bytes(&bytes))
    }
}

/// A single trace vector and replay lineage. This layout has no Sparse
/// thresholds, eligibility or inhibition. Only validated transitions create it.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct TemporalTraceCheckpointV1 {
    config: Digest32,
    scope: Digest32,
    objective: Digest32,
    body: Digest32,
    predecessor: Digest32,
    input: Digest32,
    sequence: u64,
    monotonic_micros: u64,
    trace_q24: Vec<i64>,
    digest: Digest32,
}

impl TemporalTraceCheckpointV1 {
    pub fn trace_q24(&self) -> &[i64] {
        &self.trace_q24
    }

    pub fn monotonic_micros(&self) -> u64 {
        self.monotonic_micros
    }

    fn calculate_digest(&self) -> Digest32 {
        let mut bytes = b"hepta.cell.temporal-trace.checkpoint.v1".to_vec();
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
            self.trace_q24.len() as u64,
        ] {
            bytes.extend_from_slice(&value.to_be_bytes());
        }
        for value in &self.trace_q24 {
            bytes.extend_from_slice(&value.to_be_bytes());
        }
        Digest32::of_bytes(&bytes)
    }
}

impl sealed::Checkpoint for TemporalTraceCheckpointV1 {}

impl CellCheckpointV1 for TemporalTraceCheckpointV1 {
    fn digest(&self) -> Digest32 {
        self.digest
    }
    fn sequence(&self) -> u64 {
        self.sequence
    }
    fn bounded_encoded_bytes(&self) -> usize {
        7 * 32 + 3 * 8 + self.trace_q24.len() * 8
    }
}

impl sealed::Kernel for TemporalTraceConfigV1 {}

impl CellKernelV1 for TemporalTraceConfigV1 {
    type Checkpoint = TemporalTraceCheckpointV1;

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
        previous: Option<&TemporalTraceCheckpointV1>,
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
                || prior.trace_q24.len() != self.width
                || prior
                    .trace_q24
                    .iter()
                    .any(|value| !(-H..=H).contains(value))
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
        previous: Option<&TemporalTraceCheckpointV1>,
    ) -> Result<(TemporalTraceCheckpointV1, CellKernelSignalV1), CellExecutionError> {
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
        #[cfg(not(feature = "hia-native"))]
        let trace_q24: Vec<i64> = match previous {
            None => input.drive_q24.clone(),
            Some(prior) => {
                let tau = i128::from(self.time_constant_micros);
                let dt = i128::from(input.monotonic_micros - prior.monotonic_micros);
                // Convexity keeps every component within [-H, H]. Products are
                // at most 2^91 for a u64 clock interval, so i128 is sufficient.
                prior
                    .trace_q24
                    .iter()
                    .zip(&input.drive_q24)
                    .map(|(&old, &drive)| {
                        ((tau * i128::from(old) + dt * i128::from(drive)) / (tau + dt)) as i64
                    })
                    .collect()
            }
        };
        #[cfg(not(feature = "hia-native"))]
        let prediction_error_q24 = trace_q24
            .iter()
            .zip(&input.prediction_q24)
            .map(|(&trace, &prediction)| (trace - prediction).abs())
            .sum::<i64>()
            / self.width as i64;
        #[cfg(not(feature = "hia-native"))]
        let active_fraction_ppm =
            (trace_q24.iter().filter(|&&value| value > 0).count() * 1_000_000 / self.width) as u32;
        #[cfg(feature = "hia-native")]
        let native::NumericTrace {
            trace_q24,
            prediction_error_q24,
            active_fraction_ppm,
        } = native::step(self, input, previous)?;
        let mut binding = input.ndu_digest.as_array().to_vec();
        binding.extend_from_slice(input.input_digest.as_array());
        for value in input.drive_q24.iter().chain(&input.prediction_q24) {
            binding.extend_from_slice(&value.to_be_bytes());
        }
        let mut checkpoint = TemporalTraceCheckpointV1 {
            config: self.digest()?,
            scope: input.scope_digest,
            objective: input.objective_digest,
            body: input.body_digest,
            predecessor: previous.map_or(Digest32::ZERO, CellCheckpointV1::digest),
            input: Digest32::of_bytes(&binding),
            sequence: input.sequence,
            monotonic_micros: input.monotonic_micros,
            trace_q24: trace_q24.clone(),
            digest: Digest32::ZERO,
        };
        checkpoint.digest = checkpoint.calculate_digest();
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

#[cfg(test)]
#[path = "temporal_trace_tests.rs"]
mod tests;
