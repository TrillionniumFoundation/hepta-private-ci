//! Fixed hidden-state feature law for the admitted F64 vocabulary correction.
//!
//! This producer verifies the feature document and the original basis bytes.
//! It computes features from a supplied F32 hidden row; it does not establish
//! that a tokenizer or a particular backbone produced that hidden row.

use std::str::FromStr;

use codex_hepta_types::Digest32;
use serde_json::Value;
use serde_json::json;

use crate::PFT_FEATURES_V1;

pub const PFT_HIDDEN_WIDTH_V1: usize = 128;
pub const PFT_PROJECTION_WIDTH_V1: usize = 8;
pub const PFT_BASIS_BYTES_V1: usize = PFT_HIDDEN_WIDTH_V1 * PFT_PROJECTION_WIDTH_V1 * 8;
pub const PFT_FEATURE_DOCUMENT_BYTES_MAX_V1: usize = 16_384;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum PftVocabularyFeatureErrorV1 {
    Length,
    DocumentDigest,
    DocumentFormat,
    FeatureContract,
    BasisDigest,
    NonFinite,
    Arithmetic,
}

impl std::fmt::Display for PftVocabularyFeatureErrorV1 {
    fn fmt(&self, formatter: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        write!(formatter, "PFT hidden feature rejected: {self:?}")
    }
}

impl std::error::Error for PftVocabularyFeatureErrorV1 {}

/// Immutable output of this implementation. No caller-supplied phi constructor
/// or deserializer exists. The hidden digest records supplied input bytes and
/// is not a backbone execution attestation.
#[derive(Clone, Debug, PartialEq)]
pub struct PftProducedVocabularyFeaturesV1 {
    values: [f64; PFT_FEATURES_V1],
    feature_contract_digest: Digest32,
    base_checkpoint_digest: Digest32,
    basis_digest: Digest32,
    hidden_digest: Digest32,
}

impl PftProducedVocabularyFeaturesV1 {
    pub fn values(&self) -> &[f64; PFT_FEATURES_V1] {
        &self.values
    }

    pub fn feature_contract_digest(&self) -> Digest32 {
        self.feature_contract_digest
    }

    pub fn base_checkpoint_digest(&self) -> Digest32 {
        self.base_checkpoint_digest
    }

    pub fn basis_digest(&self) -> Digest32 {
        self.basis_digest
    }

    pub fn hidden_digest(&self) -> Digest32 {
        self.hidden_digest
    }
}

/// The native arithmetic version is separate from the legacy NumPy feature
/// document. Compatibility requires a frozen cross-language qualification.
pub struct PftVocabularyFeatureProducerV1 {
    feature_contract_digest: Digest32,
    base_checkpoint_digest: Digest32,
    basis_digest: Digest32,
    basis: [f64; PFT_HIDDEN_WIDTH_V1 * PFT_PROJECTION_WIDTH_V1],
}

fn document_digest(value: &Value) -> Result<Digest32, PftVocabularyFeatureErrorV1> {
    let text = value
        .as_str()
        .ok_or(PftVocabularyFeatureErrorV1::FeatureContract)?;
    let digest =
        Digest32::from_str(text).map_err(|_| PftVocabularyFeatureErrorV1::FeatureContract)?;
    if digest.is_zero() {
        return Err(PftVocabularyFeatureErrorV1::FeatureContract);
    }
    Ok(digest)
}

impl PftVocabularyFeatureProducerV1 {
    pub fn base_checkpoint_digest(&self) -> Digest32 {
        self.base_checkpoint_digest
    }

    pub fn schema_digest() -> Digest32 {
        Digest32::of_bytes(
            b"hepta.pft.hidden-feature-producer.v1.f32-to-f64.128x8.row-major.left-to-right-separate-mul-add.sum-squares.sqrt.max1.divide.divide-sqrt2",
        )
    }

    /// `expected_document` comes from independent host admission. The document
    /// itself supplies the basis identity; no unrelated basis digest is taken.
    pub fn load(
        document: &[u8],
        expected_document: Digest32,
        raw_basis: &[u8],
    ) -> Result<Self, PftVocabularyFeatureErrorV1> {
        if document.is_empty()
            || document.len() > PFT_FEATURE_DOCUMENT_BYTES_MAX_V1
            || raw_basis.len() != PFT_BASIS_BYTES_V1
        {
            return Err(PftVocabularyFeatureErrorV1::Length);
        }
        if expected_document.is_zero() || Digest32::of_bytes(document) != expected_document {
            return Err(PftVocabularyFeatureErrorV1::DocumentDigest);
        }
        let profile: Value = serde_json::from_slice(document)
            .map_err(|_| PftVocabularyFeatureErrorV1::DocumentFormat)?;
        let feature = &profile["feature"];
        if profile["schema"] != "hepta.pft.vocabulary-feature-contract.v1"
            || profile["encoder"]["hidden_width"] != PFT_HIDDEN_WIDTH_V1
            || profile["encoder"]["hidden_dtype"] != "float32"
            || feature["basis_shape"] != json!([PFT_HIDDEN_WIDTH_V1, PFT_PROJECTION_WIDTH_V1])
            || feature["basis_dtype"] != "<f8"
            || feature["basis_order"] != "C"
            || feature["basis_regenerated"] != false
            || feature["feature_shape"] != json!([PFT_FEATURES_V1])
            || feature["feature_dtype"] != "float64"
            || feature["constant_feature_index"] != 0
            || feature["mathematical_norm_bound"] != 1.0
            || feature["formula"]
                != json!([
                    "projected = float64(hidden) @ exact_basis",
                    "projected /= maximum(1, norm(projected,axis=1))[:,None]",
                    "phi = column_stack(ones,projected) / sqrt(2)"
                ])
        {
            return Err(PftVocabularyFeatureErrorV1::FeatureContract);
        }
        let basis_digest = document_digest(&feature["basis_raw_sha256"])?;
        let base_checkpoint_digest =
            document_digest(&profile["base_model"]["files"]["model.safetensors"])?;
        if Digest32::of_bytes(raw_basis) != basis_digest {
            return Err(PftVocabularyFeatureErrorV1::BasisDigest);
        }
        let mut basis = [0.0; PFT_HIDDEN_WIDTH_V1 * PFT_PROJECTION_WIDTH_V1];
        for (value, bytes) in basis.iter_mut().zip(raw_basis.chunks_exact(8)) {
            *value = f64::from_le_bytes(
                bytes
                    .try_into()
                    .map_err(|_| PftVocabularyFeatureErrorV1::Length)?,
            );
            if !value.is_finite() {
                return Err(PftVocabularyFeatureErrorV1::NonFinite);
            }
        }
        Ok(Self {
            feature_contract_digest: expected_document,
            base_checkpoint_digest,
            basis_digest,
            basis,
        })
    }

    /// Exactly 128 finite F32 values. Each product and sum is F64, in increasing
    /// hidden-coordinate order. Normalize the eight projected values first;
    /// divide all nine features by sqrt(2) last, without a reciprocal multiply.
    pub fn produce(
        &self,
        hidden: &[f32],
    ) -> Result<PftProducedVocabularyFeaturesV1, PftVocabularyFeatureErrorV1> {
        if hidden.len() != PFT_HIDDEN_WIDTH_V1 {
            return Err(PftVocabularyFeatureErrorV1::Length);
        }
        if !hidden.iter().all(|value| value.is_finite()) {
            return Err(PftVocabularyFeatureErrorV1::NonFinite);
        }
        let mut projected = [0.0_f64; PFT_PROJECTION_WIDTH_V1];
        let mut hidden_bytes = [0_u8; PFT_HIDDEN_WIDTH_V1 * 4];
        for (index, value) in hidden.iter().enumerate() {
            hidden_bytes[index * 4..(index + 1) * 4].copy_from_slice(&value.to_le_bytes());
            for (column, sum) in projected.iter_mut().enumerate() {
                *sum += f64::from(*value) * self.basis[index * PFT_PROJECTION_WIDTH_V1 + column];
            }
        }
        let mut squared_norm = 0.0_f64;
        for value in projected {
            squared_norm += value * value;
        }
        if !squared_norm.is_finite() {
            return Err(PftVocabularyFeatureErrorV1::Arithmetic);
        }
        let divisor = squared_norm.sqrt().max(1.0);
        let sqrt_two = 2.0_f64.sqrt();
        let mut values = [0.0; PFT_FEATURES_V1];
        values[0] = 1.0 / sqrt_two;
        for (output, value) in values[1..].iter_mut().zip(projected) {
            *output = (value / divisor) / sqrt_two;
        }
        if !values.iter().all(|value| value.is_finite()) {
            return Err(PftVocabularyFeatureErrorV1::Arithmetic);
        }
        Ok(PftProducedVocabularyFeaturesV1 {
            values,
            feature_contract_digest: self.feature_contract_digest,
            base_checkpoint_digest: self.base_checkpoint_digest,
            basis_digest: self.basis_digest,
            hidden_digest: Digest32::of_bytes(&hidden_bytes),
        })
    }
}
