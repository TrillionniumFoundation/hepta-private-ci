//! Complete bounded Gaussian parameter material, before independent selection.
//!
//! This codec authenticates no caller and grants no use or commit permission.
//! The selected loader must bind these exact bytes to the original opaque
//! selection, live Artifact/Dataset authorities and the actual task owner.
//! Recipe-tag consistency does not prove the numerical recipe was evaluated.

use std::fmt;

use codex_hepta_types::Digest32;

const MODEL_BYTES: usize = 1_712;
const MODEL_OFFSET: usize = 256;
pub const GAUSSIAN_PARAMETER_MATERIAL_BYTES_V1: usize = MODEL_OFFSET + MODEL_BYTES;
const PROFILE: &[u8] = b"d5-hazard-uniform33-fresh-seed-r0";
const TAG_DOMAIN: &[u8] = b"hepta.d5-hazard.fresh-gaussian-model.r0\0";
const LOW_WORD: u64 = 1 << 22;
const HIGH_WORD: u64 = 3 << 22;

/// Explicit recipe identity, separate from the material wire version,
/// full model digest, opaque tag and the selected integer parameter.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum GaussianParameterRecipeV1 {
    D5HazardUniform33FreshSeedR0,
}

/// Content references only; none is an independently admitted permission.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct GaussianParameterEvidenceV1 {
    pub dataset_digest: Digest32,
    pub d5_support_digest: Digest32,
    pub fit_receipt_digest: Digest32,
    pub scaled_gate_receipt_digest: Digest32,
    pub selection_receipt_digest: Digest32,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum GaussianParameterMaterialErrorV1 {
    Length,
    Header,
    LambdaDomain,
    EmptyEvidence,
    ModelIdentity,
}

impl fmt::Display for GaussianParameterMaterialErrorV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "Gaussian parameter material rejected: {self:?}")
    }
}

impl std::error::Error for GaussianParameterMaterialErrorV1 {}

/// Immutable full material. Parsing is not numerical or owner qualification.
#[derive(Clone, Eq, PartialEq)]
pub struct GaussianParameterMaterialV1 {
    bytes: Box<[u8]>,
    shrink_word: u64,
    evidence: GaussianParameterEvidenceV1,
    model_digest: Digest32,
}

impl fmt::Debug for GaussianParameterMaterialV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter
            .debug_struct("GaussianParameterMaterialV1")
            .field("shrink_word", &self.shrink_word)
            .field("model_digest", &self.model_digest)
            .field("material_digest", &self.digest())
            .finish_non_exhaustive()
    }
}

/// The original registry must use this explicit new material compatibility.
/// This does not change the legacy Gaussian numeric frame or Tabular profile.
pub fn gaussian_parameter_material_semantics_v1() -> Digest32 {
    Digest32::of_bytes(b"hepta.gaussian.parameter-material.v1\0d5-hazard-uniform33-fresh-seed-r0\0q24-range-quarter-three-quarter\0full-model-1712\0")
}

impl GaussianParameterMaterialV1 {
    pub fn decode(bytes: &[u8]) -> Result<Self, GaussianParameterMaterialErrorV1> {
        use GaussianParameterMaterialErrorV1 as Error;
        if bytes.len() != GAUSSIAN_PARAMETER_MATERIAL_BYTES_V1 {
            return Err(Error::Length);
        }
        if &bytes[..8] != b"GPPMAT01"
            || word(bytes, 8) != 1
            || word(bytes, 24) != 0
            || digest(bytes, 32) != gaussian_parameter_material_semantics_v1()
        {
            return Err(Error::Header);
        }
        let shrink_word = word(bytes, 16);
        if !(LOW_WORD..=HIGH_WORD).contains(&shrink_word) {
            return Err(Error::LambdaDomain);
        }
        let evidence = GaussianParameterEvidenceV1 {
            dataset_digest: digest(bytes, 64),
            d5_support_digest: digest(bytes, 96),
            fit_receipt_digest: digest(bytes, 128),
            scaled_gate_receipt_digest: digest(bytes, 160),
            selection_receipt_digest: digest(bytes, 192),
        };
        if [
            evidence.dataset_digest,
            evidence.d5_support_digest,
            evidence.fit_receipt_digest,
            evidence.scaled_gate_receipt_digest,
            evidence.selection_receipt_digest,
        ]
        .into_iter()
        .any(Digest32::is_zero)
        {
            return Err(Error::EmptyEvidence);
        }
        let model = &bytes[MODEL_OFFSET..];
        let model_digest = Digest32::of_bytes(model);
        if digest(bytes, 224) != model_digest
            || &model[..8] != b"GPMODR00"
            || word(model, 8) != 1
            || word(model, 16) != 33
            || word(model, 24) != 64
            || model[64..96] != P_RULE
            || model[96..128] != H_RULE
            || model[32..64] != recipe_tag(model, shrink_word).as_array()[..]
        {
            return Err(Error::ModelIdentity);
        }
        Ok(Self {
            bytes: bytes.into(),
            shrink_word,
            evidence,
            model_digest,
        })
    }

    pub fn as_bytes(&self) -> &[u8] {
        &self.bytes
    }
    pub fn digest(&self) -> Digest32 {
        Digest32::of_bytes(&self.bytes)
    }
    /// Exact integer content claim from the original D5 selection. This
    /// codec does not authenticate that selection or authorize its use.
    pub const fn shrink_word(&self) -> u64 {
        self.shrink_word
    }
    pub const fn recipe(&self) -> GaussianParameterRecipeV1 {
        GaussianParameterRecipeV1::D5HazardUniform33FreshSeedR0
    }
    pub fn opaque_model_tag(&self) -> Digest32 {
        digest(self.model_bytes(), 32)
    }
    pub const fn evidence(&self) -> &GaussianParameterEvidenceV1 {
        &self.evidence
    }
    pub const fn model_digest(&self) -> Digest32 {
        self.model_digest
    }
    pub fn model_bytes(&self) -> &[u8] {
        &self.bytes[MODEL_OFFSET..]
    }
}

/// Encode content claims for later original publication and selection. It does
/// not construct an opaque selector token or certify any fit/gate receipt.
pub fn encode_gaussian_parameter_material_v1(
    model: &[u8],
    shrink_word: u64,
    evidence: GaussianParameterEvidenceV1,
) -> Result<Vec<u8>, GaussianParameterMaterialErrorV1> {
    if model.len() != MODEL_BYTES {
        return Err(GaussianParameterMaterialErrorV1::Length);
    }
    let mut bytes = vec![0; GAUSSIAN_PARAMETER_MATERIAL_BYTES_V1];
    bytes[..8].copy_from_slice(b"GPPMAT01");
    bytes[8..16].copy_from_slice(&1_u64.to_le_bytes());
    bytes[16..24].copy_from_slice(&shrink_word.to_le_bytes());
    for (offset, value) in [
        (32, gaussian_parameter_material_semantics_v1()),
        (64, evidence.dataset_digest),
        (96, evidence.d5_support_digest),
        (128, evidence.fit_receipt_digest),
        (160, evidence.scaled_gate_receipt_digest),
        (192, evidence.selection_receipt_digest),
        (224, Digest32::of_bytes(model)),
    ] {
        bytes[offset..offset + 32].copy_from_slice(value.as_array());
    }
    bytes[MODEL_OFFSET..].copy_from_slice(model);
    GaussianParameterMaterialV1::decode(&bytes)?;
    Ok(bytes)
}

fn recipe_tag(model: &[u8], word: u64) -> Digest32 {
    let mut preimage = TAG_DOMAIN.to_vec();
    preimage.extend_from_slice(PROFILE);
    preimage.push(0);
    preimage.extend_from_slice(&word.to_le_bytes());
    preimage.extend_from_slice(&BASE_MODEL);
    preimage.extend_from_slice(&CORE);
    preimage.extend_from_slice(&model[..32]);
    preimage.extend_from_slice(&[0; 32]);
    preimage.extend_from_slice(&model[64..]);
    Digest32::of_bytes(&preimage)
}

fn word(bytes: &[u8], offset: usize) -> u64 {
    let mut value = [0; 8];
    value.copy_from_slice(&bytes[offset..offset + 8]);
    u64::from_le_bytes(value)
}

fn digest(bytes: &[u8], offset: usize) -> Digest32 {
    let mut value = [0; 32];
    value.copy_from_slice(&bytes[offset..offset + 32]);
    Digest32::from_array(value)
}

const BASE_MODEL: [u8; 32] = [
    0x49, 0x52, 0x7f, 0xd8, 0x09, 0x42, 0x77, 0x71, 0x09, 0xb9, 0x22, 0xa5, 0x16, 0x8c, 0x85, 0xe4,
    0x37, 0x5a, 0x3e, 0x8a, 0x1c, 0xf5, 0xa5, 0x43, 0xea, 0x0a, 0xae, 0xce, 0x2c, 0x64, 0x35, 0x25,
];

const CORE: [u8; 32] = [
    0x52, 0x2c, 0x41, 0xde, 0xeb, 0x38, 0x46, 0xe5, 0x87, 0xcc, 0xc0, 0x04, 0xb8, 0x46, 0xcc, 0x3a,
    0x1f, 0xcb, 0xfd, 0x97, 0xd7, 0x94, 0xb6, 0xd4, 0x5b, 0x45, 0x14, 0x60, 0x02, 0xc5, 0x64, 0xf4,
];

const P_RULE: [u8; 32] = [
    0xb6, 0x75, 0xc7, 0x39, 0xc9, 0xb9, 0x5a, 0xeb, 0xdd, 0x95, 0xa0, 0xc9, 0xde, 0x1e, 0xb7, 0x0a,
    0xad, 0xb0, 0xe6, 0xa4, 0xd6, 0x16, 0x15, 0x49, 0x42, 0xeb, 0xcd, 0x5c, 0xa9, 0x2a, 0xb5, 0xb1,
];

const H_RULE: [u8; 32] = [
    0x96, 0x1d, 0x9c, 0xce, 0x08, 0x31, 0xc2, 0xd1, 0x7d, 0x35, 0xd1, 0x67, 0xfc, 0x96, 0xa9, 0x37,
    0x69, 0xe5, 0x98, 0xda, 0xf0, 0x05, 0x9d, 0x1c, 0xb7, 0x41, 0xa4, 0xaa, 0x40, 0x89, 0xa6, 0xd1,
];

#[cfg(test)]
#[path = "gaussian_parameter_material_tests.rs"]
pub(crate) mod tests;
