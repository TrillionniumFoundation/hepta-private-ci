//! Shared encoder identities, tensor conversion, and bounded driver contracts.
//! Concrete execution and durable ownership remain in the caller.

#![forbid(unsafe_code)]

pub mod f32_q24_input;
pub mod multimodal_f32_input;
pub mod multimodal_shared_encoder;
pub mod multimodal_stem;
pub mod shared_encoder;

pub use f32_q24_input::F32Q24InputError;
pub use f32_q24_input::f32_word_to_q24_v1;
pub use multimodal_f32_input::ModalityF32InputV1;
pub use multimodal_f32_input::ModalityF32SpecV1;
pub use multimodal_f32_input::MultimodalF32BindingV1;
pub use multimodal_f32_input::MultimodalF32Error;
pub use multimodal_f32_input::MultimodalF32RequestV1;
pub use multimodal_f32_input::MultimodalF32SharedBatchV1;
pub use multimodal_f32_input::MultimodalF32StemV1;
pub use multimodal_shared_encoder::MultimodalSharedFeatureBatchV1;
pub use multimodal_shared_encoder::encode_multimodal_for_cells_v1;
pub use multimodal_stem::MAX_MULTIMODAL_FEATURES_V1;
pub use multimodal_stem::MAX_MULTIMODAL_INPUT_WIDTH_V1;
pub use multimodal_stem::MAX_MULTIMODAL_MODALITIES_V1;
pub use multimodal_stem::MAX_MULTIMODAL_OUTPUT_WIDTH_V1;
pub use multimodal_stem::MAX_MULTIMODAL_PROJECTOR_PARAMS_V1;
pub use multimodal_stem::MAX_MULTIMODAL_Q24_V1;
pub use multimodal_stem::ModalityInputV1;
pub use multimodal_stem::ModalityProjectorV1;
pub use multimodal_stem::MultimodalStemError;
pub use multimodal_stem::MultimodalStemOutputV1;
pub use multimodal_stem::MultimodalStemProjectionV1;
pub use multimodal_stem::MultimodalStemRequestV1;
pub use multimodal_stem::canonical_modality_projector_digest_v1;
pub use multimodal_stem::canonical_multimodal_manifest_digest_v1;
pub use multimodal_stem::canonical_multimodal_source_digest_v1;
pub use multimodal_stem::canonical_multimodal_stem_digest_v1;
pub use shared_encoder::MAX_SHARED_ENCODER_CELLS_V1;
pub use shared_encoder::MAX_SHARED_ENCODER_FEATURES_V1;
pub use shared_encoder::SharedEncoderDriver;
pub use shared_encoder::SharedEncoderDriverError;
pub use shared_encoder::SharedEncoderError;
pub use shared_encoder::SharedEncoderFeatureSpaceV1;
pub use shared_encoder::SharedEncoderOutputV1;
pub use shared_encoder::SharedEncoderOwnerV1;
pub use shared_encoder::SharedEncoderRequestV1;
pub use shared_encoder::SharedEncoderRuntimeConfigV1;
pub use shared_encoder::SharedFeatureBatchV1;
pub use shared_encoder::canonical_shared_encoder_feature_digest_v1;
pub use shared_encoder::canonical_shared_encoder_input_digest_v1;
pub use shared_encoder::canonical_shared_encoder_space_digest_v1;
