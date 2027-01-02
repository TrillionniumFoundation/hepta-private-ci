//! Exact Gaussian pairwise frame codec and packed native request boundary.
//!
//! Parsing establishes bounded numeric structure, not reachable history, a
//! current Cell owner, model authenticity, or permission to commit a checkpoint.
//! The 2,178 masses are separate from the existing small Q24 signal ports.

use std::fmt;

use codex_hepta_types::Digest32;

pub const GAUSSIAN_PAIRWISE_FRAME_BYTES_V1: usize = 17_584;
pub const GAUSSIAN_PAIRWISE_MASS_COUNT_V1: usize = 2_178;
const MODEL_BYTES: usize = 1_712;
const CONTROL_BYTES: usize = 128;
const HEADER_BYTES: usize = 32;
const STATE_OFFSET: usize = HEADER_BYTES + MODEL_BYTES + CONTROL_BYTES;
const ONE: u64 = 0x3ff0_0000_0000_0000;
const HALF: u64 = 0x3fe0_0000_0000_0000;

/// A numeric/encoding rejection. No variant authorizes replay or a new dispatch.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum GaussianPairwiseFrameErrorV1 {
    Length,
    Header,
    Cursor,
    Numeric,
    Binding,
    Exhausted,
}

impl fmt::Display for GaussianPairwiseFrameErrorV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "Gaussian pairwise frame rejected: {self:?}")
    }
}

impl std::error::Error for GaussianPairwiseFrameErrorV1 {}

/// Complete byte-preserving numeric state, including every binary64 mass.
/// This is a checkpoint *format*, not an admitted `CellCheckpointV1` or owner.
#[derive(Clone, Eq, PartialEq)]
pub struct GaussianPairwiseFrameV1 {
    bytes: Box<[u8]>,
}

impl fmt::Debug for GaussianPairwiseFrameV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter
            .debug_struct("GaussianPairwiseFrameV1")
            .field("cursor", &self.cursor())
            .field("generation", &self.generation())
            .field("sequence", &self.sequence())
            .field("digest", &self.digest())
            .finish_non_exhaustive()
    }
}

impl GaussianPairwiseFrameV1 {
    /// Decode exact bytes without floating-point conversion or normalization.
    /// Native transition validation additionally checks the fixed-tree mass sum;
    /// only the original owner and retained history establish currentness.
    pub fn decode_numeric(bytes: &[u8]) -> Result<Self, GaussianPairwiseFrameErrorV1> {
        use GaussianPairwiseFrameErrorV1 as Error;
        if bytes.len() != GAUSSIAN_PAIRWISE_FRAME_BYTES_V1 {
            return Err(Error::Length);
        }
        if &bytes[..8] != b"GPSTATR0"
            || word(bytes, 8) != 1
            || word(bytes, 24) != 64
            || word(bytes, 120) != 1
            || word(bytes, 152) != 0
        {
            return Err(Error::Header);
        }
        let cursor = word(bytes, 16);
        if cursor > 64 || (cursor < 64 && word(bytes, 64) >> cursor != 0) {
            return Err(Error::Cursor);
        }
        let low = (959 - 14 * cursor) << 52;
        if bytes[160..]
            .chunks_exact(8)
            .any(|mass| !(low..=ONE).contains(&word(mass, 0)))
            || [128, 136]
                .into_iter()
                .any(|offset| !((1 << 52)..=ONE + 16_384).contains(&word(bytes, offset)))
            || !(0x3d70_0000_0000_0000..=0x40a0_0000_0000_0000).contains(&word(bytes, 144))
        {
            return Err(Error::Numeric);
        }
        Ok(Self {
            bytes: bytes.into(),
        })
    }

    pub fn as_bytes(&self) -> &[u8] {
        &self.bytes
    }

    pub fn digest(&self) -> Digest32 {
        Digest32::of_bytes(&self.bytes)
    }

    pub fn cursor(&self) -> u64 {
        word(&self.bytes, 16)
    }

    pub fn generation(&self) -> u64 {
        word(&self.bytes, 72)
    }

    pub fn sequence(&self) -> u64 {
        word(&self.bytes, 80)
    }

    /// Latest observation conditional normalizer, or 1 for the seed.
    /// This is not cumulative history evidence; retain its cumulative product separately.
    pub fn evidence_bits(&self) -> u64 {
        word(&self.bytes, 128)
    }

    /// Prediction immediately before this frame's most recent observation.
    /// At cursor zero this is the genesis value; it is not a T=64 next forecast.
    pub fn forecast_before_observation_bits(&self) -> u64 {
        word(&self.bytes, 136)
    }

    pub fn mass_bits(&self) -> impl ExactSizeIterator<Item = u64> + '_ {
        self.bytes[160..].chunks_exact(8).map(|mass| word(mass, 0))
    }
}

/// A single bounded binary observation, never an arbitrary Q24 state vector.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum GaussianPairwiseObservationV1 {
    Negative,
    Positive,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
enum Transition {
    Seed,
    Step { history: u64, prior_sum: u64 },
}

/// A captured request with immutable original input bytes. It carries no permit.
#[derive(Clone, Eq, PartialEq)]
pub struct GaussianPairwiseRequestV1 {
    bytes: Box<[u8]>,
    transition: Transition,
}

impl fmt::Debug for GaussianPairwiseRequestV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter
            .debug_struct("GaussianPairwiseRequestV1")
            .field("bytes", &self.bytes.len())
            .field("digest", &Digest32::of_bytes(&self.bytes))
            .field("transition", &self.transition)
            .finish()
    }
}

impl GaussianPairwiseRequestV1 {
    /// Largest complete packed request accepted by the isolated worker.
    pub const MAX_TRANSPORT_BYTES: usize = STATE_OFFSET + GAUSSIAN_PAIRWISE_FRAME_BYTES_V1;

    /// Reconstruct a bounded request from untrusted transport bytes, then check
    /// every original byte. This grants no model, history or owner authority.
    pub fn decode_transport(bytes: &[u8]) -> Result<Self, GaussianPairwiseFrameErrorV1> {
        use GaussianPairwiseFrameErrorV1 as Error;
        if bytes.len() != STATE_OFFSET && bytes.len() != Self::MAX_TRANSPORT_BYTES {
            return Err(Error::Length);
        }
        let model = &bytes[HEADER_BYTES..HEADER_BYTES + MODEL_BYTES];
        let control = HEADER_BYTES + MODEL_BYTES;
        let request = match (word(bytes, 16), bytes.len()) {
            (0, STATE_OFFSET) => Self::seed(model, word(bytes, control + 32))?,
            (1, Self::MAX_TRANSPORT_BYTES) => {
                let previous = GaussianPairwiseFrameV1::decode_numeric(&bytes[STATE_OFFSET..])?;
                let observation = match word(bytes, control + 24) {
                    0 => GaussianPairwiseObservationV1::Negative,
                    1 => GaussianPairwiseObservationV1::Positive,
                    _ => return Err(Error::Header),
                };
                Self::step(model, &previous, observation)?
            }
            _ => return Err(Error::Header),
        };
        if request.as_bytes() != bytes {
            return Err(Error::Binding);
        }
        Ok(request)
    }

    /// The caller must authenticate the complete model and rule bytes upstream.
    pub fn seed(model: &[u8], generation: u64) -> Result<Self, GaussianPairwiseFrameErrorV1> {
        let bytes = request(
            model, /*operation*/ 0, /*cursor*/ 0, /*observation*/ 2, generation,
            /*sequence*/ 0,
        )?;
        Ok(Self {
            bytes: bytes.into_boxed_slice(),
            transition: Transition::Seed,
        })
    }

    /// Capture the complete previous frame and derive its full identity here.
    /// The live owner must still compare this input at the final commit boundary.
    pub fn step(
        model: &[u8],
        previous: &GaussianPairwiseFrameV1,
        observation: GaussianPairwiseObservationV1,
    ) -> Result<Self, GaussianPairwiseFrameErrorV1> {
        if previous.cursor() == 64 || previous.sequence() == u64::MAX {
            return Err(GaussianPairwiseFrameErrorV1::Exhausted);
        }
        let bit = match observation {
            GaussianPairwiseObservationV1::Negative => 0,
            GaussianPairwiseObservationV1::Positive => 1,
        };
        let mut bytes = request(
            model,
            /*operation*/ 1,
            previous.cursor(),
            bit,
            previous.generation(),
            previous.sequence(),
        )?;
        if bytes[64..96] != previous.bytes[32..64] {
            return Err(GaussianPairwiseFrameErrorV1::Binding);
        }
        let control = HEADER_BYTES + MODEL_BYTES;
        bytes[control + 80..control + 112].copy_from_slice(previous.digest().as_array());
        bytes.extend_from_slice(previous.as_bytes());
        Ok(Self {
            bytes: bytes.into_boxed_slice(),
            transition: Transition::Step {
                history: word(previous.as_bytes(), 64) | (bit << previous.cursor()),
                prior_sum: word(previous.as_bytes(), 144),
            },
        })
    }

    pub fn as_bytes(&self) -> &[u8] {
        &self.bytes
    }

    /// Decode only after an independently observed normal native success/length.
    /// This does not synthesize an execution receipt or authenticate the sender.
    pub fn decode_output(
        &self,
        bytes: &[u8],
    ) -> Result<GaussianPairwiseFrameV1, GaussianPairwiseFrameErrorV1> {
        let frame = GaussianPairwiseFrameV1::decode_numeric(bytes)?;
        let control = HEADER_BYTES + MODEL_BYTES;
        let (cursor, sequence, history) = match self.transition {
            Transition::Seed => (0, 0, 0),
            Transition::Step { history, .. } => (
                word(&self.bytes, control + 16) + 1,
                word(&self.bytes, control + 40) + 1,
                history,
            ),
        };
        if frame.bytes[32..64] != self.bytes[64..96]
            || frame.cursor() != cursor
            || frame.generation() != word(&self.bytes, control + 32)
            || frame.sequence() != sequence
            || word(&frame.bytes, 64) != history
            || frame.bytes[88..120] != self.bytes[control + 80..control + 112]
        {
            return Err(GaussianPairwiseFrameErrorV1::Binding);
        }
        match self.transition {
            Transition::Seed
                if frame.evidence_bits() != ONE
                    || frame.forecast_before_observation_bits() != HALF =>
            {
                return Err(GaussianPairwiseFrameErrorV1::Binding);
            }
            Transition::Step { prior_sum, .. } if word(&frame.bytes, 144) != prior_sum => {
                return Err(GaussianPairwiseFrameErrorV1::Binding);
            }
            Transition::Seed | Transition::Step { .. } => {}
        }
        Ok(frame)
    }
}

fn request(
    model: &[u8],
    operation: u64,
    cursor: u64,
    observation: u64,
    generation: u64,
    sequence: u64,
) -> Result<Vec<u8>, GaussianPairwiseFrameErrorV1> {
    if model.len() != MODEL_BYTES {
        return Err(GaussianPairwiseFrameErrorV1::Length);
    }
    if &model[..8] != b"GPMODR00"
        || word(model, 8) != 1
        || word(model, 16) != 33
        || word(model, 24) != 64
    {
        return Err(GaussianPairwiseFrameErrorV1::Header);
    }
    let mut bytes = vec![0; STATE_OFFSET];
    bytes[..8].copy_from_slice(b"GPACKV1\0");
    bytes[8..16].copy_from_slice(&1_u64.to_le_bytes());
    bytes[16..24].copy_from_slice(&operation.to_le_bytes());
    bytes[HEADER_BYTES..HEADER_BYTES + MODEL_BYTES].copy_from_slice(model);
    let control = HEADER_BYTES + MODEL_BYTES;
    bytes[control..control + 8].copy_from_slice(b"GPOBSR00");
    for (offset, value) in [
        (8, 1),
        (16, cursor),
        (24, observation),
        (32, generation),
        (40, sequence),
    ] {
        bytes[control + offset..control + offset + 8].copy_from_slice(&value.to_le_bytes());
    }
    bytes[control + 48..control + 80].copy_from_slice(&model[32..64]);
    Ok(bytes)
}

fn word(bytes: &[u8], offset: usize) -> u64 {
    let mut value = [0; 8];
    value.copy_from_slice(&bytes[offset..offset + 8]);
    u64::from_le_bytes(value)
}

#[cfg(test)]
#[path = "gaussian_pairwise_frame_tests.rs"]
mod tests;
