//! Shared-feature execution data plane for many lightweight neuron heads.
//!
//! `FeatureSnapshotV1` owns one immutable encoder result and every batch item
//! borrows that result through an `Arc`. The reference backend performs the
//! actual deterministic head computation; it is intentionally authority-free
//! and therefore cannot select, promote, release or invoke a provider.

use std::error::Error as StdError;
use std::fmt;

use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;

#[cfg(test)]
use crate::canonical_feature_vector_digest_v1;

mod backend;
mod microbatch;
mod models;
mod snapshot;

pub use backend::HeadExecutionOutputV1;
pub use backend::ReferenceBackendBatchV1;
pub use backend::WeightedModelBindingV1;
pub use backend::WeightedModelOutputV1;
pub use microbatch::HeadExecutionRequestV1;
pub use microbatch::MicrobatchPlanV1;
pub use microbatch::plan_microbatch_v1;
pub use models::CompatibleModelIndexV1;
pub use models::LightweightHeadV1;
pub use models::RetiredIdRegistryV1;
pub use snapshot::FeatureSnapshotCacheV1;
pub use snapshot::FeatureSnapshotIdentityV1;
pub use snapshot::FeatureSnapshotLineageV1;
pub use snapshot::FeatureSnapshotScopeV1;
pub use snapshot::FeatureSnapshotV1;

const Q24: i128 = 1_i128 << 24;
const OUTPUT_LIMIT_Q24: i64 = (8 * Q24) as i64;
/// Maximum shape accepted by the existing Neuron wire/runtime request.
///
/// The shared feature fixture can retain a larger hidden vector for an
/// offline backend, but a caller crossing the Neuron wire must opt into this
/// narrower contract explicitly.  Keeping the check here prevents a 4096-wide
/// hidden vector from being mistaken for a wire-compatible request.
pub const NEURON_WIRE_MAX_FEATURES_V1: usize = 512;
pub const NEURON_WIRE_MAX_OUTPUTS_V1: usize = 512;
const MAX_FEATURES: usize = 4_096;
const MAX_OUTPUTS: usize = 64;
const MAX_BATCH_ITEMS: usize = 4_096;
const MAX_MODELS: usize = 4_096;
const MAX_CACHE_ENTRIES: usize = 16_384;
const MAX_RETIRED_IDS: usize = 16_384;
/// A production worker must bound one dispatch to keep queue latency and
/// memory use predictable.  Larger input sets are split into independently
/// digested plans by the caller.
pub const MAX_MICROBATCH_REQUESTS_V1: usize = 256;

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct BatchReceiptV1 {
    pub operation: StableId,
    pub digest: Digest32,
    pub authority: AuthorityPosture,
}

impl BatchReceiptV1 {
    fn new(operation: &str, binding: &[&[u8]]) -> Result<Self, DataPlaneError> {
        let mut bytes = b"hepta.neuron.data-plane-receipt.v1\0".to_vec();
        bytes.extend_from_slice(operation.as_bytes());
        bytes.extend_from_slice(
            &u32::try_from(binding.len())
                .unwrap_or(u32::MAX)
                .to_be_bytes(),
        );
        for part in binding {
            bytes.extend_from_slice(&u64::try_from(part.len()).unwrap_or(u64::MAX).to_be_bytes());
            bytes.extend_from_slice(part);
        }
        Ok(Self {
            operation: StableId::new(operation).map_err(|_| DataPlaneError::InvalidIdentifier)?,
            digest: Digest32::of_bytes(&bytes),
            authority: AuthorityPosture::DENY_ALL,
        })
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum DataPlaneError {
    EmptyDigest(&'static str),
    InvalidFeatures,
    FeatureDigestMismatch,
    InvalidHead,
    FeatureWidthMismatch,
    Arithmetic,
    OutputOutOfRange,
    WireDimensionMismatch,
    InvalidIdentifier,
    ModelConflict,
    InvalidRollover,
    InvalidCacheCapacity,
    StaleCacheGeneration,
    CacheCapacityExceeded,
    InvalidBatchSize,
    InvalidMicrobatchPlan,
    DuplicateRequest,
    ModelNotFound,
    ModelRetired,
    ModelGenerationMismatch,
}

impl fmt::Display for DataPlaneError {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl StdError for DataPlaneError {}

fn validate_digest(value: Digest32, field: &'static str) -> Result<(), DataPlaneError> {
    if value.is_zero() {
        return Err(DataPlaneError::EmptyDigest(field));
    }
    Ok(())
}

fn validate_features(features: &[i64]) -> Result<(), DataPlaneError> {
    if features.is_empty()
        || features.len() > MAX_FEATURES
        || features
            .iter()
            .any(|value| !(-8 * Q24 as i64..=8 * Q24 as i64).contains(value))
    {
        return Err(DataPlaneError::InvalidFeatures);
    }
    Ok(())
}

fn tagged_digest(tag: &[u8], encoder_digest: Digest32, input_digest: Digest32) -> Digest32 {
    Digest32::of_parts(&[
        b"hepta.neuron.legacy-feature-identity.v1\0",
        tag,
        encoder_digest.as_array(),
        input_digest.as_array(),
    ])
}

fn append_stable_id(bytes: &mut Vec<u8>, value: &StableId) {
    let raw = value.as_str().as_bytes();
    bytes.extend_from_slice(&(raw.len() as u64).to_be_bytes());
    bytes.extend_from_slice(raw);
}

/// Reference backend evidence v2. Every variable-length field is length
/// prefixed. v1 concatenated request/model identifiers without delimiters, so
/// ("a", "bc") and ("ab", "c") hashed identical preimages for equal outputs.
/// The domain changes deliberately: old v1 evidence cannot be reinterpreted
/// as v2 without explicit, independently reviewed compatibility admission.
struct OutputDigestIdentityV2<'a> {
    request_id: &'a StableId,
    model_id: &'a StableId,
    generation: Generation,
    head_digest: Digest32,
    encoder_digest: Digest32,
    input_digest: Digest32,
    identity_digest: Digest32,
}

fn digest_output(identity: OutputDigestIdentityV2<'_>, output: &[i64]) -> Digest32 {
    let mut bytes = b"hepta.neuron.reference-backend-output.v2\0".to_vec();
    append_stable_id(&mut bytes, identity.request_id);
    append_stable_id(&mut bytes, identity.model_id);
    bytes.extend_from_slice(&identity.generation.get().to_be_bytes());
    bytes.extend_from_slice(identity.head_digest.as_array());
    bytes.extend_from_slice(identity.encoder_digest.as_array());
    bytes.extend_from_slice(identity.input_digest.as_array());
    bytes.extend_from_slice(identity.identity_digest.as_array());
    bytes.extend_from_slice(
        &u64::try_from(output.len())
            .unwrap_or(u64::MAX)
            .to_be_bytes(),
    );
    for value in output {
        bytes.extend_from_slice(&value.to_be_bytes());
    }
    Digest32::of_bytes(&bytes)
}

#[cfg(test)]
#[path = "data_plane_tests.rs"]
mod tests;
