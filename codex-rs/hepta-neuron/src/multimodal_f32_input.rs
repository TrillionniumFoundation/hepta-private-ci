//! Compatibility facade over the shared pure encoder contract.

#[cfg(test)]
use crate::F32Q24InputError;
#[cfg(test)]
use crate::MultimodalStemError;
#[cfg(test)]
use crate::MultimodalStemProjectionV1;
#[cfg(test)]
use crate::SharedEncoderDriver;
#[cfg(test)]
use crate::SharedEncoderError;
#[cfg(test)]
use crate::SharedEncoderOwnerV1;
#[cfg(test)]
use crate::f32_word_to_q24_v1;
pub use codex_hepta_encoder_core::multimodal_f32_input::ModalityF32InputV1;
pub use codex_hepta_encoder_core::multimodal_f32_input::ModalityF32SpecV1;
pub use codex_hepta_encoder_core::multimodal_f32_input::MultimodalF32BindingV1;
pub use codex_hepta_encoder_core::multimodal_f32_input::MultimodalF32Error;
pub use codex_hepta_encoder_core::multimodal_f32_input::MultimodalF32RequestV1;
pub use codex_hepta_encoder_core::multimodal_f32_input::MultimodalF32SharedBatchV1;
pub use codex_hepta_encoder_core::multimodal_f32_input::MultimodalF32StemV1;
#[cfg(test)]
use codex_hepta_types::Digest32;
#[cfg(test)]
use codex_hepta_types::Generation;
#[cfg(test)]
use codex_hepta_types::StableId;
#[cfg(test)]
use std::fmt;

#[cfg(test)]
#[path = "multimodal_f32_input_tests.rs"]
mod tests;
