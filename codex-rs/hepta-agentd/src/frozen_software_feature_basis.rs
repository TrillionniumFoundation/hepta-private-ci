//! An explicit frozen external encoder dependency, not a trained readout or a
//! claim that the pretrained base is DatasetIndependent. The source owner must
//! still verify an actual execution against these exact complete bytes.
use crate::{SemanticEncoderIdentityV1, SemanticPredictionResultV1 as Result};
use codex_hepta_types::Digest32;
use serde::{Deserialize, Serialize};

pub(crate) const WIDTH: usize = 1024;
pub(crate) const FEATURE_SEMANTICS: &str =
    "complete final prompt token hidden state, signed FP32, no readout or calibration";

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
struct Description {
    schema: String,
    encoder_identity: SemanticEncoderIdentityV1,
    base_sha256: String,
    feature_width: usize,
    feature_semantics: String,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct FrozenSoftwareFeatureBasisV1 {
    description: Description,
    bytes: Vec<u8>,
}

impl FrozenSoftwareFeatureBasisV1 {
    /// Declare a new feature-only basis from explicitly pinned external base
    /// identities. No model file is loaded and no trust or permission is issued.
    pub fn new(encoder: SemanticEncoderIdentityV1, base: Digest32) -> Result<Self> {
        let bytes = serde_json::to_vec(&Description {
            schema: "hepta.frozen-software-feature-basis.v1".into(),
            encoder_identity: encoder,
            base_sha256: base.to_string(),
            feature_width: WIDTH,
            feature_semantics: FEATURE_SEMANTICS.into(),
        })?;
        Self::from_original_bytes(&bytes, Digest32::of_bytes(&bytes))
    }

    pub fn from_original_bytes(bytes: &[u8], expected: Digest32) -> Result<Self> {
        if bytes.is_empty() || bytes.len() > 64 * 1024 || Digest32::of_bytes(bytes) != expected {
            return Err("complete bounded original frozen basis differs".into());
        }
        let description: Description = serde_json::from_slice(bytes)?;
        description.encoder_identity.validate()?;
        if description.schema != "hepta.frozen-software-feature-basis.v1"
            || description.feature_width != WIDTH
            || description.feature_semantics != FEATURE_SEMANTICS
            || description.encoder_identity.hidden_layer != -1
            || description.encoder_identity.normalization
                != "none; final prompt token float32; no train/test shared whitening"
        {
            return Err("explicit full final-layer feature-only basis required".into());
        }
        crate::cell_semantic_wire::require_digest(&description.base_sha256)?;
        Ok(Self { description, bytes: bytes.to_vec() })
    }

    pub fn encoder(&self) -> &SemanticEncoderIdentityV1 { &self.description.encoder_identity }
    pub fn base_digest(&self) -> Result<Digest32> { crate::cell_semantic_wire::require_digest(&self.description.base_sha256) }
    pub fn original_bytes(&self) -> &[u8] { &self.bytes }
    pub fn digest(&self) -> Digest32 { Digest32::of_bytes(&self.bytes) }
}
