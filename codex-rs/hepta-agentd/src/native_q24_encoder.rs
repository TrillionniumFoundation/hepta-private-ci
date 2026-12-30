//! Selected, bounded base/adapter weights for a Native-request Q24 encoder.
//! Loading and numerical identity are not execution, training or adoption grants.
use codex_hepta_learning_artifacts::ArtifactClosureError;
use codex_hepta_learning_artifacts::ArtifactSelectionError;
use codex_hepta_learning_artifacts::CellParameterBundleErrorV1;
use codex_hepta_learning_artifacts::LearningArtifactOwnerServiceError;
use codex_hepta_learning_artifacts::PinnedCandidateLoadError;
use codex_hepta_types::Digest32;

#[path = "native_q24_encoder_parameters.rs"]
mod parameters;
#[path = "native_q24_encoder_binding.rs"]
mod binding;
#[path = "native_q24_encoder_owner.rs"]
mod owner;
pub use parameters::NativeQ24AffineRoleV1;
pub use parameters::NativeQ24AffineV1;
pub use parameters::native_q24_encoder_digest_v1;
pub use binding::NativeQ24EncoderBindingV1;
pub use owner::CurrentNativeQ24EncoderV1;
pub use owner::LoadedNativeQ24EncoderV1;
pub use owner::NativeQ24EncoderMaterialV1;
pub use owner::NativeQ24EncoderSelectionsV1;

const SCHEMA: &str = "hepta.native-q24-affine-parameters.v1";
const MAX_BYTES: usize = 1024 * 1024;

pub fn native_q24_affine_schema_v1() -> Digest32 { Digest32::of_bytes(SCHEMA.as_bytes()) }

/// Complete original TurnStartParams UTF-8 bytes / 256 in raw Q24. This is
/// exactly the existing Native transport profile, not a text tokenizer.
pub fn native_cell_request_bytes_profile_v1() -> Digest32 {
    Digest32::of_bytes(b"hepta.native-cell.complete-turn-start.bytes-over-256.q24.v1\0")
}

/// Two complete affine operators, each with existing Q24 nearest-even division
/// then bias and +/-8 rejection. Base input is explicitly right-zero-padded to
/// its declared width; original length remains in the request/plan binding.
pub fn native_q24_encoder_law_v1() -> Digest32 {
    Digest32::of_bytes(b"hepta.native-cell.base-adapter.q24-rne.bias.reject8.right-zero-pad.v1\0")
}

#[derive(Debug, thiserror::Error)]
pub enum NativeQ24EncoderArtifactErrorV1 {
    #[error("native Q24 encoder binding: {0}")]
    Binding(&'static str),
    #[error("native Q24 encoder encoding: {0}")]
    Encoding(#[from] serde_json::Error),
    #[error("native Q24 encoder current head: {0}")]
    Head(#[from] crate::CellHeadPublicationErrorV1),
    #[error("native Q24 encoder bundle: {0}")]
    Bundle(#[from] CellParameterBundleErrorV1),
    #[error("native Q24 encoder artifact owner: {0}")]
    Owner(#[from] LearningArtifactOwnerServiceError),
    #[error("native Q24 encoder selection: {0}")]
    Selection(#[from] ArtifactSelectionError),
    #[error("native Q24 encoder manifest: {0}")]
    Manifest(#[from] ArtifactClosureError),
    #[error("native Q24 encoder pinned bytes: {0}")]
    Pin(#[from] PinnedCandidateLoadError),
}
