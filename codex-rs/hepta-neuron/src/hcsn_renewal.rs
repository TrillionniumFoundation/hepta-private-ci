//! Audited 20-state Q24 renewal and lowpass replay. V1 is an explicit integer
//! microsecond coefficient profile, not a float-clock model conversion. The
//! encoder owns observation-to-coefficient provenance. Until a role-specific
//! qualification path exists this kernel always retains policy abstention.

use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;

use crate::CellCheckpointV1;
use crate::CellExecutionError;
use crate::CellKernelFrontierV1;
use crate::CellKernelSignalV1;
use crate::CellKernelTickV1;
use crate::CellKernelV1;
use crate::HCSN_RENEWAL_WIRE_WIDTH_V1;
use crate::HcsnRenewalTickV1;
use crate::NeuronRuntimeConfigV1;
use crate::cell_kernel::sealed;
use crate::hcsn_renewal_tick::MAX_INTERVAL_MICROS;
use crate::hcsn_renewal_tick::Q;

/// Immutable composition identity. Digests identify artifacts; merely supplying
/// them does not authenticate an encoder or confer publication authority.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct HcsnRenewalConfigV1 {
    pub model_digest: Digest32,
    pub normalization_digest: Digest32,
    pub encoder_digest: Digest32,
    pub coefficient_profile_digest: Digest32,
    pub hia_core_digest: Digest32,
    pub hia_elf_digest: Digest32,
    pub readout_contract_digest: Digest32,
    pub generation: Generation,
    pub clock_origin_micros: u64,
}

impl HcsnRenewalConfigV1 {
    pub fn digest(&self) -> Result<Digest32, CellExecutionError> {
        let mut bytes = b"hepta.cell.hcsn-renewal.config.v1.q24.micros".to_vec();
        for digest in [
            self.model_digest,
            self.normalization_digest,
            self.encoder_digest,
            self.coefficient_profile_digest,
            self.hia_core_digest,
            self.hia_elf_digest,
            self.readout_contract_digest,
            Self::state_schema_digest(),
        ] {
            if digest.is_zero() {
                return Err(CellExecutionError::InvalidDefinition);
            }
            bytes.extend_from_slice(digest.as_array());
        }
        bytes.extend_from_slice(&self.generation.get().to_be_bytes());
        bytes.extend_from_slice(&self.clock_origin_micros.to_be_bytes());
        Ok(Digest32::of_bytes(&bytes))
    }

    pub fn state_schema_digest() -> Digest32 {
        Digest32::of_bytes(b"hepta.cell.hcsn-renewal.checkpoint.v1.b4.ready4.memory4x3.q24.micros")
    }
}

/// Only validated transitions construct this state. Physical time may remain
/// equal for a zero-duration observation; sequence must always advance by one.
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
    state_q24: [i64; 20],
    digest: Digest32,
}

impl HcsnRenewalCheckpointV1 {
    /// Authoritative state, in b[4], ready[4], memory[channel][tau] order.
    pub fn state_q24(&self) -> &[i64; 20] {
        &self.state_q24
    }

    pub fn monotonic_micros(&self) -> u64 {
        self.monotonic_micros
    }

    fn calculate_digest(&self) -> Digest32 {
        let mut bytes = HcsnRenewalConfigV1::state_schema_digest()
            .as_array()
            .to_vec();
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
        bytes.extend_from_slice(&self.sequence.to_be_bytes());
        bytes.extend_from_slice(&self.monotonic_micros.to_be_bytes());
        for value in self.state_q24 {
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
        8 * 32 + 2 * 8 + 20 * 8
    }
}

impl sealed::Kernel for HcsnRenewalConfigV1 {
    fn activation_width(&self, _: usize) -> usize {
        20
    }
    fn requires_abstention(&self) -> bool {
        true
    }
    fn state_schema_digest(&self) -> Option<Digest32> {
        Some(Self::state_schema_digest())
    }
}

impl CellKernelV1 for HcsnRenewalConfigV1 {
    type Checkpoint = HcsnRenewalCheckpointV1;

    fn validate_runtime(&self, runtime: &NeuronRuntimeConfigV1) -> Result<(), CellExecutionError> {
        if runtime.encoder_digest != self.encoder_digest {
            return Err(CellExecutionError::InvalidDefinition);
        }
        runtime
            .validate_kernel_binding(
                self.generation,
                self.model_digest,
                self.normalization_digest,
                Ok(self.digest()?),
                HCSN_RENEWAL_WIRE_WIDTH_V1,
            )
            .map_err(|_| CellExecutionError::InvalidDefinition)
    }

    fn validate_frontier(
        &self,
        frontier: &CellKernelFrontierV1,
        previous: Option<&Self::Checkpoint>,
    ) -> Result<(), CellExecutionError> {
        let config = self.digest()?;
        if frontier.scope.is_zero()
            || frontier.objective.is_zero()
            || frontier.body.is_zero()
            || frontier.monotonic_micros == 0
            || frontier.monotonic_micros < self.clock_origin_micros
            || frontier
                .monotonic_micros
                .checked_sub(previous.map_or(
                    self.clock_origin_micros,
                    HcsnRenewalCheckpointV1::monotonic_micros,
                ))
                .is_none_or(|dt| dt > MAX_INTERVAL_MICROS)
        {
            return Err(CellExecutionError::StateTransitionRejected);
        }
        if let Some(prior) = previous {
            if prior.config != config
                || prior.scope != frontier.scope
                || prior.objective != frontier.objective
                || prior.body != frontier.body
                || prior.sequence == 0
                || prior.sequence.checked_add(1) != Some(frontier.sequence)
                || prior.monotonic_micros == 0
                || prior.monotonic_micros < self.clock_origin_micros
                || frontier.monotonic_micros < prior.monotonic_micros
                || prior.state_q24.iter().any(|value| !(0..=Q).contains(value))
                || prior.input.is_zero()
                || (prior.sequence == 1) != prior.predecessor.is_zero()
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
        previous: Option<&Self::Checkpoint>,
    ) -> Result<(Self::Checkpoint, CellKernelSignalV1), CellExecutionError> {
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
        let tick = HcsnRenewalTickV1::decode_parts(&input.drive_q24, &input.prediction_q24)?;
        if input.ndu_digest.is_zero()
            || input.input_digest.is_zero()
            || tick.config_digest != self.digest()?
            || input.monotonic_micros.checked_sub(previous.map_or(
                self.clock_origin_micros,
                HcsnRenewalCheckpointV1::monotonic_micros,
            )) != Some(tick.interval_micros)
        {
            return Err(CellExecutionError::StateTransitionRejected);
        }
        let mut initial = [0; 20];
        initial[..4].fill(Q / 4);
        initial[4..8].fill(Q / 2);
        let old = previous.map_or(&initial, HcsnRenewalCheckpointV1::state_q24);
        let mut state_q24 = [0; 20];
        for channel in 0..4 {
            let [db, g, rb, da, ra] = tick.renewal_q24[channel];
            state_q24[channel] = q24_sum(&[(db, old[channel]), (g, old[4 + channel]), (rb, Q)])?;
            state_q24[4 + channel] = q24_sum(&[(da, old[4 + channel]), (ra, Q)])?;
            for tau in 0..3 {
                let index = channel * 3 + tau;
                let decay = tick.decay_q24[index];
                state_q24[8 + index] = q24_sum(&[
                    (decay, old[8 + index]),
                    (Q - decay, tick.source_q24[channel]),
                ])?;
            }
        }
        let mut binding = b"hepta.cell.hcsn-renewal.input.v1".to_vec();
        for digest in [input.ndu_digest, input.input_digest] {
            binding.extend_from_slice(digest.as_array());
        }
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
            state_q24,
            digest: Digest32::ZERO,
        };
        checkpoint.digest = checkpoint.calculate_digest();
        let signal = CellKernelSignalV1 {
            activation_q24: state_q24.to_vec(),
            // Fraction of the twenty actual state coordinates strictly above 1/2.
            active_fraction_ppm: (state_q24.iter().filter(|&&v| v > Q / 2).count() * 1_000_000 / 20)
                as u32,
            // Mean absolute one-step state prediction error, not a made-up quality score.
            prediction_error_q24: state_q24
                .iter()
                .zip(tick.prediction_q24)
                .map(|(v, p)| (v - p).abs())
                .sum::<i64>()
                / 20,
            // Valid row budgets preserve the domain; this transition never projects.
            projection_count: 0,
        };
        Ok((checkpoint, signal))
    }
}

fn q24_sum(terms: &[(i64, i64)]) -> Result<i64, CellExecutionError> {
    let total = terms
        .iter()
        .try_fold(0_i128, |sum, (a, b)| {
            i128::from(*a)
                .checked_mul(i128::from(*b))
                .and_then(|product| sum.checked_add(product))
        })
        .ok_or(CellExecutionError::StateTransitionRejected)?;
    let value = i64::try_from(total / i128::from(Q))
        .map_err(|_| CellExecutionError::StateTransitionRejected)?;
    if !(0..=Q).contains(&value) {
        return Err(CellExecutionError::StateTransitionRejected);
    }
    Ok(value)
}

#[cfg(test)]
#[path = "hcsn_renewal_tests.rs"]
mod tests;
