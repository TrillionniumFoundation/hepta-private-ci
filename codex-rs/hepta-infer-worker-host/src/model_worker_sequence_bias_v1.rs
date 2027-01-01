//! Pure, non-authorizing transformations of an existing immutable V3 head.
//! These methods neither read proposals nor publish, select or adopt artifacts.

use std::fmt;

use codex_hepta_types::FixedQ32;

use super::Q24_BOUND;
use super::SequenceCellHeadV3;
use super::SequenceReadErrorV3;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum SequenceHeadBiasErrorV1 {
    ZeroDelta,
    InexactQ32Delta,
    BiasOutOfRange,
    Arithmetic,
    InvalidHead(SequenceReadErrorV3),
}

impl fmt::Display for SequenceHeadBiasErrorV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl std::error::Error for SequenceHeadBiasErrorV1 {}

impl SequenceCellHeadV3 {
    /// Return a new head with only its bias changed by an exact Q32 delta.
    /// Q32 raw units must be a nonzero multiple of 256 to map exactly to Q24.
    /// The original head, binding and four projection vectors remain immutable;
    /// the resulting bias must satisfy the original V3 bound, without clamping.
    /// Exact parameter change does not imply an output change or objective gain:
    /// the original numerical reader still applies row clipping and tie rounding.
    pub fn materialize_bias_delta_q32_v1(
        &self,
        delta: FixedQ32,
    ) -> Result<Self, SequenceHeadBiasErrorV1> {
        let raw = delta.raw();
        if raw == 0 {
            return Err(SequenceHeadBiasErrorV1::ZeroDelta);
        }
        if raw % 256 != 0 {
            return Err(SequenceHeadBiasErrorV1::InexactQ32Delta);
        }
        let bias = self
            .parameters
            .bias_q24
            .checked_add(raw / 256)
            .ok_or(SequenceHeadBiasErrorV1::Arithmetic)?;
        if !(-Q24_BOUND..=Q24_BOUND).contains(&bias) {
            return Err(SequenceHeadBiasErrorV1::BiasOutOfRange);
        }
        let mut parameters = self.parameters.clone();
        parameters.bias_q24 = bias;
        Self::new(self.binding.clone(), parameters).map_err(SequenceHeadBiasErrorV1::InvalidHead)
    }

    /// Exact squared L2 norm of all 4*width projection coefficients plus bias,
    /// in raw Q64 units. Each stored Q24 value is promoted exactly by 256 before
    /// squaring. No supplied denominator, floating arithmetic or epsilon is used.
    /// A zero head therefore returns zero. The current V3 maximum is
    /// (4*512 + 8*8)*2^64; checked operations retain an explicit overflow error.
    pub fn whole_head_squared_l2_raw_q64_v1(&self) -> Result<u128, SequenceHeadBiasErrorV1> {
        self.parameters
            .query_q24
            .iter()
            .chain(&self.parameters.key_q24)
            .chain(&self.parameters.value_q24)
            .chain(&self.parameters.local_q24)
            .chain(std::iter::once(&self.parameters.bias_q24))
            .try_fold(0_u128, |total, value| {
                let magnitude = (i128::from(*value) * 256).unsigned_abs();
                let square = magnitude
                    .checked_mul(magnitude)
                    .ok_or(SequenceHeadBiasErrorV1::Arithmetic)?;
                total
                    .checked_add(square)
                    .ok_or(SequenceHeadBiasErrorV1::Arithmetic)
            })
    }
}

#[cfg(test)]
#[path = "model_worker_sequence_bias_v1_tests.rs"]
mod tests;
