//! Named F32LE vectors entering the existing Q24 stem and shared Encoder.
//!
//! This seam converts every declared coordinate without clipping, rescaling,
//! normalization, flattening, or choosing projector weights. A nonzero model
//! and tensor-contract digest identifies the caller's already admitted source.
//! Their truth and the Encoder's learned compatibility remain external claims.

use std::error::Error as StdError;
use std::fmt;

use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;

use crate::F32Q24InputError;
use crate::ModalityInputV1;
use crate::MultimodalSharedFeatureBatchV1;
use crate::MultimodalStemError;
use crate::MultimodalStemOutputV1;
use crate::MultimodalStemProjectionV1;
use crate::MultimodalStemRequestV1;
use crate::SharedEncoderDriver;
use crate::SharedEncoderError;
use crate::SharedEncoderOwnerV1;
use crate::canonical_multimodal_source_digest_v1;
use crate::encode_multimodal_for_cells_v1;
#[cfg(any(not(feature = "hia-native"), test))]
use crate::f32_word_to_q24_v1;

#[cfg(feature = "hia-native")]
#[path = "multimodal_f32_input_native.rs"]
mod native;

/// Tensor semantics for one stem slot. Specs follow the stem's manifest order.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ModalityF32SpecV1 {
    pub modality_id: StableId,
    pub tensor_id: StableId,
}

/// One named rank-one tensor. Wire values are explicitly IEEE binary32 LE.
///
/// Names, shape, and bytes come from the source contract. Bytes cannot prove
/// their own endianness or semantic origin; external artifact pins bind both.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ModalityF32InputV1<'a> {
    pub modality_id: &'a StableId,
    pub tensor_id: &'a StableId,
    pub shape: &'a [usize],
    pub values_f32le: &'a [u8],
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct MultimodalF32RequestV1<'a> {
    pub generation: Generation,
    pub source_model_digest: Digest32,
    pub source_contract_digest: Digest32,
    pub inputs: &'a [ModalityF32InputV1<'a>],
}

/// Immutable source/layout/target binding. It does not create trained weights.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct MultimodalF32BindingV1 {
    generation: Generation,
    source_model_digest: Digest32,
    source_contract_digest: Digest32,
    encoder_digest: Digest32,
    stem_manifest_digest: Digest32,
    specs: Vec<ModalityF32SpecV1>,
    binding_digest: Digest32,
}

/// Validated original F32 provenance plus the existing immutable stem output.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct MultimodalF32StemV1 {
    input_binding_digest: Digest32,
    f32_source_digest: Digest32,
    stem: MultimodalStemOutputV1,
}

impl MultimodalF32StemV1 {
    #[must_use]
    pub fn input_binding_digest(&self) -> Digest32 {
        self.input_binding_digest
    }

    #[must_use]
    pub fn f32_source_digest(&self) -> Digest32 {
        self.f32_source_digest
    }

    #[must_use]
    pub fn stem(&self) -> &MultimodalStemOutputV1 {
        &self.stem
    }
}

/// One accepted driver return, including raw-word and quantized provenance.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct MultimodalF32SharedBatchV1 {
    input: MultimodalF32StemV1,
    batch: MultimodalSharedFeatureBatchV1,
    binding_digest: Digest32,
}

impl MultimodalF32SharedBatchV1 {
    #[must_use]
    pub fn input(&self) -> &MultimodalF32StemV1 {
        &self.input
    }

    #[must_use]
    pub fn batch(&self) -> &MultimodalSharedFeatureBatchV1 {
        &self.batch
    }

    #[must_use]
    pub fn binding_digest(&self) -> Digest32 {
        self.binding_digest
    }
}

impl MultimodalF32BindingV1 {
    pub fn new(
        stem: &MultimodalStemProjectionV1,
        source_model_digest: Digest32,
        source_contract_digest: Digest32,
        encoder_digest: Digest32,
        specs: Vec<ModalityF32SpecV1>,
    ) -> Result<Self, MultimodalF32Error> {
        for (name, digest) in [
            ("source model", source_model_digest),
            ("source contract", source_contract_digest),
            ("encoder", encoder_digest),
        ] {
            if digest.is_zero() {
                return Err(MultimodalF32Error::EmptyDigest(name));
            }
        }
        if specs.len() != stem.projectors().len()
            || specs
                .iter()
                .zip(stem.projectors())
                .any(|(spec, projector)| spec.modality_id != *projector.modality_id())
        {
            return Err(MultimodalF32Error::SpecOrderMismatch);
        }
        let mut bytes = b"hepta.neuron.multimodal-f32le.binding.v1\0".to_vec();
        bytes.extend_from_slice(&stem.generation().get().to_be_bytes());
        for digest in [
            source_model_digest,
            source_contract_digest,
            encoder_digest,
            stem.manifest_digest(),
        ] {
            bytes.extend_from_slice(digest.as_array());
        }
        bytes.extend_from_slice(&(specs.len() as u64).to_be_bytes());
        for (spec, projector) in specs.iter().zip(stem.projectors()) {
            push_id(&mut bytes, &spec.modality_id);
            push_id(&mut bytes, &spec.tensor_id);
            bytes.extend_from_slice(&(projector.input_width() as u64).to_be_bytes());
        }
        Ok(Self {
            generation: stem.generation(),
            source_model_digest,
            source_contract_digest,
            encoder_digest,
            stem_manifest_digest: stem.manifest_digest(),
            specs,
            binding_digest: Digest32::of_bytes(&bytes),
        })
    }

    #[must_use]
    pub fn binding_digest(&self) -> Digest32 {
        self.binding_digest
    }

    /// Convert all present vectors, then use the unchanged stem implementation.
    ///
    /// Inputs may arrive in any order; ids determine their slots. Missing
    /// modalities keep the original zero projections and appended Q24 masks.
    /// The stem keeps its existing truncating affine arithmetic and all caps.
    pub fn project(
        &self,
        stem: &MultimodalStemProjectionV1,
        request: &MultimodalF32RequestV1<'_>,
    ) -> Result<MultimodalF32StemV1, MultimodalF32Error> {
        if request.generation != self.generation || stem.generation() != self.generation {
            return Err(MultimodalF32Error::BindingMismatch("generation"));
        }
        if request.source_model_digest != self.source_model_digest {
            return Err(MultimodalF32Error::BindingMismatch("source model"));
        }
        if request.source_contract_digest != self.source_contract_digest {
            return Err(MultimodalF32Error::BindingMismatch("source contract"));
        }
        if stem.manifest_digest() != self.stem_manifest_digest {
            return Err(MultimodalF32Error::BindingMismatch("stem manifest"));
        }
        if request.inputs.is_empty() || request.inputs.len() > self.specs.len() {
            return Err(MultimodalF32Error::InputCount(request.inputs.len()));
        }
        let mut converted = Vec::with_capacity(request.inputs.len());
        for input in request.inputs {
            let Some(slot) = self
                .specs
                .iter()
                .position(|s| &s.modality_id == input.modality_id)
            else {
                return Err(MultimodalF32Error::UnknownModality(
                    input.modality_id.to_string(),
                ));
            };
            if converted
                .iter()
                .any(|item: &ModalityInputV1| &item.modality_id == input.modality_id)
            {
                return Err(MultimodalF32Error::DuplicateModality(
                    input.modality_id.to_string(),
                ));
            }
            if input.tensor_id != &self.specs[slot].tensor_id {
                return Err(MultimodalF32Error::TensorMismatch(
                    input.modality_id.to_string(),
                ));
            }
            let width = stem.projectors()[slot].input_width();
            if input.shape != [width].as_slice() {
                return Err(MultimodalF32Error::ShapeMismatch {
                    modality: input.modality_id.to_string(),
                    expected_width: width,
                });
            }
            let expected_bytes = width * 4;
            if input.values_f32le.len() != expected_bytes {
                return Err(MultimodalF32Error::ByteLengthMismatch {
                    modality: input.modality_id.to_string(),
                    expected: expected_bytes,
                    actual: input.values_f32le.len(),
                });
            }
            #[cfg(feature = "hia-native")]
            let features_q24 = native::convert(input)?;
            #[cfg(not(feature = "hia-native"))]
            let features_q24 = {
                let mut features_q24 = Vec::with_capacity(width);
                for (coordinate, chunk) in input.values_f32le.chunks_exact(4).enumerate() {
                    let word = u32::from_le_bytes([chunk[0], chunk[1], chunk[2], chunk[3]]);
                    let value =
                        f32_word_to_q24_v1(word).map_err(|cause| MultimodalF32Error::Word {
                            modality: input.modality_id.to_string(),
                            coordinate,
                            word,
                            cause,
                        })?;
                    features_q24.push(value);
                }
                features_q24
            };
            converted.push(ModalityInputV1 {
                modality_id: (*input.modality_id).clone(),
                features_q24,
            });
        }
        let mut raw = b"hepta.neuron.multimodal-f32le.source.v1\0".to_vec();
        raw.extend_from_slice(self.binding_digest.as_array());
        for spec in &self.specs {
            if let Some(input) = request
                .inputs
                .iter()
                .find(|x| x.modality_id == &spec.modality_id)
            {
                raw.push(1);
                raw.extend_from_slice(&(input.values_f32le.len() as u64).to_be_bytes());
                raw.extend_from_slice(input.values_f32le);
            } else {
                raw.push(0);
            }
        }
        let projected = stem.project(&MultimodalStemRequestV1 {
            generation: self.generation,
            source_digest: canonical_multimodal_source_digest_v1(&converted),
            modality_manifest_digest: self.stem_manifest_digest,
            inputs: converted,
        })?;
        Ok(MultimodalF32StemV1 {
            input_binding_digest: self.binding_digest,
            f32_source_digest: Digest32::of_bytes(&raw),
            stem: projected,
        })
    }

    /// Bind the target owner and invoke the existing shared-Encoder seam once.
    ///
    /// Binding/conversion/stem errors perform no driver call. After entering
    /// the owner, any driver/output error may follow one physical call. This
    /// function never retries. A receipt does not establish model accuracy,
    /// learned projection, operational cost, or dispatch authority.
    pub fn encode_for_cells<D: SharedEncoderDriver>(
        &self,
        owner: &mut SharedEncoderOwnerV1<D>,
        request_id: StableId,
        stem: &MultimodalStemProjectionV1,
        request: &MultimodalF32RequestV1<'_>,
        cell_ids: &[StableId],
    ) -> Result<MultimodalF32SharedBatchV1, MultimodalF32Error> {
        if owner.generation() != self.generation {
            return Err(MultimodalF32Error::BindingMismatch("encoder generation"));
        }
        if owner.encoder_digest() != self.encoder_digest {
            return Err(MultimodalF32Error::BindingMismatch("encoder"));
        }
        let input = self.project(stem, request)?;
        let batch = encode_multimodal_for_cells_v1(owner, request_id, input.stem(), cell_ids)?;
        let mut bytes = b"hepta.neuron.multimodal-f32le.shared.v1\0".to_vec();
        bytes.extend_from_slice(input.input_binding_digest.as_array());
        bytes.extend_from_slice(input.f32_source_digest.as_array());
        bytes.extend_from_slice(batch.binding_digest().as_array());
        Ok(MultimodalF32SharedBatchV1 {
            input,
            batch,
            binding_digest: Digest32::of_bytes(&bytes),
        })
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum MultimodalF32Error {
    EmptyDigest(&'static str),
    SpecOrderMismatch,
    BindingMismatch(&'static str),
    InputCount(usize),
    UnknownModality(String),
    DuplicateModality(String),
    TensorMismatch(String),
    ShapeMismatch {
        modality: String,
        expected_width: usize,
    },
    ByteLengthMismatch {
        modality: String,
        expected: usize,
        actual: usize,
    },
    Word {
        modality: String,
        coordinate: usize,
        word: u32,
        cause: F32Q24InputError,
    },
    Stem(MultimodalStemError),
    Encoder(SharedEncoderError),
}

impl From<MultimodalStemError> for MultimodalF32Error {
    fn from(value: MultimodalStemError) -> Self {
        Self::Stem(value)
    }
}

impl From<SharedEncoderError> for MultimodalF32Error {
    fn from(value: SharedEncoderError) -> Self {
        Self::Encoder(value)
    }
}

impl fmt::Display for MultimodalF32Error {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl StdError for MultimodalF32Error {}

fn push_id(bytes: &mut Vec<u8>, id: &StableId) {
    let value = id.as_str().as_bytes();
    bytes.extend_from_slice(&(value.len() as u64).to_be_bytes());
    bytes.extend_from_slice(value);
}

#[cfg(test)]
#[path = "multimodal_f32_input_tests.rs"]
mod tests;
