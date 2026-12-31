//! Opt-in leased HCSN kernel for the existing typed Cell owner.
//!
//! Numeric32 ingress is explicit. Signal ports 0..28 are the original probes;
//! 28..32 are MEM.level.0..3 observables. This is not a text encoder, an HIA
//! whole-model executor, or a new authority owner. F64 replay requires the
//! same arithmetic environment; real-valued contraction is not F64 certification.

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

#[path = "hcsn_leased_checkpoint.rs"]
mod checkpoint;
#[path = "hcsn_leased_math.rs"]
mod math;
#[path = "hcsn_leased_model.rs"]
mod model;
#[path = "hcsn_leased_readout_state.rs"]
mod readout_state;
pub use checkpoint::HcsnLeasedCheckpointV1;
pub use math::HcsnLeasedStateV1;
pub use math::HcsnLeasedStepV1;
pub use model::HCSN_LEASED_INPUT_WIDTH_V1;
pub use model::HCSN_LEASED_MEMORY_MODES_V1;
pub use model::HCSN_LEASED_PROBE_WIDTH_V1;
pub use model::HcsnLeasedBlockV1;
pub use model::HcsnLeasedDenseV1;
pub use model::HcsnLeasedDynamicsV1;
pub use model::HcsnLeasedModelV1;
pub use model::HcsnLeasedReceiptModeV1;

/// Cell signal indices for MEM.level.0, MEM.level.1, MEM.level.2, MEM.level.3.
pub const HCSN_LEASED_MEMORY_LEVEL_PORTS_V1: [usize; 4] = [28, 29, 30, 31];
const Q: i64 = 1 << 24;
const SIGNAL_LIMIT: i64 = 8 * Q;

/// The ingress must produce 32 Q24 numbers in [-1,1]. No implicit conversion
/// of bytes, text, raw 111-mode memory, or prior 28-output signals is allowed.
pub fn hcsn_leased_numeric32_encoder_digest_v1() -> Digest32 {
    Digest32::of_bytes(b"hepta.hcsn.leased.encoder.numeric32-i64be-q24-box.v1")
}

/// Exact 256-byte numeric ingress: 32 signed big-endian i64 Q24 coordinates.
/// This encoder never derives numbers from natural language or resets state.
#[derive(Clone, Copy, Debug, Default)]
pub struct HcsnLeasedNumeric32EncoderV1;

impl crate::CellInputEncoderV1<HcsnLeasedConfigV1> for HcsnLeasedNumeric32EncoderV1 {
    fn encode(
        &self,
        request: &crate::CellEncodingRequestV1<'_, HcsnLeasedConfigV1>,
    ) -> Result<crate::CellEncodedInputV1, CellExecutionError> {
        if request.encoder_digest != hcsn_leased_numeric32_encoder_digest_v1()
            || request.observation.len() != 32 * 8
        {
            return Err(CellExecutionError::EncodingMismatch);
        }
        let mut features = Vec::with_capacity(32);
        for bytes in request.observation.chunks_exact(8) {
            let mut word = [0; 8];
            word.copy_from_slice(bytes);
            let value = i64::from_be_bytes(word);
            if !(-Q..=Q).contains(&value) {
                return Err(CellExecutionError::EncodingMismatch);
            }
            features.push(value);
        }
        Ok(crate::CellEncodedInputV1 {
            encoder_digest: request.encoder_digest,
            feature_vector_q24: features,
            consumed_bytes: request.observation.len(),
            truncated_bytes: 0,
        })
    }
}

/// Immutable profile binding all numerical parameters, encoder and both
/// clocks. Head replacement makes a candidate; live owner adoption is separate.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct HcsnLeasedConfigV1 {
    model: HcsnLeasedModelV1,
    normalization_digest: Digest32,
    generation: Generation,
    identity: Digest32,
}

impl HcsnLeasedConfigV1 {
    pub fn new(
        model: HcsnLeasedModelV1,
        normalization_digest: Digest32,
        generation: Generation,
    ) -> Result<Self, CellExecutionError> {
        if normalization_digest.is_zero() {
            return Err(CellExecutionError::InvalidDefinition);
        }
        let mut bytes = b"hepta.cell.hcsn-leased.numeric32.probes28.mem-levels4.v1".to_vec();
        bytes.extend_from_slice(b"f64-scalar-no-fma;event-tau;physical-micros-first-zero-nondecreasing;normalized15;round-q24-reject-outside8");
        for digest in [
            model.digest(),
            normalization_digest,
            hcsn_leased_numeric32_encoder_digest_v1(),
        ] {
            bytes.extend_from_slice(digest.as_array());
        }
        bytes.extend_from_slice(&generation.get().to_be_bytes());
        Ok(Self {
            model,
            normalization_digest,
            generation,
            identity: Digest32::of_bytes(&bytes),
        })
    }
    pub fn digest(&self) -> Digest32 {
        self.identity
    }
    pub fn model(&self) -> &HcsnLeasedModelV1 {
        &self.model
    }
    pub fn generation(&self) -> Generation {
        self.generation
    }
}

impl sealed::Kernel for HcsnLeasedConfigV1 {}

impl CellKernelV1 for HcsnLeasedConfigV1 {
    type Checkpoint = HcsnLeasedCheckpointV1;

    fn validate_runtime(&self, runtime: &NeuronRuntimeConfigV1) -> Result<(), CellExecutionError> {
        if runtime.encoder_digest != hcsn_leased_numeric32_encoder_digest_v1()
            || runtime.weights_digest != self.model.digest()
            || runtime.input_feature_dimension != 32
        {
            return Err(CellExecutionError::InvalidDefinition);
        }
        runtime
            .validate_kernel_binding(
                self.generation,
                self.model.readout_digest(),
                self.normalization_digest,
                Ok(self.digest()),
                /*state_width*/ 32,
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
            || frontier.sequence >= 1 << 63
        {
            return Err(CellExecutionError::StateTransitionRejected);
        }
        if let Some(prior) = previous {
            prior.validate(self)?;
            if prior.scope != frontier.scope
                || prior.objective != frontier.objective
                || prior.body != frontier.body
                || prior.sequence.checked_add(1) != Some(frontier.sequence)
                || frontier.monotonic_micros < prior.monotonic_micros
                || frontier.monotonic_micros - prior.monotonic_micros > 1_000_000_000_000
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
        if input.ndu_digest.is_zero()
            || input.input_digest.is_zero()
            || input.drive_q24.len() != 32
            || input.prediction_q24.len() != 32
            || input.drive_q24.iter().any(|x| !(-Q..=Q).contains(x))
            || input
                .prediction_q24
                .iter()
                .any(|x| !(-SIGNAL_LIMIT..=SIGNAL_LIMIT).contains(x))
        {
            return Err(CellExecutionError::StateTransitionRejected);
        }
        let numeric = std::array::from_fn(|i| input.drive_q24[i] as f64 / Q as f64);
        let initial = self.model.initial();
        let elapsed = previous.map_or(0.0, |p| {
            (input.monotonic_micros - p.monotonic_micros) as f64 / 1e6
        });
        let result = self.model.step_numeric32(
            &numeric,
            elapsed,
            previous.map_or(&initial, |p| &p.state),
        )?;
        let mut activation_q24 = Vec::with_capacity(32);
        for &value in result.probes.iter().chain(&result.memory_levels) {
            if !(-8.0..=8.0).contains(&value) {
                return Err(CellExecutionError::StateTransitionRejected);
            }
            activation_q24.push((value * Q as f64).round() as i64);
        }
        let prediction_error_q24 = activation_q24
            .iter()
            .zip(&input.prediction_q24)
            .map(|(a, p)| (a - p).abs())
            .sum::<i64>()
            / 32;
        let active_fraction_ppm =
            (activation_q24.iter().filter(|&&v| v > 0).count() * 1_000_000 / 32) as u32;
        let mut checkpoint = HcsnLeasedCheckpointV1 {
            config: self.digest(),
            scope: input.scope_digest,
            objective: input.objective_digest,
            body: input.body_digest,
            predecessor: previous.map_or(Digest32::ZERO, CellCheckpointV1::digest),
            input: input.input_digest,
            sequence: input.sequence,
            monotonic_micros: input.monotonic_micros,
            origin_micros: previous.map_or(input.monotonic_micros, |p| p.origin_micros),
            state: result.state,
            digest: Digest32::ZERO,
        };
        checkpoint.digest = checkpoint.calculate_digest();
        checkpoint.validate(self)?;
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
#[path = "hcsn_leased_tests.rs"]
mod tests;
