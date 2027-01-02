//! Full-byte request and reply for the independent one-edit Gaussian profile.
//!
//! These types bind a calculation. They do not authenticate a model, reachable
//! history, a current owner, the arithmetic producer, or an adoption decision.

use std::fmt;

use codex_hepta_types::Digest32;

use crate::GaussianPairwiseFrameErrorV1;
use crate::GaussianPairwiseFrameV1;

pub const GAUSSIAN_PRIOR_MIGRATION_INPUT_BYTES_V1: usize = 21_072;
pub const GAUSSIAN_PRIOR_MIGRATION_OUTPUT_BYTES_V1: usize = 17_648;
const MODEL_BYTES: usize = 1_712;
const OLD_MODEL_OFFSET: usize = 64;
const NEW_MODEL_OFFSET: usize = OLD_MODEL_OFFSET + MODEL_BYTES;
const OLD_FRAME_OFFSET: usize = NEW_MODEL_OFFSET + MODEL_BYTES;
const OUTPUT_FRAME_OFFSET: usize = 64;
const ONE: u64 = 0x3ff0_0000_0000_0000;
const HALF: u64 = 0x3fe0_0000_0000_0000;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum GaussianPriorMigrationErrorV1 {
    Length,
    Header,
    ModelBinding,
    DynamicsChanged,
    Generation,
    Frame(GaussianPairwiseFrameErrorV1),
    ReplyBinding,
}

impl fmt::Display for GaussianPriorMigrationErrorV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "Gaussian prior migration rejected: {self:?}")
    }
}

impl std::error::Error for GaussianPriorMigrationErrorV1 {}

/// Captured calculation identity. The observation clock is an original input
/// word; copying it does not establish a real clock domain or freshness.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct GaussianPriorMigrationIdentityV1 {
    pub input_digest: Digest32,
    pub old_model_digest: Digest32,
    pub new_model_digest: Digest32,
    pub old_frame_digest: Digest32,
    pub old_generation: u64,
    pub target_generation: u64,
    pub cursor: u64,
    pub observation_clock_micros: u64,
}

#[derive(Clone, Eq, PartialEq)]
pub struct GaussianPriorMigrationRequestV1 {
    bytes: Box<[u8]>,
    identity: GaussianPriorMigrationIdentityV1,
}

impl fmt::Debug for GaussianPriorMigrationRequestV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter
            .debug_struct("GaussianPriorMigrationRequestV1")
            .field("identity", &self.identity)
            .finish_non_exhaustive()
    }
}

impl GaussianPriorMigrationRequestV1 {
    /// Capture exact model and frame bytes without floating-point conversion.
    /// The HIA profile separately checks prior products, ratios, pairwise sums,
    /// full numeric model validity and all post-migration mass constraints.
    pub fn capture_numeric(
        old_model: &[u8],
        new_model: &[u8],
        previous: &GaussianPairwiseFrameV1,
        observation_clock_micros: u64,
        target_generation: u64,
    ) -> Result<Self, GaussianPriorMigrationErrorV1> {
        use GaussianPriorMigrationErrorV1 as Error;
        model_header(old_model)?;
        model_header(new_model)?;
        if previous.as_bytes()[32..64] != old_model[32..64]
            || (old_model != new_model && old_model[32..64] == new_model[32..64])
        {
            return Err(Error::ModelBinding);
        }
        if old_model[128..1184] != new_model[128..1184] {
            return Err(Error::DynamicsChanged);
        }
        if target_generation <= previous.generation() {
            return Err(Error::Generation);
        }
        if previous.sequence() != previous.cursor() {
            return Err(Error::Frame(GaussianPairwiseFrameErrorV1::Binding));
        }
        if previous.cursor() == 0
            && (previous.evidence_bits() != ONE
                || previous.forecast_before_observation_bits() != HALF)
        {
            return Err(Error::Frame(GaussianPairwiseFrameErrorV1::Binding));
        }
        let mut bytes = vec![0; GAUSSIAN_PRIOR_MIGRATION_INPUT_BYTES_V1];
        bytes[..8].copy_from_slice(b"GPEDIT01");
        for (offset, value) in [
            (8, 1),
            (16, observation_clock_micros),
            (24, target_generation),
            (32, 1),
        ] {
            bytes[offset..offset + 8].copy_from_slice(&value.to_le_bytes());
        }
        bytes[OLD_MODEL_OFFSET..NEW_MODEL_OFFSET].copy_from_slice(old_model);
        bytes[NEW_MODEL_OFFSET..OLD_FRAME_OFFSET].copy_from_slice(new_model);
        bytes[OLD_FRAME_OFFSET..].copy_from_slice(previous.as_bytes());
        let identity = GaussianPriorMigrationIdentityV1 {
            input_digest: Digest32::of_bytes(&bytes),
            old_model_digest: Digest32::of_bytes(old_model),
            new_model_digest: Digest32::of_bytes(new_model),
            old_frame_digest: previous.digest(),
            old_generation: previous.generation(),
            target_generation,
            cursor: previous.cursor(),
            observation_clock_micros,
        };
        Ok(Self {
            bytes: bytes.into_boxed_slice(),
            identity,
        })
    }

    /// Reconstruct the same bounded numeric request, with no owner provenance.
    pub fn decode_transport(bytes: &[u8]) -> Result<Self, GaussianPriorMigrationErrorV1> {
        use GaussianPriorMigrationErrorV1 as Error;
        if bytes.len() != GAUSSIAN_PRIOR_MIGRATION_INPUT_BYTES_V1 {
            return Err(Error::Length);
        }
        if &bytes[..8] != b"GPEDIT01"
            || word(bytes, 8) != 1
            || word(bytes, 32) != 1
            || [40, 48, 56]
                .into_iter()
                .any(|offset| word(bytes, offset) != 0)
        {
            return Err(Error::Header);
        }
        let previous = GaussianPairwiseFrameV1::decode_numeric(&bytes[OLD_FRAME_OFFSET..])
            .map_err(Error::Frame)?;
        let request = Self::capture_numeric(
            &bytes[OLD_MODEL_OFFSET..NEW_MODEL_OFFSET],
            &bytes[NEW_MODEL_OFFSET..OLD_FRAME_OFFSET],
            &previous,
            word(bytes, 16),
            word(bytes, 24),
        )?;
        if request.as_bytes() != bytes {
            return Err(Error::ModelBinding);
        }
        Ok(request)
    }

    pub fn as_bytes(&self) -> &[u8] {
        &self.bytes
    }

    pub fn identity(&self) -> &GaussianPriorMigrationIdentityV1 {
        &self.identity
    }

    /// Decode a normally returned complete numeric envelope. This preserves all
    /// bytes and allowed changes but does not recompute the migration arithmetic
    /// or turn a caller-supplied reply into a worker/adoption receipt.
    pub fn decode_output(
        &self,
        bytes: &[u8],
    ) -> Result<GaussianPriorMigrationReplyV1, GaussianPriorMigrationErrorV1> {
        use GaussianPriorMigrationErrorV1 as Error;
        if bytes.len() != GAUSSIAN_PRIOR_MIGRATION_OUTPUT_BYTES_V1 {
            return Err(Error::Length);
        }
        if &bytes[..8] != b"GPEOUT01"
            || word(bytes, 8) != 1
            || word(bytes, 48) != 1
            || word(bytes, 56) != 1
        {
            return Err(Error::Header);
        }
        if word(bytes, 16) != self.identity.observation_clock_micros
            || word(bytes, 24) != self.identity.old_generation
            || word(bytes, 32) != self.identity.target_generation
            || word(bytes, 40) != self.identity.cursor
        {
            return Err(Error::ReplyBinding);
        }
        let frame = GaussianPairwiseFrameV1::decode_numeric(&bytes[OUTPUT_FRAME_OFFSET..])
            .map_err(Error::Frame)?;
        let old_frame = &self.bytes[OLD_FRAME_OFFSET..];
        if frame.as_bytes()[32..64] != self.bytes[NEW_MODEL_OFFSET + 32..NEW_MODEL_OFFSET + 64]
            || frame.generation() != self.identity.target_generation
            || [0..32, 64..72, 80..128, 152..160]
                .into_iter()
                .any(|range| frame.as_bytes()[range.clone()] != old_frame[range])
        {
            return Err(Error::ReplyBinding);
        }
        if frame.cursor() == 0
            && (frame.evidence_bits() != ONE || frame.forecast_before_observation_bits() != HALF)
        {
            return Err(Error::ReplyBinding);
        }
        Ok(GaussianPriorMigrationReplyV1 {
            bytes: bytes.into(),
            frame,
            identity: self.identity.clone(),
        })
    }
}

#[derive(Clone, Eq, PartialEq)]
pub struct GaussianPriorMigrationReplyV1 {
    bytes: Box<[u8]>,
    frame: GaussianPairwiseFrameV1,
    identity: GaussianPriorMigrationIdentityV1,
}

impl fmt::Debug for GaussianPriorMigrationReplyV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter
            .debug_struct("GaussianPriorMigrationReplyV1")
            .field("identity", &self.identity)
            .field("reply_digest", &self.reply_digest())
            .finish_non_exhaustive()
    }
}

impl GaussianPriorMigrationReplyV1 {
    pub fn as_bytes(&self) -> &[u8] {
        &self.bytes
    }

    pub fn numeric_frame(&self) -> &GaussianPairwiseFrameV1 {
        &self.frame
    }

    pub fn identity(&self) -> &GaussianPriorMigrationIdentityV1 {
        &self.identity
    }

    pub fn reply_digest(&self) -> Digest32 {
        Digest32::of_bytes(&self.bytes)
    }

    pub fn verify_request(
        &self,
        request: &GaussianPriorMigrationRequestV1,
    ) -> Result<(), GaussianPriorMigrationErrorV1> {
        if self.identity != request.identity {
            return Err(GaussianPriorMigrationErrorV1::ReplyBinding);
        }
        Ok(())
    }
}

fn model_header(model: &[u8]) -> Result<(), GaussianPriorMigrationErrorV1> {
    use GaussianPriorMigrationErrorV1 as Error;
    if model.len() != MODEL_BYTES {
        return Err(Error::Length);
    }
    if &model[..8] != b"GPMODR00"
        || word(model, 8) != 1
        || word(model, 16) != 33
        || word(model, 24) != 64
        || [32..64, 64..96, 96..128]
            .into_iter()
            .any(|range| model[range].iter().all(|&byte| byte == 0))
    {
        return Err(Error::Header);
    }
    Ok(())
}

fn word(bytes: &[u8], offset: usize) -> u64 {
    let mut word = [0; 8];
    word.copy_from_slice(&bytes[offset..offset + 8]);
    u64::from_le_bytes(word)
}

#[cfg(test)]
#[path = "gaussian_prior_migration_tests.rs"]
mod tests;
