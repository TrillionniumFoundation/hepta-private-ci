//! Optional, deterministic postprocessing of already loaded Pen phase logits.
//! This module has no I/O, model parser, loader permissions or training path.

/// Exact model size for the HCSNPD01 Pen phase reader.
pub const MODEL_LEN: usize = 10_664;
pub const DESCRIPTOR_LEN: usize = 40;

const HEADER: [u8; 8] = [b'H', b'T', b'C', b'1', 10, 3, 1, 1];

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum TailError {
    DescriptorSize,
    UnsupportedDescriptor,
    ModelSize,
    ModelIdentity,
    NonFiniteScore,
}

/// Serialize an optional policy for the full model represented by this digest.
/// The digest is an identifier. Its provenance is a responsibility of the caller.
pub fn descriptor(model_sha256: [u8; 32]) -> [u8; DESCRIPTOR_LEN] {
    let mut result = [0; DESCRIPTOR_LEN];
    result[..8].copy_from_slice(&HEADER);
    result[8..].copy_from_slice(&model_sha256);
    result
}

/// Keep a binding with its verified native reader and drop both on version change.
#[derive(Debug)]
pub struct TailV1 {
    model_sha256: [u8; 32],
}

impl TailV1 {
    /// Call after successfully loading the same model with its expected digest.
    /// No digest calculation or policy approval is performed here.
    pub fn bind(
        policy: &[u8],
        model_len: usize,
        verified_sha256: [u8; 32],
    ) -> Result<Self, TailError> {
        if policy.len() != DESCRIPTOR_LEN {
            return Err(TailError::DescriptorSize);
        }
        if policy[..8] != HEADER {
            return Err(TailError::UnsupportedDescriptor);
        }
        if model_len != MODEL_LEN {
            return Err(TailError::ModelSize);
        }
        if policy[8..] != verified_sha256 {
            return Err(TailError::ModelIdentity);
        }
        Ok(Self {
            model_sha256: verified_sha256,
        })
    }

    pub fn model_sha256(&self) -> [u8; 32] {
        self.model_sha256
    }

    /// Apply once to unmodified native scores. Retain class and other metadata.
    /// The new ten scores stay in class order at binary64 precision.
    pub fn apply(&self, scores: [f32; 10]) -> Result<[f64; 10], TailError> {
        if !scores.iter().all(|value| value.is_finite()) {
            return Err(TailError::NonFiniteScore);
        }
        let raw = scores.map(f64::from);
        let mut ordered = raw;
        ordered.sort_unstable_by(f64::total_cmp);
        let third = ordered[7];
        Ok(raw.map(|score| score - (third - score).clamp(0.0, 1.0)))
    }
}

#[cfg(test)]
#[path = "tail_v1_tests.rs"]
mod tests;
