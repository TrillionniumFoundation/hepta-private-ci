//! Compatibility facade over the shared pure encoder contract.

pub use codex_hepta_encoder_core::multimodal_stem::MAX_MULTIMODAL_FEATURES_V1;
pub use codex_hepta_encoder_core::multimodal_stem::MAX_MULTIMODAL_INPUT_WIDTH_V1;
pub use codex_hepta_encoder_core::multimodal_stem::MAX_MULTIMODAL_MODALITIES_V1;
pub use codex_hepta_encoder_core::multimodal_stem::MAX_MULTIMODAL_OUTPUT_WIDTH_V1;
pub use codex_hepta_encoder_core::multimodal_stem::MAX_MULTIMODAL_PROJECTOR_PARAMS_V1;
pub use codex_hepta_encoder_core::multimodal_stem::MAX_MULTIMODAL_Q24_V1;
pub use codex_hepta_encoder_core::multimodal_stem::ModalityInputV1;
pub use codex_hepta_encoder_core::multimodal_stem::ModalityProjectorV1;
pub use codex_hepta_encoder_core::multimodal_stem::MultimodalStemError;
pub use codex_hepta_encoder_core::multimodal_stem::MultimodalStemOutputV1;
pub use codex_hepta_encoder_core::multimodal_stem::MultimodalStemProjectionV1;
pub use codex_hepta_encoder_core::multimodal_stem::MultimodalStemRequestV1;
pub use codex_hepta_encoder_core::multimodal_stem::canonical_modality_projector_digest_v1;
pub use codex_hepta_encoder_core::multimodal_stem::canonical_multimodal_manifest_digest_v1;
pub use codex_hepta_encoder_core::multimodal_stem::canonical_multimodal_source_digest_v1;
pub use codex_hepta_encoder_core::multimodal_stem::canonical_multimodal_stem_digest_v1;
#[cfg(test)]
use codex_hepta_types::Digest32;
#[cfg(test)]
use codex_hepta_types::Generation;
#[cfg(test)]
use codex_hepta_types::StableId;
#[cfg(test)]
use std::fmt;

#[cfg(test)]
#[path = "multimodal_stem_tests.rs"]
mod tests;
