//! Compatibility facade over the shared pure encoder contract.

#[cfg(test)]
use crate::MultimodalStemOutputV1;
#[cfg(test)]
use crate::SharedEncoderDriver;
#[cfg(test)]
use crate::SharedEncoderError;
#[cfg(test)]
use crate::SharedEncoderOwnerV1;
#[cfg(test)]
use crate::SharedEncoderRequestV1;
pub use codex_hepta_encoder_core::multimodal_shared_encoder::MultimodalSharedFeatureBatchV1;
pub use codex_hepta_encoder_core::multimodal_shared_encoder::encode_multimodal_for_cells_v1;
#[cfg(test)]
use codex_hepta_types::Digest32;
#[cfg(test)]
use codex_hepta_types::StableId;

#[cfg(test)]
#[path = "multimodal_shared_encoder_tests.rs"]
mod tests;
