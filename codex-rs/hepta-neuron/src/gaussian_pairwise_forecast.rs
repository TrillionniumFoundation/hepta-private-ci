//! Byte-preserving request and result for the read-only Gaussian forecast.
//!
//! A numeric frame is not an admitted Cell checkpoint. These types bind the
//! complete model and state supplied to the calculation, without authenticating
//! either, establishing currentness, or authorizing an action or state commit.

use std::fmt;

use codex_hepta_types::Digest32;

use crate::GAUSSIAN_PAIRWISE_FRAME_BYTES_V1;
use crate::GaussianPairwiseFrameErrorV1;
use crate::GaussianPairwiseFrameV1;

pub const GAUSSIAN_PAIRWISE_FORECAST_INPUT_BYTES_V1: usize = 19_328;
pub const GAUSSIAN_PAIRWISE_FORECAST_OUTPUT_BYTES_V1: usize = 8;
const MODEL_BYTES: usize = 1_712;
const MODEL_OFFSET: usize = 32;
const STATE_OFFSET: usize = MODEL_OFFSET + MODEL_BYTES;
const ONE: u64 = 0x3ff0_0000_0000_0000;

/// Exact calculation identity. The opaque model tag is deliberately not used
/// as the full model identity, and the observation cursor is not the sequence.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct GaussianPairwiseForecastIdentityV1 {
    pub request_digest: Digest32,
    pub full_model_digest: Digest32,
    pub frame_digest: Digest32,
    pub cursor: u64,
    pub generation: u64,
    pub sequence: u64,
}

/// Immutable captured input with no observation, control update, or permit.
#[derive(Clone, Eq, PartialEq)]
pub struct GaussianPairwiseForecastRequestV1 {
    bytes: Box<[u8]>,
    identity: GaussianPairwiseForecastIdentityV1,
}

impl fmt::Debug for GaussianPairwiseForecastRequestV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter
            .debug_struct("GaussianPairwiseForecastRequestV1")
            .field("identity", &self.identity)
            .finish_non_exhaustive()
    }
}

impl GaussianPairwiseForecastRequestV1 {
    /// Capture all 1,712 model bytes and all 17,584 state bytes. The caller must
    /// separately prove that this is the original owner's current model/state.
    /// Cursor 64 remains valid: forecasting observation 65 does not consume it.
    pub fn capture(
        model: &[u8],
        frame: &GaussianPairwiseFrameV1,
    ) -> Result<Self, GaussianPairwiseFrameErrorV1> {
        use GaussianPairwiseFrameErrorV1 as Error;
        if model.len() != MODEL_BYTES {
            return Err(Error::Length);
        }
        if &model[..8] != b"GPMODR00"
            || word(model, 8) != 1
            || word(model, 16) != 33
            || word(model, 24) != 64
        {
            return Err(Error::Header);
        }
        if model[32..64] != frame.as_bytes()[32..64] {
            return Err(Error::Binding);
        }
        let mut bytes = vec![0; GAUSSIAN_PAIRWISE_FORECAST_INPUT_BYTES_V1];
        bytes[..8].copy_from_slice(b"GPFCRV1\0");
        bytes[8..16].copy_from_slice(&1_u64.to_le_bytes());
        bytes[MODEL_OFFSET..STATE_OFFSET].copy_from_slice(model);
        bytes[STATE_OFFSET..].copy_from_slice(frame.as_bytes());
        let identity = GaussianPairwiseForecastIdentityV1 {
            request_digest: Digest32::of_bytes(&bytes),
            full_model_digest: Digest32::of_bytes(model),
            frame_digest: frame.digest(),
            cursor: frame.cursor(),
            generation: frame.generation(),
            sequence: frame.sequence(),
        };
        Ok(Self {
            bytes: bytes.into_boxed_slice(),
            identity,
        })
    }

    /// Decode the exact transport format before a native call. Model numeric
    /// bounds and the fixed-tree state sum are additionally checked by HIA.
    pub fn decode_transport(bytes: &[u8]) -> Result<Self, GaussianPairwiseFrameErrorV1> {
        use GaussianPairwiseFrameErrorV1 as Error;
        if bytes.len() != GAUSSIAN_PAIRWISE_FORECAST_INPUT_BYTES_V1 {
            return Err(Error::Length);
        }
        if &bytes[..8] != b"GPFCRV1\0" || word(bytes, 8) != 1 || bytes[16..MODEL_OFFSET] != [0; 16]
        {
            return Err(Error::Header);
        }
        let frame = GaussianPairwiseFrameV1::decode_numeric(
            &bytes[STATE_OFFSET..STATE_OFFSET + GAUSSIAN_PAIRWISE_FRAME_BYTES_V1],
        )?;
        Self::capture(&bytes[MODEL_OFFSET..STATE_OFFSET], &frame)
    }

    pub fn as_bytes(&self) -> &[u8] {
        &self.bytes
    }

    pub fn identity(&self) -> &GaussianPairwiseForecastIdentityV1 {
        &self.identity
    }

    /// Bind normally returned complete bytes to this exact captured request.
    /// This parser does not attest that a native process actually produced them.
    pub fn decode_output(
        &self,
        bytes: &[u8],
    ) -> Result<GaussianPairwiseForecastV1, GaussianPairwiseFrameErrorV1> {
        if bytes.len() != GAUSSIAN_PAIRWISE_FORECAST_OUTPUT_BYTES_V1 {
            return Err(GaussianPairwiseFrameErrorV1::Length);
        }
        let probability_bits = word(bytes, 0);
        if !((1_u64 << 52)..=ONE).contains(&probability_bits) {
            return Err(GaussianPairwiseFrameErrorV1::Numeric);
        }
        Ok(GaussianPairwiseForecastV1 {
            identity: self.identity.clone(),
            probability_bits,
        })
    }
}

/// The next positive-observation probability at the captured cursor, before any
/// new observation. It is neither the frame's previous forecast nor an action.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct GaussianPairwiseForecastV1 {
    identity: GaussianPairwiseForecastIdentityV1,
    probability_bits: u64,
}

impl GaussianPairwiseForecastV1 {
    pub fn identity(&self) -> &GaussianPairwiseForecastIdentityV1 {
        &self.identity
    }

    pub fn positive_probability_bits(&self) -> u64 {
        self.probability_bits
    }

    pub fn as_bytes(&self) -> [u8; GAUSSIAN_PAIRWISE_FORECAST_OUTPUT_BYTES_V1] {
        self.probability_bits.to_le_bytes()
    }

    /// Reject a result retained from a different complete request. Matching is
    /// necessary for the future owner boundary, but grants no current-use right.
    pub fn verify_request(
        &self,
        request: &GaussianPairwiseForecastRequestV1,
    ) -> Result<(), GaussianPairwiseFrameErrorV1> {
        if self.identity != request.identity {
            return Err(GaussianPairwiseFrameErrorV1::Binding);
        }
        Ok(())
    }
}

fn word(bytes: &[u8], offset: usize) -> u64 {
    let mut value = [0; 8];
    value.copy_from_slice(&bytes[offset..offset + 8]);
    u64::from_le_bytes(value)
}

#[cfg(test)]
#[path = "gaussian_pairwise_forecast_tests.rs"]
mod tests;
