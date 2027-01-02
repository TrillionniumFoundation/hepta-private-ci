//! Read-only, one-shot value advice for two mechanical C4 gates.
//! A trigger succeeds exactly when both phases are in {0, 1}. This is a declared
//! task model, not a calibration of UI success or an authorization to act.

use codex_hepta_types::Digest32;
use serde::Deserialize;

use crate::CellCheckpointV1;
use crate::CellExecutionError;
use crate::PhasePairProgramCheckpointV1;
use crate::PhasePairProgramConfigV1;

const SUCCESS: [usize; 4] = [0, 1, 4, 5];

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Artifact {
    schema: String,
    success_indices: [usize; 4],
    benefit_bits: u32,
    cost_bits: u32,
    abstain_margin_bits: u32,
    coefficient_bits: [u32; 17],
}

/// A non-authorizing recommendation; ABSTAIN includes the declared deadband.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum PhasePairGateChoiceV1 {
    Act,
    Abstain,
}

/// Bounded evidence identifying the exact state and clock used for a readout.
/// This data grants no admission, dispatch, snapshot-import or effect authority.
/// Call `revalidate` against the current owner checkpoint before consuming it.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct PhasePairGateAdviceV1 {
    pub head_digest: Digest32,
    pub artifact_digest: Digest32,
    pub config_digest: Digest32,
    pub clock_epoch: Digest32,
    pub checkpoint_digest: Digest32,
    pub checkpoint_sequence: u64,
    pub monotonic_micros: u64,
    pub expected_net_value_bits: u64,
    pub choice: PhasePairGateChoiceV1,
}

/// Seventeen authored coefficients, bound to a particular Pair configuration.
/// The first sixteen equal benefit times the fixed success mask; the last is
/// minus action cost. The actual stored coefficients compute each value.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct PhasePairGateValueHeadV1 {
    artifact_digest: Digest32,
    digest: Digest32,
    config_digest: Digest32,
    clock_epoch: Digest32,
    coefficient_bits: [u32; 17],
    abstain_margin_bits: u32,
}

impl PhasePairGateValueHeadV1 {
    /// Parse finite F32 coefficients and check their declared mechanical payoff.
    /// The config and its clock are incorporated into the head identity.
    pub fn parse_numeric(
        bytes: &[u8],
        config: &PhasePairProgramConfigV1,
    ) -> Result<Self, CellExecutionError> {
        if bytes.len() > 4096 {
            return Err(CellExecutionError::InvalidDefinition);
        }
        let raw: Artifact =
            serde_json::from_slice(bytes).map_err(|_| CellExecutionError::InvalidDefinition)?;
        let benefit = f32::from_bits(raw.benefit_bits);
        let cost = f32::from_bits(raw.cost_bits);
        let margin = f32::from_bits(raw.abstain_margin_bits);
        if raw.schema != "hepta.phase-pair.gate-value.v1"
            || raw.success_indices != SUCCESS
            || !benefit.is_finite()
            || benefit <= 0.0
            || !cost.is_finite()
            || cost.is_sign_negative()
            || !margin.is_finite()
            || margin <= 0.0
        {
            return Err(CellExecutionError::InvalidDefinition);
        }
        for (index, &bits) in raw.coefficient_bits.iter().enumerate() {
            let expected = if index == 16 {
                -cost
            } else if SUCCESS.contains(&index) {
                benefit
            } else {
                0.0
            };
            if !f32::from_bits(bits).is_finite() || bits != expected.to_bits() {
                return Err(CellExecutionError::InvalidDefinition);
            }
        }
        let artifact_digest = Digest32::of_bytes(bytes);
        let config_digest = config.digest();
        let clock_epoch = config.clock_epoch();
        let mut binding = b"hepta.phase-pair.gate-value.binding.v1".to_vec();
        for digest in [artifact_digest, config_digest, clock_epoch] {
            binding.extend_from_slice(digest.as_array());
        }
        Ok(Self {
            artifact_digest,
            digest: Digest32::of_bytes(&binding),
            config_digest,
            clock_epoch,
            coefficient_bits: raw.coefficient_bits,
            abstain_margin_bits: raw.abstain_margin_bits,
        })
    }

    /// Read an actual Pair checkpoint at its exact observation time. The host
    /// supplies its trusted current clock; this method never advances, retimes,
    /// imports or changes a checkpoint. A later decision requires a new Pair
    /// step, including a silent step if no new sensor observation is available.
    pub fn advise(
        &self,
        checkpoint: &PhasePairProgramCheckpointV1,
        clock_epoch: Digest32,
        now_micros: u64,
    ) -> Result<PhasePairGateAdviceV1, CellExecutionError> {
        if checkpoint.config_digest() != self.config_digest
            || clock_epoch != self.clock_epoch
            || checkpoint.digest().is_zero()
            || checkpoint.sequence() == 0
            || now_micros == 0
            || now_micros != checkpoint.monotonic_micros()
        {
            return Err(CellExecutionError::StateTransitionRejected);
        }
        let value = self.evaluate(checkpoint.probabilities())?;
        let margin = f64::from(f32::from_bits(self.abstain_margin_bits));
        Ok(PhasePairGateAdviceV1 {
            head_digest: self.digest,
            artifact_digest: self.artifact_digest,
            config_digest: self.config_digest,
            clock_epoch: self.clock_epoch,
            checkpoint_digest: checkpoint.digest(),
            checkpoint_sequence: checkpoint.sequence(),
            monotonic_micros: now_micros,
            expected_net_value_bits: value.to_bits(),
            choice: if value > margin {
                PhasePairGateChoiceV1::Act
            } else {
                PhasePairGateChoiceV1::Abstain
            },
        })
    }

    /// Reject advice for a different head, state, sequence, epoch or time, and
    /// reject altered outputs. This is freshness checking, not effect authority.
    pub fn revalidate(
        &self,
        advice: &PhasePairGateAdviceV1,
        checkpoint: &PhasePairProgramCheckpointV1,
        clock_epoch: Digest32,
        now_micros: u64,
    ) -> Result<(), CellExecutionError> {
        if *advice != self.advise(checkpoint, clock_epoch, now_micros)? {
            return Err(CellExecutionError::StateTransitionRejected);
        }
        Ok(())
    }

    fn evaluate(&self, probabilities: [f64; 16]) -> Result<f64, CellExecutionError> {
        // Same probability domain and sum tolerance as the existing Pair kernel.
        if probabilities
            .iter()
            .any(|p| !p.is_finite() || p.is_sign_negative() || *p > 1.0)
            || (probabilities.iter().sum::<f64>() - 1.0).abs() > 1.0e-12
        {
            return Err(CellExecutionError::StateTransitionRejected);
        }
        let value = probabilities
            .into_iter()
            .zip(self.coefficient_bits)
            .map(|(p, bits)| p * f64::from(f32::from_bits(bits)))
            .sum::<f64>()
            + f64::from(f32::from_bits(self.coefficient_bits[16]));
        if !value.is_finite() {
            return Err(CellExecutionError::StateTransitionRejected);
        }
        Ok(value)
    }
}

#[cfg(test)]
#[path = "phase_pair_gate_value_tests.rs"]
mod tests;
