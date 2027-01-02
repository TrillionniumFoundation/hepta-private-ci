//! Atomic physical belief and non-decaying goal state in one existing Cell owner.
//! Known rates and sensor laws are specifications, not learned world semantics.

use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;

use crate::CellCheckpointV1;
use crate::CellExecutionError;
use crate::CellKernelFrontierV1;
use crate::CellKernelSignalV1;
use crate::CellKernelTickV1;
use crate::CellKernelV1;
use crate::NeuronRuntimeConfigV1;
use crate::ProgramCellCheckpointV1;
use crate::ProgramCellConfigV1;
use crate::cell_kernel::sealed;

#[path = "phase_pair_numeric.rs"]
mod numeric;
use numeric::PhasePairNumeric;

const Q: i64 = 1 << 24;
const WIDTH: usize = 6;
const SELECTOR: &[u8] = include_bytes!("../fixtures/phase_pair_program_selector_v1.json");

/// Explicit Rust P32 profile; no HIA feature silently replaces this backend.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct PhasePairProgramConfigV1 {
    model_digest: Digest32,
    normalization_digest: Digest32,
    generation: Generation,
    runtime_digest: Digest32,
    clock_epoch: Digest32,
    numeric: PhasePairNumeric,
    program: ProgramCellConfigV1,
}

impl PhasePairProgramConfigV1 {
    /// Consume actual parameter bytes and the frozen goal-selector program.
    /// This constructor grants no admission, snapshot-import or effect authority.
    pub fn parse_numeric(
        phase_bytes: &[u8],
        program_bytes: &[u8],
        normalization_digest: Digest32,
        generation: Generation,
        runtime_digest: Digest32,
        clock_epoch: Digest32,
    ) -> Result<Self, CellExecutionError> {
        if normalization_digest.is_zero()
            || runtime_digest.is_zero()
            || clock_epoch.is_zero()
            || program_bytes != SELECTOR
        {
            return Err(CellExecutionError::InvalidDefinition);
        }
        let numeric = PhasePairNumeric::parse(phase_bytes)?;
        let program =
            ProgramCellConfigV1::parse_numeric(program_bytes, normalization_digest, generation)?;
        let mut bytes = b"hepta.phase-pair-program.numeric-artifacts.v1".to_vec();
        for artifact in [phase_bytes, program_bytes] {
            bytes.extend_from_slice(&(artifact.len() as u64).to_be_bytes());
            bytes.extend_from_slice(artifact);
        }
        Ok(Self {
            model_digest: Digest32::of_bytes(&bytes),
            normalization_digest,
            generation,
            runtime_digest,
            clock_epoch,
            numeric,
            program,
        })
    }

    /// Identity of the monotonic clock domain; this getter grants no authority.
    pub fn clock_epoch(&self) -> Digest32 {
        self.clock_epoch
    }

    pub fn model_digest(&self) -> Digest32 {
        self.model_digest
    }

    pub fn digest(&self) -> Digest32 {
        let mut bytes = b"hepta.cell.phase-pair-program.rust-p32-fast-slow.v1".to_vec();
        for digest in [
            self.model_digest,
            self.normalization_digest,
            self.runtime_digest,
            self.clock_epoch,
            self.program.digest(),
        ] {
            bytes.extend_from_slice(digest.as_array());
        }
        bytes.extend_from_slice(&self.generation.get().to_be_bytes());
        Digest32::of_bytes(&bytes)
    }
}

/// Full joint posterior and program checkpoint share one commit frontier.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct PhasePairProgramCheckpointV1 {
    config: Digest32,
    scope: Digest32,
    objective: Digest32,
    body: Digest32,
    predecessor: Digest32,
    input: Digest32,
    sequence: u64,
    monotonic_micros: u64,
    probability_bits: [u64; 16],
    program: ProgramCellCheckpointV1,
    digest: Digest32,
}

impl PhasePairProgramCheckpointV1 {
    /// Configuration committed into this opaque checkpoint.
    pub fn config_digest(&self) -> Digest32 {
        self.config
    }

    pub fn probability_bits(&self) -> &[u64; 16] {
        &self.probability_bits
    }

    pub fn probabilities(&self) -> [f64; 16] {
        self.probability_bits.map(f64::from_bits)
    }

    pub fn program_state_bits(&self) -> &[u8] {
        self.program.state_bits()
    }

    pub fn monotonic_micros(&self) -> u64 {
        self.monotonic_micros
    }

    fn calculate_digest(&self) -> Digest32 {
        let mut bytes = b"hepta.cell.phase-pair-program.checkpoint.v1".to_vec();
        for digest in [
            self.config,
            self.scope,
            self.objective,
            self.body,
            self.predecessor,
            self.input,
            self.program.digest(),
        ] {
            bytes.extend_from_slice(digest.as_array());
        }
        for word in [self.sequence, self.monotonic_micros]
            .into_iter()
            .chain(self.probability_bits)
        {
            bytes.extend_from_slice(&word.to_be_bytes());
        }
        Digest32::of_bytes(&bytes)
    }
}

impl sealed::Checkpoint for PhasePairProgramCheckpointV1 {}

impl CellCheckpointV1 for PhasePairProgramCheckpointV1 {
    fn as_phase_pair_checkpoint(&self) -> Result<&Self, CellExecutionError> {
        Ok(self)
    }

    fn digest(&self) -> Digest32 {
        self.digest
    }
    fn sequence(&self) -> u64 {
        self.sequence
    }
    fn bounded_encoded_bytes(&self) -> usize {
        7 * 32 + 18 * 8 + self.program.bounded_encoded_bytes()
    }
}

impl sealed::Kernel for PhasePairProgramConfigV1 {}

impl CellKernelV1 for PhasePairProgramConfigV1 {
    type Checkpoint = PhasePairProgramCheckpointV1;

    fn validate_runtime(&self, runtime: &NeuronRuntimeConfigV1) -> Result<(), CellExecutionError> {
        if runtime.input_feature_dimension != 5
            || runtime.weights_digest != self.model_digest
            || runtime.runtime_digest != self.runtime_digest
        {
            return Err(CellExecutionError::InvalidDefinition);
        }
        // Program's three-input runtime is not the five-input composite runtime.
        runtime
            .validate_kernel_binding(
                self.generation,
                self.model_digest,
                self.normalization_digest,
                Ok(self.digest()),
                WIDTH,
            )
            .map_err(|_| CellExecutionError::InvalidDefinition)
    }

    fn validate_frontier(
        &self,
        frontier: &CellKernelFrontierV1,
        previous: Option<&Self::Checkpoint>,
    ) -> Result<(), CellExecutionError> {
        if frontier.scope.is_zero()
            || frontier.objective.is_zero()
            || frontier.body.is_zero()
            || frontier.monotonic_micros == 0
            || frontier
                .monotonic_micros
                .checked_add(self.numeric.forecast_horizon_micros)
                .is_none()
        {
            return Err(CellExecutionError::StateTransitionRejected);
        }
        if let Some(prior) = previous {
            let probabilities = prior.probabilities();
            let elapsed = frontier
                .monotonic_micros
                .checked_sub(prior.monotonic_micros);
            if prior.config != self.digest()
                || prior.scope != frontier.scope
                || prior.objective != frontier.objective
                || prior.body != frontier.body
                || prior.sequence.checked_add(/*rhs*/ 1) != Some(frontier.sequence)
                || !matches!(elapsed, Some(dt) if (1..=self.numeric.max_gap_micros).contains(&dt))
                || probabilities
                    .iter()
                    .any(|p| !p.is_finite() || p.is_sign_negative() || *p > 1.0)
                || (probabilities.iter().sum::<f64>() - 1.0).abs() > 1.0e-12
                || prior.program.sequence() != prior.sequence
                || prior.program.monotonic_micros() != prior.monotonic_micros
                || prior.calculate_digest() != prior.digest
            {
                return Err(CellExecutionError::StateTransitionRejected);
            }
        } else if frontier.sequence != 1 {
            return Err(CellExecutionError::StateTransitionRejected);
        }
        self.program
            .validate_frontier(frontier, previous.map(|prior| &prior.program))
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
        if input.ndu_digest.is_zero()
            || input.input_digest.is_zero()
            || input.drive_q24.len() != WIDTH
            || input.prediction_q24.len() != WIDTH
            || input.prediction_q24.iter().any(|&v| v != 0)
            || input.drive_q24[5] != 0
            || input.drive_q24[..2]
                .iter()
                .any(|&v| v != -Q && v != 0 && v != Q)
            || input.drive_q24[2..5].iter().any(|&v| v != 0 && v != Q)
            || input.drive_q24[2..5].iter().filter(|&&v| v == Q).count() != 1
        {
            return Err(CellExecutionError::StateTransitionRejected);
        }
        let elapsed = previous.map_or(0, |prior| input.monotonic_micros - prior.monotonic_micros);
        let prior = previous.map_or(
            [1.0 / 16.0; 16],
            PhasePairProgramCheckpointV1::probabilities,
        );
        let observations = [
            (input.drive_q24[0] / Q) as i8,
            (input.drive_q24[1] / Q) as i8,
        ];
        let (posterior, _) = self.numeric.observe(prior, observations, elapsed)?;
        let program_tick = CellKernelTickV1 {
            scope_digest: input.scope_digest,
            objective_digest: input.objective_digest,
            body_digest: input.body_digest,
            ndu_digest: input.ndu_digest,
            input_digest: input.input_digest,
            sequence: input.sequence,
            monotonic_micros: input.monotonic_micros,
            drive_q24: input.drive_q24[2..5].to_vec(),
            prediction_q24: vec![0; self.program.width()],
        };
        // Both sensors refer to this sample; this event's goal selects its readout.
        let (program, program_signal) = self
            .program
            .step(&program_tick, previous.map(|prior| &prior.program))?;
        let forecast = self
            .numeric
            .propagate(posterior, self.numeric.forecast_horizon_micros)?;
        let goal = program.state_bits()[0];
        let selected: f64 = forecast
            .iter()
            .enumerate()
            .filter_map(|(index, &mass)| {
                let positive = if goal == 0 {
                    index / 4 < 2
                } else {
                    index % 4 < 2
                };
                positive.then_some(mass)
            })
            .sum();
        let plus = (selected * Q as f64).round() as i64;
        if !(0..=Q).contains(&plus) {
            return Err(CellExecutionError::StateTransitionRejected);
        }
        let activation = vec![
            plus,
            Q - plus,
            0,
            i64::from(goal) * Q,
            program_signal.activation_q24[1],
            0,
        ];
        let mut binding = input.ndu_digest.as_array().to_vec();
        binding.extend_from_slice(input.input_digest.as_array());
        for value in input.drive_q24.iter().chain(&input.prediction_q24) {
            binding.extend_from_slice(&value.to_be_bytes());
        }
        let mut checkpoint = PhasePairProgramCheckpointV1 {
            config: self.digest(),
            scope: input.scope_digest,
            objective: input.objective_digest,
            body: input.body_digest,
            predecessor: previous.map_or(Digest32::ZERO, CellCheckpointV1::digest),
            input: Digest32::of_bytes(&binding),
            sequence: input.sequence,
            monotonic_micros: input.monotonic_micros,
            probability_bits: posterior.map(f64::to_bits),
            program,
            digest: Digest32::ZERO,
        };
        checkpoint.digest = checkpoint.calculate_digest();
        let signal = CellKernelSignalV1 {
            active_fraction_ppm: (activation.iter().filter(|&&v| v > 0).count() * 1_000_000 / WIDTH)
                as u32,
            prediction_error_q24: plus.min(Q - plus),
            activation_q24: activation,
            projection_count: 0,
        };
        Ok((checkpoint, signal))
    }
}

#[path = "phase_pair_clone.rs"]
pub(crate) mod exact_clone;

#[cfg(test)]
#[path = "phase_pair_program_tests.rs"]
mod tests;
