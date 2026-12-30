//! Persistent fixed-duration HCSN renewal profile for the existing Cell owner.
//! The local Call/Put/Hit and two-state ODE follow Direct Stem; dense layers,
//! learned duration, head training and the distinct x/v/b phase are not included.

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

#[path = "hcsn_renewal_math.rs"]
mod math;

const Q24: u32 = 1 << 24;
const DRIVE_LIMIT: i64 = 8 * Q24 as i64;
const PROJECTION_SCALE: i128 = 1_i128 << 32;

/// Frozen, bounded local renewal parameters. Model duration is independent of
/// the monotonic owner clock and corresponds to Direct Stem dt_min == dt_max.
/// State uses Q56; the outward boundary projection uses toward-zero Q24.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct HcsnRenewalConfigV1 {
    pub model_digest: Digest32,
    pub normalization_digest: Digest32,
    pub generation: Generation,
    pub width: usize,
    pub model_step_q24: u32,
    pub initial_boundary_q24: u32,
    pub initial_ready_q24: u32,
}

impl HcsnRenewalConfigV1 {
    pub fn digest(&self) -> Result<Digest32, CellExecutionError> {
        if self.model_digest.is_zero()
            || self.normalization_digest.is_zero()
            || !(1..=256).contains(&self.width)
            || !(1..=Q24).contains(&self.model_step_q24)
            || self.initial_boundary_q24 > Q24
            || self.initial_ready_q24 > Q24
        {
            return Err(CellExecutionError::InvalidDefinition);
        }
        let mut bytes = b"hepta.cell.hcsn-renewal.config.q56-uniformized.v1".to_vec();
        bytes.extend_from_slice(self.model_digest.as_array());
        bytes.extend_from_slice(self.normalization_digest.as_array());
        for value in [
            self.generation.get(),
            self.width as u64,
            u64::from(self.model_step_q24),
            u64::from(self.initial_boundary_q24),
            u64::from(self.initial_ready_q24),
        ] {
            bytes.extend_from_slice(&value.to_be_bytes());
        }
        Ok(Digest32::of_bytes(&bytes))
    }
}

/// Complete local renewal state and replay lineage. State pairs follow the
/// upstream order [boundary, ready]; numerical projection is never fed back.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct HcsnRenewalCheckpointV1 {
    config: Digest32,
    scope: Digest32,
    objective: Digest32,
    body: Digest32,
    predecessor: Digest32,
    input: Digest32,
    sequence: u64,
    monotonic_micros: u64,
    model_time_q24: u64,
    states_q56: Vec<[u64; 2]>,
    digest: Digest32,
}

impl HcsnRenewalCheckpointV1 {
    pub fn states_q56(&self) -> &[[u64; 2]] {
        &self.states_q56
    }

    pub fn boundary_q24(&self) -> impl ExactSizeIterator<Item = i64> + '_ {
        self.states_q56.iter().map(|state| {
            (6 * (i128::from(state[0]) - 3 * math::SCALE / 8) / PROJECTION_SCALE) as i64
        })
    }

    pub fn monotonic_micros(&self) -> u64 {
        self.monotonic_micros
    }

    pub fn model_time_q24(&self) -> u64 {
        self.model_time_q24
    }

    fn calculate_digest(&self) -> Digest32 {
        let mut bytes = b"hepta.cell.hcsn-renewal.checkpoint.q56.v1".to_vec();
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
            self.model_time_q24,
            self.states_q56.len() as u64,
        ] {
            bytes.extend_from_slice(&value.to_be_bytes());
        }
        for value in self.states_q56.iter().flatten() {
            bytes.extend_from_slice(&value.to_be_bytes());
        }
        Digest32::of_bytes(&bytes)
    }
}

impl sealed::Checkpoint for HcsnRenewalCheckpointV1 {}

impl CellCheckpointV1 for HcsnRenewalCheckpointV1 {
    fn digest(&self) -> Digest32 {
        self.digest
    }

    fn sequence(&self) -> u64 {
        self.sequence
    }

    fn bounded_encoded_bytes(&self) -> usize {
        7 * 32 + 4 * 8 + self.states_q56.len() * 16
    }
}

impl sealed::Kernel for HcsnRenewalConfigV1 {}

impl CellKernelV1 for HcsnRenewalConfigV1 {
    type Checkpoint = HcsnRenewalCheckpointV1;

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
        previous: Option<&HcsnRenewalCheckpointV1>,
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
                || prior.sequence.checked_mul(u64::from(self.model_step_q24))
                    != Some(prior.model_time_q24)
                || prior.states_q56.len() != self.width
                || prior
                    .states_q56
                    .iter()
                    .flatten()
                    .any(|&value| i128::from(value) > math::SCALE)
                || prior.calculate_digest() != prior.digest
            {
                return Err(CellExecutionError::StateTransitionRejected);
            }
        } else if frontier.sequence != 1 {
            return Err(CellExecutionError::StateTransitionRejected);
        }
        if frontier
            .sequence
            .checked_mul(u64::from(self.model_step_q24))
            .is_none()
        {
            return Err(CellExecutionError::StateTransitionRejected);
        }
        Ok(())
    }

    fn step(
        &self,
        input: &CellKernelTickV1,
        previous: Option<&HcsnRenewalCheckpointV1>,
    ) -> Result<(HcsnRenewalCheckpointV1, CellKernelSignalV1), CellExecutionError> {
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
                .any(|value| !(-DRIVE_LIMIT..=DRIVE_LIMIT).contains(value))
        {
            return Err(CellExecutionError::StateTransitionRejected);
        }
        let initial = [
            u64::from(self.initial_boundary_q24) << 32,
            u64::from(self.initial_ready_q24) << 32,
        ];
        let states_q56 = input
            .drive_q24
            .iter()
            .enumerate()
            .map(|(index, &drive)| {
                let state = previous.map_or(initial, |prior| prior.states_q56[index]);
                math::flow(state, math::channels(drive), self.model_step_q24)
            })
            .collect();
        let mut binding = input.ndu_digest.as_array().to_vec();
        binding.extend_from_slice(input.input_digest.as_array());
        for value in input.drive_q24.iter().chain(&input.prediction_q24) {
            binding.extend_from_slice(&value.to_be_bytes());
        }
        let mut checkpoint = HcsnRenewalCheckpointV1 {
            config: self.digest()?,
            scope: input.scope_digest,
            objective: input.objective_digest,
            body: input.body_digest,
            predecessor: previous.map_or(Digest32::ZERO, CellCheckpointV1::digest),
            input: Digest32::of_bytes(&binding),
            sequence: input.sequence,
            monotonic_micros: input.monotonic_micros,
            model_time_q24: input.sequence * u64::from(self.model_step_q24),
            states_q56,
            digest: Digest32::ZERO,
        };
        checkpoint.digest = checkpoint.calculate_digest();
        let activation_q24: Vec<i64> = checkpoint.boundary_q24().collect();
        let prediction_error_q24 = activation_q24
            .iter()
            .zip(&input.prediction_q24)
            .map(|(&activation, &prediction)| (activation - prediction).abs())
            .sum::<i64>()
            / self.width as i64;
        let active_fraction_ppm = (activation_q24.iter().filter(|&&value| value > 0).count()
            * 1_000_000
            / self.width) as u32;
        Ok((
            checkpoint,
            CellKernelSignalV1 {
                activation_q24,
                active_fraction_ppm,
                prediction_error_q24,
                projection_count: 0,
            },
        ))
    }
}

#[cfg(test)]
#[path = "hcsn_renewal_tests.rs"]
mod tests;
