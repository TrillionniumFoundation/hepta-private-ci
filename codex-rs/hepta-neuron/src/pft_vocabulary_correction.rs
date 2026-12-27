//! Bounded numerical consumer for two exact F64 vocabulary correction shards.
//!
//! No registry, signer, path, training or activation
//! route is created. Agentd must separately acquire a current authorized view on
//! every use. The input digests bind a declared feature pipeline; they do not
//! prove that a caller actually ran that pipeline on a particular prompt.

use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;

use crate::pft_vocabulary_features::PftProducedVocabularyFeaturesV1;

pub const PFT_VOCABULARY_V1: usize = 50_304;
pub const PFT_FEATURES_V1: usize = 9;
pub const PFT_OWNER_ROWS_V1: usize = 25_152;
pub const PFT_OWNER_PARAMETERS_V1: usize = PFT_OWNER_ROWS_V1 * PFT_FEATURES_V1;
pub const PFT_OWNER_BYTES_V1: usize = PFT_OWNER_PARAMETERS_V1 * 8;
pub const PFT_TOTAL_BYTES_V1: usize = PFT_OWNER_BYTES_V1 * 2;

/// Independent host admission, not a pin reconstructed from worker bytes.
/// `feature_contract_digest` must bind the exact basis, normalization, hidden
/// extraction and ordering used to produce phi. The base model and vocabulary
/// pins remain separate from the learned correction.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct PftVocabularyCorrectionPinV1 {
    pub manifest_digest: Digest32,
    pub base_checkpoint_digest: Digest32,
    pub feature_contract_digest: Digest32,
    pub vocabulary_digest: Digest32,
    pub owner_payload_digests: [Digest32; 2],
}

impl PftVocabularyCorrectionPinV1 {
    pub fn schema_digest() -> Digest32 {
        Digest32::of_bytes(
            b"hepta.pft.vocabulary-correction.v1.raw-f64le.row-major.50304x9.2-equal-token-ranges",
        )
    }

    pub fn input_binding_digest(&self) -> Digest32 {
        let mut bytes = b"hepta.pft.vocabulary-correction.input.v1\0".to_vec();
        for digest in [
            self.base_checkpoint_digest,
            self.feature_contract_digest,
            self.vocabulary_digest,
        ] {
            bytes.extend_from_slice(digest.as_array());
        }
        Digest32::of_bytes(&bytes)
    }

    pub fn owner_layout_digest(
        &self,
        owner: usize,
    ) -> Result<Digest32, PftVocabularyCorrectionErrorV1> {
        let first = match owner {
            0 => 0_u64,
            1 => PFT_OWNER_ROWS_V1 as u64,
            _ => return Err(PftVocabularyCorrectionErrorV1::Owner),
        };
        let mut bytes = b"hepta.pft.vocabulary-correction.owner-layout.v1\0".to_vec();
        bytes.extend_from_slice(Self::schema_digest().as_array());
        bytes.extend_from_slice(self.vocabulary_digest.as_array());
        for number in [
            owner as u64,
            first,
            first + PFT_OWNER_ROWS_V1 as u64,
            PFT_FEATURES_V1 as u64,
        ] {
            bytes.extend_from_slice(&number.to_be_bytes());
        }
        Ok(Digest32::of_bytes(&bytes))
    }

    pub fn variable_layout_digest(&self) -> Result<Digest32, PftVocabularyCorrectionErrorV1> {
        let mut bytes = b"hepta.pft.vocabulary-correction.variable-layout.v1\0".to_vec();
        for owner in 0..2 {
            bytes.extend_from_slice(self.owner_layout_digest(owner)?.as_array());
        }
        Ok(Digest32::of_bytes(&bytes))
    }

    pub fn graph_digest(&self) -> Digest32 {
        let mut bytes =
            b"hepta.pft.vocabulary-correction.graph.v1.base-plus-B-phi.scalar-f64\0".to_vec();
        bytes.extend_from_slice(Self::schema_digest().as_array());
        bytes.extend_from_slice(self.input_binding_digest().as_array());
        Digest32::of_bytes(&bytes)
    }

    fn validate(&self) -> Result<(), PftVocabularyCorrectionErrorV1> {
        if [
            self.manifest_digest,
            self.base_checkpoint_digest,
            self.feature_contract_digest,
            self.vocabulary_digest,
            self.owner_payload_digests[0],
            self.owner_payload_digests[1],
        ]
        .iter()
        .any(|digest| digest.is_zero())
        {
            return Err(PftVocabularyCorrectionErrorV1::Binding);
        }
        Ok(())
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum PftVocabularyCorrectionErrorV1 {
    Binding,
    Owner,
    Length,
    Encoding,
    PayloadDigest,
    NonFinite,
    FeatureContract,
    Arithmetic,
    Capacity,
}

impl std::fmt::Display for PftVocabularyCorrectionErrorV1 {
    fn fmt(&self, formatter: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        write!(formatter, "PFT vocabulary correction rejected: {self:?}")
    }
}

impl std::error::Error for PftVocabularyCorrectionErrorV1 {}

/// Immutable decoded correction only. This is not a backbone or a model lease.
pub struct PftVocabularyCorrectionV1 {
    pin: PftVocabularyCorrectionPinV1,
    coefficients: Vec<f64>,
}

/// Complete one-row corrected logits. Read-only advice carries no effect right.
#[derive(Clone, Debug, PartialEq)]
pub struct PftVocabularyLogitsV1 {
    pub manifest_digest: Digest32,
    pub input_binding_digest: Digest32,
    pub logits: Vec<f64>,
    pub authority: AuthorityPosture,
}

impl PftVocabularyCorrectionV1 {
    /// Accept only features actually computed by the typed producer and bound
    /// to this correction's admitted feature document and base checkpoint.
    pub fn forward_produced(
        &self,
        base_logits: &[f64],
        features: &PftProducedVocabularyFeaturesV1,
    ) -> Result<PftVocabularyLogitsV1, PftVocabularyCorrectionErrorV1> {
        if features.feature_contract_digest() != self.pin.feature_contract_digest
            || features.base_checkpoint_digest() != self.pin.base_checkpoint_digest
        {
            return Err(PftVocabularyCorrectionErrorV1::Binding);
        }
        self.forward(
            self.pin.input_binding_digest(),
            base_logits,
            features.values(),
        )
    }

    /// Decode raw tensor payloads after the caller's shard/registry admission.
    /// NPY/NPZ containers, swapped owners, F32 data and nonfinite F64 values fail.
    /// Temporary caller buffers and output allocation are outside this 3.62 MB
    /// coefficient allocation and must also be included in the host budget.
    pub fn load(
        payloads: [&[u8]; 2],
        pin: &PftVocabularyCorrectionPinV1,
    ) -> Result<Self, PftVocabularyCorrectionErrorV1> {
        pin.validate()?;
        let mut coefficients = Vec::new();
        coefficients
            .try_reserve_exact(PFT_OWNER_PARAMETERS_V1 * 2)
            .map_err(|_| PftVocabularyCorrectionErrorV1::Capacity)?;
        for (owner, payload) in payloads.into_iter().enumerate() {
            if payload.len() != PFT_OWNER_BYTES_V1 {
                return Err(PftVocabularyCorrectionErrorV1::Length);
            }
            if Digest32::of_bytes(payload) != pin.owner_payload_digests[owner] {
                return Err(PftVocabularyCorrectionErrorV1::PayloadDigest);
            }
            for chunk in payload.chunks_exact(8) {
                let word = chunk
                    .try_into()
                    .map_err(|_| PftVocabularyCorrectionErrorV1::Encoding)?;
                let value = f64::from_le_bytes(word);
                if !value.is_finite() {
                    return Err(PftVocabularyCorrectionErrorV1::NonFinite);
                }
                coefficients.push(value);
            }
        }
        Ok(Self {
            pin: pin.clone(),
            coefficients,
        })
    }

    /// Evaluate z = base + B phi for one already materialized input row.
    /// The admitted feature law is [1, normalized(h @ basis)] / sqrt(2).
    /// This method does not extract hidden states, tokenize, sample or train.
    pub fn forward(
        &self,
        input_binding_digest: Digest32,
        base_logits: &[f64],
        phi: &[f64; PFT_FEATURES_V1],
    ) -> Result<PftVocabularyLogitsV1, PftVocabularyCorrectionErrorV1> {
        if input_binding_digest != self.pin.input_binding_digest() {
            return Err(PftVocabularyCorrectionErrorV1::Binding);
        }
        if base_logits.len() != PFT_VOCABULARY_V1 {
            return Err(PftVocabularyCorrectionErrorV1::Length);
        }
        if !base_logits.iter().chain(phi).all(|value| value.is_finite()) {
            return Err(PftVocabularyCorrectionErrorV1::NonFinite);
        }
        let squared_norm: f64 = phi.iter().map(|value| value * value).sum();
        if (phi[0] - std::f64::consts::FRAC_1_SQRT_2).abs() > 4.0 * f64::EPSILON
            || !squared_norm.is_finite()
            || squared_norm > 1.001_f64.powi(2)
        {
            return Err(PftVocabularyCorrectionErrorV1::FeatureContract);
        }
        let mut logits = Vec::new();
        logits
            .try_reserve_exact(PFT_VOCABULARY_V1)
            .map_err(|_| PftVocabularyCorrectionErrorV1::Capacity)?;
        for (base, row) in base_logits
            .iter()
            .zip(self.coefficients.chunks_exact(PFT_FEATURES_V1))
        {
            let mut correction = 0.0_f64;
            for (weight, feature) in row.iter().zip(phi) {
                correction += weight * feature;
            }
            let value = base + correction;
            if !value.is_finite() {
                return Err(PftVocabularyCorrectionErrorV1::Arithmetic);
            }
            logits.push(value);
        }
        Ok(PftVocabularyLogitsV1 {
            manifest_digest: self.pin.manifest_digest,
            input_binding_digest,
            logits,
            authority: AuthorityPosture::DENY_ALL,
        })
    }
}
