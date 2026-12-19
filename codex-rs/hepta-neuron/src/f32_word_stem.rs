//! Bounded F32-word conversion followed by the existing immutable Q24 stem.
//!
//! This layer proves only its own numeric transformation. Declared source and
//! producer digests, and Raw/Unit tags, are untrusted facts; no producer is
//! authenticated and no unit norm, calibration or production activation is
//! inferred. Callers must supply an actual frozen projector configuration.

use std::error::Error as StdError;
use std::fmt;
use std::sync::Arc;

use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::Digest32Builder;
use codex_hepta_types::StableId;

use crate::ModalityInputV1;
use crate::MultimodalStemError;
use crate::MultimodalStemOutputV1;
use crate::MultimodalStemProjectionV1;
use crate::MultimodalStemRequestV1;
use crate::canonical_multimodal_source_digest_v1;

/// Fixed order: text, image, audio, video. Each slot has a distinct manifest id.
pub const F32_WORD_STEM_SLOTS_V1: usize = 4;
pub const F32_WORD_STEM_INPUT_WIDTH_V1: usize = 768;
pub const F32_WORD_STEM_FEATURE_WIDTH_V1: usize = 20;
pub const F32_WORD_Q24_PROFILE_V1: &str =
    "ieee754-f32-bounded8-to-signed-q24-nearest-ties-even-v1";

/// Declared representation only: this layer neither normalizes nor verifies it.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum F32WordKindV1 {
    Raw,
    Unit,
}

/// One bounded slot. A missing slot has no hidden words or fabricated producer.
#[derive(Clone, Debug, Eq, PartialEq)]
pub enum F32WordSlotV1 {
    Missing,
    Present {
        modality_id: StableId,
        kind: F32WordKindV1,
        source_digest: Digest32,
        producer_digest: Digest32,
        words: Arc<[u32; F32_WORD_STEM_INPUT_WIDTH_V1]>,
    },
}

/// An explicit four-projector numeric profile; construction activates no owner.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct F32WordStemProfileV1 {
    projection: MultimodalStemProjectionV1,
    digest: Digest32,
}

impl F32WordStemProfileV1 {
    pub fn new(projection: MultimodalStemProjectionV1) -> Result<Self, F32WordStemErrorV1> {
        if projection.projectors().len() != F32_WORD_STEM_SLOTS_V1
            || projection.feature_width() != F32_WORD_STEM_FEATURE_WIDTH_V1
            || projection.projectors().iter().any(|p| {
                p.input_width() != F32_WORD_STEM_INPUT_WIDTH_V1 || p.output_width() != 4
            })
        {
            return Err(F32WordStemErrorV1::ProfileShape);
        }
        let digest = Digest32::of_parts(&[
            b"hepta.neuron.f32-word-stem.profile.v1",
            F32_WORD_Q24_PROFILE_V1.as_bytes(),
            b"text,image,audio,video;4x768-to-4x4-plus-missing4;stem-toward-zero",
            projection.manifest_digest().as_array(),
        ]);
        Ok(Self { projection, digest })
    }

    #[must_use]
    pub fn digest(&self) -> Digest32 {
        self.digest
    }

    /// The exact immutable weights, bias, ids and generation used by project().
    #[must_use]
    pub fn projection(&self) -> &MultimodalStemProjectionV1 {
        &self.projection
    }

    /// Borrowing retains the caller's original input on every error.
    /// No model, clock, budget, runtime receipt or journal is synthesized here.
    pub fn project(
        &self,
        slots: &[F32WordSlotV1; F32_WORD_STEM_SLOTS_V1],
    ) -> Result<F32WordStemOutputV1, F32WordStemErrorV1> {
        let mut inputs = Vec::with_capacity(F32_WORD_STEM_SLOTS_V1);
        let mut binding = Digest32Builder::default();
        binding.update(b"hepta.neuron.f32-word-stem.input.v1");
        binding.update(self.digest.as_array());
        for (index, (slot, projector)) in slots.iter().zip(self.projection.projectors()).enumerate() {
            binding.update(&(index as u32).to_be_bytes());
            let id = projector.modality_id().as_str().as_bytes();
            binding.update(&(id.len() as u32).to_be_bytes());
            binding.update(id);
            match slot {
                F32WordSlotV1::Missing => binding.update(&[0]),
                F32WordSlotV1::Present {
                    modality_id,
                    kind,
                    source_digest,
                    producer_digest,
                    words,
                } => {
                    if modality_id != projector.modality_id() {
                        return Err(F32WordStemErrorV1::SlotMismatch(index));
                    }
                    for (field, digest) in [
                        ("source", source_digest),
                        ("producer", producer_digest),
                    ] {
                        if digest.is_zero() {
                            return Err(F32WordStemErrorV1::EmptyDigest { slot: index, field });
                        }
                    }
                    binding.update(&[1]);
                    binding.update(&[match kind {
                        F32WordKindV1::Raw => 0,
                        F32WordKindV1::Unit => 1,
                    }]);
                    binding.update(source_digest.as_array());
                    binding.update(producer_digest.as_array());
                    let mut features_q24 = Vec::with_capacity(F32_WORD_STEM_INPUT_WIDTH_V1);
                    for word in words.iter().copied() {
                        features_q24.push(quantize_f32_word_q24_v1(word)?);
                        binding.update(&word.to_be_bytes());
                    }
                    inputs.push(ModalityInputV1 {
                        modality_id: modality_id.clone(),
                        features_q24,
                    });
                }
            }
        }
        let word_input_digest = binding.finish();
        // The legacy source digest binds Q24 vectors. Keep the additional
        // original-word binding distinct: two F32 inputs can quantize equally.
        let request = MultimodalStemRequestV1 {
            generation: self.projection.generation(),
            source_digest: canonical_multimodal_source_digest_v1(&inputs),
            modality_manifest_digest: self.projection.manifest_digest(),
            inputs,
        };
        let projected = self
            .projection
            .project(&request)
            .map_err(F32WordStemErrorV1::Stem)?;
        let result_digest = Digest32::of_parts(&[
            b"hepta.neuron.f32-word-stem.result.v1",
            self.digest.as_array(),
            word_input_digest.as_array(),
            projected.stem_digest().as_array(),
        ]);
        Ok(F32WordStemOutputV1 {
            profile: self.clone(),
            slots: Arc::new((*slots).clone()),
            word_input_digest,
            result_digest,
            projected,
        })
    }
}

/// Private fields prevent construction of a result without the real conversion
/// and stem call. Clones retain the full immutable words and projector facts.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct F32WordStemOutputV1 {
    profile: F32WordStemProfileV1,
    slots: Arc<[F32WordSlotV1; F32_WORD_STEM_SLOTS_V1]>,
    word_input_digest: Digest32,
    result_digest: Digest32,
    projected: MultimodalStemOutputV1,
}

impl F32WordStemOutputV1 {
    #[must_use]
    pub fn profile(&self) -> &F32WordStemProfileV1 {
        &self.profile
    }

    #[must_use]
    pub fn slots(&self) -> &[F32WordSlotV1; F32_WORD_STEM_SLOTS_V1] {
        &self.slots
    }

    #[must_use]
    pub fn word_input_digest(&self) -> Digest32 {
        self.word_input_digest
    }

    #[must_use]
    pub fn result_digest(&self) -> Digest32 {
        self.result_digest
    }

    #[must_use]
    pub fn stem_output(&self) -> &MultimodalStemOutputV1 {
        &self.projected
    }

    #[must_use]
    pub const fn authority(&self) -> AuthorityPosture {
        AuthorityPosture::DENY_ALL
    }
}

/// Exact IEEE-754 binary32 word -> signed Q24, nearest with even halfway ties.
/// Reject nonfinite and values outside [-8, 8] before rounding; never clamp.
/// Both zero signs and all subnormal values map to zero. No float is evaluated.
pub fn quantize_f32_word_q24_v1(word: u32) -> Result<i64, F32WordStemErrorV1> {
    let magnitude = word & 0x7fff_ffff;
    let exponent = magnitude >> 23;
    if exponent == 255 {
        return Err(F32WordStemErrorV1::NonFiniteWord(word));
    }
    if magnitude > 0x4100_0000 {
        return Err(F32WordStemErrorV1::WordOutOfRange(word));
    }
    // For a normal word x*2^24 = significand*2^(exponent-126).
    // exponent<102 is strictly below half a Q24 unit, including subnormals.
    if exponent < 102 {
        return Ok(0);
    }
    let significand = i64::from((magnitude & 0x007f_ffff) | 0x0080_0000);
    let rounded = if exponent >= 126 {
        significand << (exponent - 126)
    } else {
        let shift = 126 - exponent; // In 1..=24 after the admission above.
        let quotient = significand >> shift;
        let remainder = significand & ((1_i64 << shift) - 1);
        let half = 1_i64 << (shift - 1);
        quotient + i64::from(remainder > half || (remainder == half && quotient % 2 == 1))
    };
    Ok(if word & 0x8000_0000 == 0 { rounded } else { -rounded })
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum F32WordStemErrorV1 {
    ProfileShape,
    SlotMismatch(usize),
    EmptyDigest { slot: usize, field: &'static str },
    NonFiniteWord(u32),
    WordOutOfRange(u32),
    Stem(MultimodalStemError),
}

impl fmt::Display for F32WordStemErrorV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl StdError for F32WordStemErrorV1 {}

#[cfg(test)]
#[path = "f32_word_stem_tests.rs"]
mod tests;
