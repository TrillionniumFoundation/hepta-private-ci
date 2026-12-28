//! The admitted Pythia-14M head evaluated from one supplied hidden row.
//!
//! This explicit F64 scalar profile over the exact F32 head does not claim
//! bitwise equality to PyTorch/BLAS F32 matmul. The owner binds the tensor to
//! the checkpoint before `load`; no backbone or activation right is created.

use crate::PFT_HIDDEN_WIDTH_V1;
use crate::PFT_VOCABULARY_V1;
use codex_hepta_types::Digest32;

pub const PFT_HEAD_PARAMETERS_V1: usize = PFT_VOCABULARY_V1 * PFT_HIDDEN_WIDTH_V1;
pub const PFT_HEAD_BYTES_V1: usize = PFT_HEAD_PARAMETERS_V1 * 4;

/// Independently admitted checkpoint, vocabulary and raw F32 LE head identity.
/// Layout is row-major [50304, 128], without bias.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct PftVocabularyHeadPinV1 {
    pub base_checkpoint_digest: Digest32,
    pub vocabulary_digest: Digest32,
    pub head_tensor_digest: Digest32,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum PftVocabularyHeadErrorV1 {
    Binding,
    Length,
    PayloadDigest,
    NonFinite,
    Capacity,
    Arithmetic,
}

impl std::fmt::Display for PftVocabularyHeadErrorV1 {
    fn fmt(&self, formatter: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        write!(formatter, "PFT base head rejected: {self:?}")
    }
}
impl std::error::Error for PftVocabularyHeadErrorV1 {}

/// Immutable result; no public field or deserializer can substitute logits.
#[derive(Debug)]
pub struct PftProducedVocabularyBaseV1 {
    logits: Vec<f64>,
    hidden_digest: Digest32,
    head_tensor_digest: Digest32,
}
impl PftProducedVocabularyBaseV1 {
    pub fn logits(&self) -> &[f64] {
        &self.logits
    }
    pub fn hidden_digest(&self) -> Digest32 {
        self.hidden_digest
    }
    pub fn head_tensor_digest(&self) -> Digest32 {
        self.head_tensor_digest
    }
}

/// A finite decoded head whose bytes match the independently admitted pin.
pub struct PftVocabularyHeadProducerV1 {
    pin: PftVocabularyHeadPinV1,
    weights: Vec<f32>,
}
impl PftVocabularyHeadProducerV1 {
    pub fn schema_digest() -> Digest32 {
        Digest32::of_bytes(
            b"hepta.pft.base-head.v1.raw-f32le.50304x128.no-bias.f64-left-to-right-separate-mul-add",
        )
    }
    pub fn load(
        raw_head: &[u8],
        pin: &PftVocabularyHeadPinV1,
    ) -> Result<Self, PftVocabularyHeadErrorV1> {
        if [
            pin.base_checkpoint_digest,
            pin.vocabulary_digest,
            pin.head_tensor_digest,
        ]
        .iter()
        .any(|digest| digest.is_zero())
        {
            return Err(PftVocabularyHeadErrorV1::Binding);
        }
        if raw_head.len() != PFT_HEAD_BYTES_V1 {
            return Err(PftVocabularyHeadErrorV1::Length);
        }
        if Digest32::of_bytes(raw_head) != pin.head_tensor_digest {
            return Err(PftVocabularyHeadErrorV1::PayloadDigest);
        }
        let mut weights = Vec::new();
        weights
            .try_reserve_exact(PFT_HEAD_PARAMETERS_V1)
            .map_err(|_| PftVocabularyHeadErrorV1::Capacity)?;
        for bytes in raw_head.chunks_exact(4) {
            let value = f32::from_le_bytes([bytes[0], bytes[1], bytes[2], bytes[3]]);
            if !value.is_finite() {
                return Err(PftVocabularyHeadErrorV1::NonFinite);
            }
            weights.push(value);
        }
        Ok(Self {
            pin: pin.clone(),
            weights,
        })
    }
    /// F32 products are formed in F64; the 128-term sum is ordered.
    pub fn produce(
        &self,
        hidden: &[f32],
    ) -> Result<PftProducedVocabularyBaseV1, PftVocabularyHeadErrorV1> {
        if hidden.len() != PFT_HIDDEN_WIDTH_V1 {
            return Err(PftVocabularyHeadErrorV1::Length);
        }
        if !hidden.iter().all(|value| value.is_finite()) {
            return Err(PftVocabularyHeadErrorV1::NonFinite);
        }
        let mut hidden_bytes = [0_u8; PFT_HIDDEN_WIDTH_V1 * 4];
        for (value, bytes) in hidden.iter().zip(hidden_bytes.chunks_exact_mut(4)) {
            bytes.copy_from_slice(&value.to_le_bytes());
        }
        let mut logits = Vec::new();
        logits
            .try_reserve_exact(PFT_VOCABULARY_V1)
            .map_err(|_| PftVocabularyHeadErrorV1::Capacity)?;
        for row in self.weights.chunks_exact(PFT_HIDDEN_WIDTH_V1) {
            let mut sum = 0.0_f64;
            for (weight, value) in row.iter().zip(hidden) {
                sum += f64::from(*weight) * f64::from(*value);
            }
            if !sum.is_finite() {
                return Err(PftVocabularyHeadErrorV1::Arithmetic);
            }
            logits.push(sum);
        }
        Ok(PftProducedVocabularyBaseV1 {
            logits,
            hidden_digest: Digest32::of_bytes(&hidden_bytes),
            head_tensor_digest: self.pin.head_tensor_digest,
        })
    }
}
