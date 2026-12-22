//! Explicit state-readout baseline: copy admitted Cell activations unchanged.
//!
//! This is bounded synchronous CPU work, with zero learned base-model forwards.
//! It neither authenticates a witnessed checkpoint nor recovers hidden states
//! from a pretrained model. The host must obtain and freeze the actual source
//! activation through its EvidenceHandle before admitting a head request.

use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;

use crate::CELL_ACTION_HEAD_INPUT_RECIPE_V1;
use crate::CellActionHeadErrorV1;
use crate::CellActionHeadSpecV1;
use crate::CellHeadArtifactV1;
use crate::FrozenCellActionHeadV1;
use crate::MAX_CELL_HEAD_ARTIFACT_BYTES_V1;
use crate::MAX_CELL_HEAD_Q24_V1;
use crate::SharedEncoderDriver;
use crate::SharedEncoderDriverError;
use crate::SharedEncoderError;
use crate::SharedEncoderOutputV1;
use crate::SharedEncoderOwnerV1;
use crate::SharedEncoderRequestV1;
use crate::canonical_shared_encoder_feature_digest_v1;
use crate::canonical_shared_encoder_input_digest_v1;

pub const CELL_ACTIVATION_IDENTITY_PROFILE_V1: &str = "cell-activation-identity-q24-v1";

/// The 5..=256 source coordinates remain unsigned, bounded Q24 activations.
/// There is no clipping, normalization, projection, tokenization or model call.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellActivationIdentityEncoderV1 {
    encoder_digest: Digest32,
    recipe_digest: Digest32,
    generation: Generation,
    input_width: usize,
}

impl CellActivationIdentityEncoderV1 {
    pub fn new(
        source_profile_digest: Digest32,
        generation: Generation,
        input_width: usize,
    ) -> Result<Self, SharedEncoderError> {
        if source_profile_digest.is_zero() {
            return Err(SharedEncoderError::EmptyDigest("activation source profile"));
        }
        if !(5..=256).contains(&input_width) {
            return Err(SharedEncoderError::InvalidFeatureWidth(input_width));
        }
        // Static coordinates must survive a legal private-head generation bump.
        let mut abi = b"hepta.cell-activation-identity.feature-space.v1\0".to_vec();
        abi.extend_from_slice(CELL_ACTIVATION_IDENTITY_PROFILE_V1.as_bytes());
        abi.push(0);
        abi.extend_from_slice(CELL_ACTION_HEAD_INPUT_RECIPE_V1.as_bytes());
        abi.push(0);
        abi.extend_from_slice(source_profile_digest.as_array());
        abi.extend_from_slice(&(input_width as u64).to_le_bytes());
        let encoder_digest = Digest32::of_bytes(&abi);
        let mut recipe = b"hepta.cell-activation-identity.bound-recipe.v1\0".to_vec();
        recipe.extend_from_slice(encoder_digest.as_array());
        recipe.extend_from_slice(&generation.get().to_le_bytes());
        Ok(Self {
            encoder_digest,
            recipe_digest: Digest32::of_bytes(&recipe),
            generation,
            input_width,
        })
    }

    /// Static identity-coordinate ABI: recipe, source semantics and width.
    #[must_use]
    pub fn encoder_digest(&self) -> Digest32 {
        self.encoder_digest
    }

    /// Exact instance recipe additionally commits to the feature generation.
    /// This is a content binding, not a source authentication credential.
    #[must_use]
    pub fn recipe_digest(&self) -> Digest32 {
        self.recipe_digest
    }

    pub fn into_owner(self) -> Result<SharedEncoderOwnerV1<Self>, SharedEncoderError> {
        SharedEncoderOwnerV1::new(self.encoder_digest, self.generation, self)
    }
}

impl SharedEncoderDriver for CellActivationIdentityEncoderV1 {
    fn encode(
        &mut self,
        request: &SharedEncoderRequestV1,
    ) -> Result<SharedEncoderOutputV1, SharedEncoderDriverError> {
        if request.encoder_digest != self.encoder_digest
            || request.generation != self.generation
            || request.input_features_q24.len() != self.input_width
            || request
                .input_features_q24
                .iter()
                .any(|value| !(0..=MAX_CELL_HEAD_Q24_V1).contains(value))
            || request.input_digest
                != canonical_shared_encoder_input_digest_v1(&request.input_features_q24)
        {
            return Err(SharedEncoderDriverError::Rejected);
        }
        let feature_vector_q24 = request.input_features_q24.clone();
        Ok(SharedEncoderOutputV1 {
            request_id: request.request_id.clone(),
            generation: request.generation,
            encoder_digest: self.encoder_digest,
            input_digest: request.input_digest,
            feature_digest: canonical_shared_encoder_feature_digest_v1(&feature_vector_q24),
            feature_vector_q24,
        })
    }
}

impl FrozenCellActionHeadV1<CellActivationIdentityEncoderV1> {
    /// Cold-load a dense head whose actual feature ABI is this identity recipe.
    /// The caller admits the artifact and source profile; no owner authority is
    /// inferred from matching hashes. The head is evaluated only on execute.
    pub fn from_activation_identity_bytes(
        bytes: &[u8],
        spec: CellActionHeadSpecV1,
    ) -> Result<Self, CellActionHeadErrorV1> {
        if bytes.len() > MAX_CELL_HEAD_ARTIFACT_BYTES_V1
            || spec.artifact_digest.is_zero()
            || spec.source_profile_digest.is_zero()
            || !(5..=256).contains(&spec.source_input_width)
            || Digest32::of_bytes(bytes) != spec.artifact_digest
        {
            return Err(CellActionHeadErrorV1::Binding);
        }
        let artifact =
            CellHeadArtifactV1::from_bytes(bytes).map_err(CellActionHeadErrorV1::Artifact)?;
        let head = artifact.head();
        if head.input_width() != spec.source_input_width {
            return Err(CellActionHeadErrorV1::Binding);
        }
        let encoder = CellActivationIdentityEncoderV1::new(
            spec.source_profile_digest,
            head.generation(),
            spec.source_input_width,
        )
        .and_then(CellActivationIdentityEncoderV1::into_owner)
        .map_err(CellActionHeadErrorV1::Encoder)?;
        Self::from_bytes(bytes, spec, encoder)
    }
}

#[cfg(test)]
#[path = "cell_activation_identity_tests.rs"]
mod tests;
