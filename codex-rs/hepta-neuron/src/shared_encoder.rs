//! Compatibility facade over the shared pure encoder contract.

pub use codex_hepta_encoder_core::shared_encoder::MAX_SHARED_ENCODER_CELLS_V1;
pub use codex_hepta_encoder_core::shared_encoder::MAX_SHARED_ENCODER_FEATURES_V1;
pub use codex_hepta_encoder_core::shared_encoder::SharedEncoderDriver;
pub use codex_hepta_encoder_core::shared_encoder::SharedEncoderDriverError;
pub use codex_hepta_encoder_core::shared_encoder::SharedEncoderError;
pub use codex_hepta_encoder_core::shared_encoder::SharedEncoderOutputV1;
pub use codex_hepta_encoder_core::shared_encoder::SharedEncoderOwnerV1;
pub use codex_hepta_encoder_core::shared_encoder::SharedEncoderRequestV1;
pub use codex_hepta_encoder_core::shared_encoder::SharedFeatureBatchV1;
pub use codex_hepta_encoder_core::shared_encoder::canonical_shared_encoder_feature_digest_v1;
pub use codex_hepta_encoder_core::shared_encoder::canonical_shared_encoder_input_digest_v1;
pub use codex_hepta_encoder_core::shared_encoder::canonical_shared_encoder_space_digest_v1;
pub(crate) use codex_hepta_encoder_core::shared_encoder::validate_input_features;
#[cfg(test)]
use codex_hepta_types::Digest32;
#[cfg(test)]
use codex_hepta_types::Generation;
#[cfg(test)]
use codex_hepta_types::StableId;
#[cfg(test)]
use std::fmt;
#[cfg(test)]
use std::sync::Arc;

impl codex_hepta_encoder_core::SharedEncoderRuntimeConfigV1 for crate::NeuronRuntimeConfigV1 {
    fn shared_encoder_feature_space_v1(
        &self,
    ) -> codex_hepta_encoder_core::SharedEncoderFeatureSpaceV1 {
        codex_hepta_encoder_core::SharedEncoderFeatureSpaceV1 {
            generation: self.generation,
            encoder_digest: self.encoder_digest,
            tokenizer_digest: self.tokenizer_digest,
            preprocessor_digest: self.preprocessor_digest,
            normalization_digest: self.normalization_digest,
            quantization_digest: self.quantization_digest,
            input_feature_dimension: self.input_feature_dimension,
        }
    }
}

#[cfg(test)]
#[path = "shared_encoder_runtime_fence_tests.rs"]
mod runtime_fence_tests;
#[cfg(test)]
#[path = "shared_encoder_runtime_tests.rs"]
mod runtime_tests;
#[cfg(test)]
#[path = "shared_encoder_tests.rs"]
mod tests;
