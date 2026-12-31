//! Actual bounded Q24 affine computation, distinct from recurrent HCSN.
//!
//! For each row |bias| + sum |weight| <= Q. With |input| <= Q, its exact
//! i128 numerator is at most Q^2 in magnitude. Rounding that numerator/Q
//! nearest-even therefore stays in [-Q,Q]; neither saturation nor clipping
//! is needed. Prediction is an explicit fixed zero baseline, not a learned head.

use std::sync::Arc;

use codex_hepta_types::Digest32;

use crate::HcsnNumeric32ProfileV1;
use crate::HcsnNumericIngressErrorV1;

const Q: i64 = 1 << 24;

/// Frozen complete 32x32 weights and 32 biases with registered source/target
/// normalization. Construction binds data only; it does not adopt or authorize.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct HcsnQ24Affine32V1 {
    input: HcsnNumeric32ProfileV1,
    output: HcsnNumeric32ProfileV1,
    weights: Arc<[i64]>,
    bias: Arc<[i64]>,
    weights_digest: Digest32,
    head_digest: Digest32,
}

impl HcsnQ24Affine32V1 {
    pub fn new(
        input: HcsnNumeric32ProfileV1,
        output: HcsnNumeric32ProfileV1,
        weights: Vec<i64>,
        bias: Vec<i64>,
    ) -> Result<Self, HcsnNumericIngressErrorV1> {
        if weights.len() != 1024
            || bias.len() != 32
            || weights
                .iter()
                .chain(&bias)
                .any(|value| !(-Q..=Q).contains(value))
            || weights.chunks_exact(32).zip(&bias).any(|(row, b)| {
                i128::from(b.abs()) + row.iter().map(|w| i128::from(w.abs())).sum::<i128>()
                    > i128::from(Q)
            })
        {
            return Err(HcsnNumericIngressErrorV1::ProfileMismatch);
        }
        let mut bytes = b"hepta.hcsn.numeric-affine32.complete-q24-weights.v1\0".to_vec();
        for value in weights.iter().chain(&bias) {
            bytes.extend_from_slice(&value.to_be_bytes());
        }
        let weights_digest = Digest32::of_bytes(&bytes);
        let head_digest = Digest32::of_parts(&[
            b"hepta.hcsn.numeric-affine32.head.v1\0",
            weights_digest.as_array(), input.digest().as_array(), output.digest().as_array(),
            b"32x32;bias-inside-i128-sum;nearest-even;row-l1<=Q;input-output-box1;prediction32=fixed-zero",
        ]);
        Ok(Self {
            input,
            output,
            weights: Arc::from(weights),
            bias: Arc::from(bias),
            weights_digest,
            head_digest,
        })
    }

    pub fn input_profile(&self) -> &HcsnNumeric32ProfileV1 {
        &self.input
    }
    pub fn output_profile(&self) -> &HcsnNumeric32ProfileV1 {
        &self.output
    }
    pub fn weights_digest(&self) -> Digest32 {
        self.weights_digest
    }
    pub fn head_digest(&self) -> Digest32 {
        self.head_digest
    }

    /// Bounded scalar CPU arithmetic: 1024 logical products and 32 roundings.
    /// The returned array uses stack storage. This pure mechanism grants no
    /// permission for a model invocation; the provider enters via FinalUse.
    pub fn project(&self, input: &[i64]) -> Result<[i64; 32], HcsnNumericIngressErrorV1> {
        if input.len() != 32 || input.iter().any(|value| !(-Q..=Q).contains(value)) {
            return Err(HcsnNumericIngressErrorV1::InvalidEvent);
        }
        let mut output = [0; 32];
        for ((row, bias), slot) in self
            .weights
            .chunks_exact(32)
            .zip(self.bias.iter())
            .zip(&mut output)
        {
            let sum = row.iter().zip(input).fold(
                i128::from(*bias) * i128::from(Q),
                |total, (weight, value)| total + i128::from(*weight) * i128::from(*value),
            );
            let magnitude = sum.unsigned_abs();
            let whole = magnitude >> 24;
            let fraction = magnitude & (Q as u128 - 1);
            let increment =
                fraction > Q as u128 / 2 || (fraction == Q as u128 / 2 && whole & 1 == 1);
            let rounded = (whole + u128::from(increment)) as i64;
            *slot = if sum < 0 { -rounded } else { rounded };
        }
        Ok(output)
    }
}
