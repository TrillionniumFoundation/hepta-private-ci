//! Additive shared-Stem/Q24-to-Neuron boundary for external owner integration.
//!
//! The supplied access context is **not authenticated by this pure module**:
//! host inference.control must independently authenticate principal, scope,
//! authority epoch, grant, current generation, artifact selection and final use.
//! Matching digests or successful construction is NEVER production permission.
//!
//! A feature may be reused across Cell Heads only inside the same validated
//! scope/principal/stem-generation binding. This buffer is not a cache owner.
use std::error::Error as StdError;
use std::fmt;
use std::sync::Arc;

use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;

use crate::NeuronFeatureRequestV1;
use crate::NeuronFeatureRequestViewV1;
use crate::neuron_feature_request_digest_v1;

const Q24: i64 = 1 << 24;
const MAX_Q24: i64 = 8 * Q24;
const MAX_FEATURE_WIDTH: usize = 512;

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct StemFeatureRefV1 {
    pub scope_id: StableId,
    pub principal_id: StableId,
    pub stem_model_id: StableId,
    pub stem_generation: Generation,
    pub authority_epoch: u64,
    pub lease_expires_at_ms: u64,
    pub stem_weights_digest: Digest32,
    pub tokenizer_digest: Digest32,
    pub preprocessor_digest: Digest32,
    pub projection_digest: Digest32,
    pub input_digest: Digest32,
    pub feature_digest: Digest32,
    pub feature_width: usize,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct StemAccessContextV1 {
    pub scope_id: StableId,
    pub principal_id: StableId,
    pub stem_generation: Generation,
    pub authority_epoch: u64,
    pub now_ms: u64,
    /// A security **claim**, not evidence of independent authentication.
    pub revocation_observed: bool,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct StemHeadBindingV1 {
    pub request_id: StableId,
    pub head_model_id: StableId,
    pub head_digest: Digest32,
    pub head_weights_digest: Digest32,
    pub required_stem_model_id: StableId,
    pub required_stem_generation: Generation,
    pub required_encoder_digest: Digest32,
    pub required_tokenizer_digest: Digest32,
    pub required_preprocessor_digest: Digest32,
    pub required_projection_digest: Digest32,
    pub required_feature_width: usize,
    pub expected_output_width: usize,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct BoundStemNeuronRequestV1 {
    pub request: NeuronFeatureRequestV1,
    pub feature_ref_digest: Digest32,
    pub authority: AuthorityPosture,
}

/// Immutable, in-process Q24 *buffer*, not a second Stem authority owner.
///
/// The source descriptor is an unverified claim at construction. Callers must
/// retrieve an independently authenticated, fresh StemAccessContextV1 from
/// the one inference-control owner for EACH dispatch/final use. Only then may
/// a returned borrowed view be handed to the separately authorized executor.
#[derive(Clone, Debug)]
pub struct SharedStemQ24BufferV1 {
    source: StemFeatureRefV1,
    values: Arc<[i64]>,
    // Cached immutable source IDs are *not* an access grant. Every borrow
    // still checks current principal, scope, epoch, lease and Head identity.
    pipeline_digest: Digest32,
    feature_ref_digest: Digest32,
}

impl SharedStemQ24BufferV1 {
    /// Consumes the original bounded Vec once; Arc clones share one allocation.
    /// An exact Q24 content digest is required but is NOT a signature.
    pub fn from_unverified_source(
        source: StemFeatureRefV1,
        values: Vec<i64>,
    ) -> Result<Self, StemFeatureBindingError> {
        if source.feature_digest.is_zero() {
            return Err(StemFeatureBindingError::EmptyDigest);
        }
        if values.len() != source.feature_width {
            return Err(StemFeatureBindingError::InvalidFeatureWidth);
        }
        if stem_feature_vector_digest_v1(&values)? != source.feature_digest {
            return Err(StemFeatureBindingError::FeatureDigestMismatch);
        }
        let pipeline_digest = stem_encoder_pipeline_digest_v1(&source)?;
        let feature_ref_digest = stem_feature_ref_digest_v1(&source);
        Ok(Self {
            source,
            values: Arc::from(values.into_boxed_slice()),
            pipeline_digest,
            feature_ref_digest,
        })
    }

    /// Borrow features for exactly one selected Head. This executes the
    /// SAME Principal/Scope/Epoch/Generation/Lease/Revocation/Head gates as
    /// the historical owned V1 binding, not a weakened cache-only check.
    ///
    /// Neither this buffer nor the returned view grants model dispatch.
    pub fn borrow_for_head<'a>(
        &'a self,
        current_access_claim: &StemAccessContextV1,
        selected_head: &'a StemHeadBindingV1,
    ) -> Result<StemFeatureRequestViewV1<'a>, StemFeatureBindingError> {
        // This Arc buffer was content-checked at construction and is
        // immutable thereafter. Revalidate live access + selected Head for
        // EVERY use, without rehashing the same Q24 bytes for each Cell.
        borrow_stem_feature_request_checked_v1(
            &self.source,
            current_access_claim,
            selected_head,
            self.values.as_ref(),
            FeatureDigestVerification::ImmutableBufferVerified {
                pipeline_digest: self.pipeline_digest,
                feature_ref_digest: self.feature_ref_digest,
            },
        )
    }

    /// Legacy owned V1 serialization with one *necessary* feature Vec copy.
    /// All Principal/Scope/Epoch/Lease/Generation/Revocation/Head gates are
    /// rechecked on the supplied CURRENT owner claim before allocating.
    /// The private Arc's previously verified bytes need not be rehashed.
    ///
    /// Does NOT consume or establish signed Final-use authority.
    pub fn materialize_owned_for_head(
        &self,
        current_access_claim: &StemAccessContextV1,
        selected_head: &StemHeadBindingV1,
    ) -> Result<BoundStemNeuronRequestV1, StemFeatureBindingError> {
        self.borrow_for_head(current_access_claim, selected_head)?
            .materialize_owned_v1()
    }
}

/// An in-process, *borrow-only* view of the existing Stem-to-Neuron V1
/// request. A fresh externally authenticated owner admission and final-use
/// fence are required for any actual execution. This view is NEVER a grant.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct StemFeatureRequestViewV1<'a> {
    request: NeuronFeatureRequestViewV1<'a>,
    feature_ref_digest: Digest32,
}

impl<'a> StemFeatureRequestViewV1<'a> {
    /// Read-only access to the validated Q24 vector. This does not grant
    /// authorization to dispatch it or keep using it after revocation.
    #[must_use]
    pub fn feature_vector_q24(&self) -> &[i64] {
        self.request.feature_vector_q24
    }

    #[must_use]
    pub fn feature_ref_digest(&self) -> Digest32 {
        self.feature_ref_digest
    }

    #[must_use]
    pub fn authority(&self) -> AuthorityPosture {
        AuthorityPosture::DENY_ALL
    }

    /// Revalidate the exact original feature/Head against newly supplied
    /// access claims immediately before moving into a legacy V1 request.
    /// The caller must obtain these claims from the *real authenticated owner*;
    /// this pure function cannot establish their authenticity or final-use.
    pub fn materialize_owned_after_refresh(
        &self,
        source: &StemFeatureRefV1,
        access: &StemAccessContextV1,
        selected_head: &StemHeadBindingV1,
    ) -> Result<BoundStemNeuronRequestV1, StemFeatureBindingError> {
        let current = borrow_stem_feature_request_v1(
            source,
            access,
            selected_head,
            self.feature_vector_q24(),
        )?;
        if current != *self {
            return Err(StemFeatureBindingError::IncompatibleHead);
        }
        current.materialize_owned_v1()
    }

    /// Explicit owned-wire boundary: one feature allocation is intentionally
    /// made ONLY when a legacy V1 consumer actually requires an owned request.
    /// The exact original V1 request digest is retained and checked.
    /// Private to the binding module: callers must use refreshed claims.
    fn materialize_owned_v1(&self) -> Result<BoundStemNeuronRequestV1, StemFeatureBindingError> {
        let request = NeuronFeatureRequestV1 {
            request_id: (*self.request.request_id).clone(),
            generation: self.request.generation,
            model_id: (*self.request.model_id).clone(),
            encoder_digest: self.request.encoder_digest,
            head_digest: self.request.head_digest,
            weights_digest: self.request.weights_digest,
            input_digest: self.request.input_digest,
            feature_vector_q24: self.request.feature_vector_q24.to_vec(),
            expected_output_width: self.request.expected_output_width,
        };
        neuron_feature_request_digest_v1(&request)
            .map_err(|_| StemFeatureBindingError::InvalidNeuronRequest)?;
        Ok(BoundStemNeuronRequestV1 {
            request,
            feature_ref_digest: self.feature_ref_digest,
            authority: AuthorityPosture::DENY_ALL,
        })
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum StemFeatureBindingError {
    EmptyDigest,
    ScopeMismatch,
    PrincipalMismatch,
    GenerationMismatch,
    AuthorityEpochMismatch,
    LeaseExpired,
    Revoked,
    InvalidFeatureWidth,
    InvalidFeatureValue,
    FeatureDigestMismatch,
    InvalidHead,
    IncompatibleHead,
    InvalidNeuronRequest,
}

impl fmt::Display for StemFeatureBindingError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(f, "{self:?}")
    }
}
impl StdError for StemFeatureBindingError {}

/// Deterministic research-side digest of the exact signed Q24 vector.
/// This digest is **not** a signed worker observation, inference receipt,
/// or replacement for the Neuron request digest.
pub fn stem_feature_vector_digest_v1(values: &[i64]) -> Result<Digest32, StemFeatureBindingError> {
    if values.is_empty() || values.len() > MAX_FEATURE_WIDTH {
        return Err(StemFeatureBindingError::InvalidFeatureWidth);
    }
    let mut bytes = b"hepta.inference.stem-feature-vector.v1".to_vec();
    bytes.extend_from_slice(&(values.len() as u32).to_be_bytes());
    for value in values {
        if !(-MAX_Q24..=MAX_Q24).contains(value) {
            return Err(StemFeatureBindingError::InvalidFeatureValue);
        }
        bytes.extend_from_slice(&value.to_be_bytes());
    }
    Ok(Digest32::of_bytes(&bytes))
}

/// Immutable identity for the complete frozen Stem feature pipeline.
///
/// The encoder digest must bind the tokenizer, preprocessing, model weights,
/// Matryoshka/quantization projection, feature dimension and generation.
/// Using *only* the model weights digest would permit incompatible features
/// to masquerade as the same encoder across different Cell Heads.
pub fn stem_encoder_pipeline_digest_v1(
    source: &StemFeatureRefV1,
) -> Result<Digest32, StemFeatureBindingError> {
    if !(1..=MAX_FEATURE_WIDTH).contains(&source.feature_width) {
        return Err(StemFeatureBindingError::InvalidFeatureWidth);
    }
    let mut bytes = b"hepta.inference.stem-encoder-pipeline.v1".to_vec();
    let model_id = source.stem_model_id.to_string();
    bytes.extend_from_slice(&(model_id.len() as u32).to_be_bytes());
    bytes.extend_from_slice(model_id.as_bytes());
    bytes.extend_from_slice(&source.stem_generation.get().to_be_bytes());
    bytes.extend_from_slice(&(source.feature_width as u32).to_be_bytes());
    for digest in [
        source.stem_weights_digest,
        source.tokenizer_digest,
        source.preprocessor_digest,
        source.projection_digest,
    ] {
        bytes.extend_from_slice(digest.as_array());
    }
    Ok(Digest32::of_bytes(&bytes))
}

/// Pure, fail-closed assembly of an existing NeuronFeatureRequestV1.
/// An owner MUST perform real final-use admission and subsequently dispatch
/// the returned request, verify its terminal result and CAS the checkpoint.
pub fn bind_stem_feature_request_v1(
    source: &StemFeatureRefV1,
    access: &StemAccessContextV1,
    selected_head: StemHeadBindingV1,
    vector_q24: &[i64],
) -> Result<BoundStemNeuronRequestV1, StemFeatureBindingError> {
    // Keep exact historical owned V1 wire/digest semantics. Any native
    // feature-sharing optimization must leave this replay pathway intact.
    borrow_stem_feature_request_v1(source, access, &selected_head, vector_q24)?
        .materialize_owned_v1()
}

/// Validate exact existing Stem/Head constraints and return a borrowed vector
/// view without calling `to_vec`. The caller must re-query the *actual*
/// authority owner at final use; the supplied StemAccessContextV1 is only a
/// claim and this pure function cannot verify independent signatures.
pub fn borrow_stem_feature_request_v1<'a>(
    source: &StemFeatureRefV1,
    access: &StemAccessContextV1,
    selected_head: &'a StemHeadBindingV1,
    vector_q24: &'a [i64],
) -> Result<StemFeatureRequestViewV1<'a>, StemFeatureBindingError> {
    // Caller-owned slices can change; they ALWAYS need a fresh full digest.
    borrow_stem_feature_request_checked_v1(
        source,
        access,
        selected_head,
        vector_q24,
        FeatureDigestVerification::RecomputeOnEveryUse,
    )
}

/// Private proof selector; only the immutable buffer constructor may choose
/// ImmutableBufferVerified, after validating the full Q24 content digest.
/// This is NOT an authority proof; Principal/Scope/Epoch/Lease/Revocation and
/// selected Head are checked again for every use in both paths.
#[derive(Clone, Copy)]
enum FeatureDigestVerification {
    RecomputeOnEveryUse,
    // Only the private immutable-storage API can construct this value.
    // The digest identities were computed against the same private source.
    ImmutableBufferVerified {
        pipeline_digest: Digest32,
        feature_ref_digest: Digest32,
    },
}

fn borrow_stem_feature_request_checked_v1<'a>(
    source: &StemFeatureRefV1,
    access: &StemAccessContextV1,
    selected_head: &'a StemHeadBindingV1,
    vector_q24: &'a [i64],
    feature_verification: FeatureDigestVerification,
) -> Result<StemFeatureRequestViewV1<'a>, StemFeatureBindingError> {
    for digest in [
        source.stem_weights_digest,
        source.tokenizer_digest,
        source.preprocessor_digest,
        source.projection_digest,
        source.input_digest,
        source.feature_digest,
        selected_head.head_digest,
        selected_head.head_weights_digest,
        selected_head.required_encoder_digest,
        selected_head.required_tokenizer_digest,
        selected_head.required_preprocessor_digest,
        selected_head.required_projection_digest,
    ] {
        if digest.is_zero() {
            return Err(StemFeatureBindingError::EmptyDigest);
        }
    }
    if source.scope_id != access.scope_id {
        return Err(StemFeatureBindingError::ScopeMismatch);
    }
    if source.principal_id != access.principal_id {
        return Err(StemFeatureBindingError::PrincipalMismatch);
    }
    if source.stem_generation != access.stem_generation {
        return Err(StemFeatureBindingError::GenerationMismatch);
    }
    if source.authority_epoch == 0 || source.authority_epoch != access.authority_epoch {
        return Err(StemFeatureBindingError::AuthorityEpochMismatch);
    }
    if access.revocation_observed {
        return Err(StemFeatureBindingError::Revoked);
    }
    if access.now_ms >= source.lease_expires_at_ms {
        return Err(StemFeatureBindingError::LeaseExpired);
    }
    if vector_q24.len() != source.feature_width {
        return Err(StemFeatureBindingError::InvalidFeatureWidth);
    }
    // Rehash arbitrary caller slices as before. The trusted immutable-buffer
    // path was verified exactly once at construction, and Arc<[i64]> cannot
    // be mutated using the safe APIs exposed by this crate.
    if matches!(
        feature_verification,
        FeatureDigestVerification::RecomputeOnEveryUse
    ) && stem_feature_vector_digest_v1(vector_q24)? != source.feature_digest
    {
        return Err(StemFeatureBindingError::FeatureDigestMismatch);
    }
    if selected_head.expected_output_width == 0 || selected_head.expected_output_width > 512 {
        return Err(StemFeatureBindingError::InvalidHead);
    }
    let pipeline_digest = match feature_verification {
        FeatureDigestVerification::RecomputeOnEveryUse => stem_encoder_pipeline_digest_v1(source)?,
        FeatureDigestVerification::ImmutableBufferVerified {
            pipeline_digest, ..
        } => pipeline_digest,
    };
    if selected_head.required_stem_model_id != source.stem_model_id
        || selected_head.required_stem_generation != source.stem_generation
        || selected_head.required_encoder_digest != pipeline_digest
        || selected_head.required_tokenizer_digest != source.tokenizer_digest
        || selected_head.required_preprocessor_digest != source.preprocessor_digest
        || selected_head.required_projection_digest != source.projection_digest
        || selected_head.required_feature_width != source.feature_width
    {
        return Err(StemFeatureBindingError::IncompatibleHead);
    }
    let feature_ref_digest = match feature_verification {
        FeatureDigestVerification::RecomputeOnEveryUse => stem_feature_ref_digest_v1(source),
        FeatureDigestVerification::ImmutableBufferVerified {
            feature_ref_digest, ..
        } => feature_ref_digest,
    };
    Ok(StemFeatureRequestViewV1 {
        request: NeuronFeatureRequestViewV1 {
            request_id: &selected_head.request_id,
            generation: source.stem_generation,
            model_id: &selected_head.head_model_id,
            encoder_digest: pipeline_digest,
            head_digest: selected_head.head_digest,
            weights_digest: selected_head.head_weights_digest,
            input_digest: source.input_digest,
            feature_vector_q24: vector_q24,
            expected_output_width: selected_head.expected_output_width,
        },
        feature_ref_digest,
    })
}

/// Stable V1 source reference identity. It contains immutable source
/// metadata, never caller-supplied current access claims. This digest is an
/// identity marker, NOT a verified signature or authorization capability.
fn stem_feature_ref_digest_v1(source: &StemFeatureRefV1) -> Digest32 {
    let mut bytes = b"hepta.inference.stem-feature-ref.v1".to_vec();
    for id in [
        &source.scope_id,
        &source.principal_id,
        &source.stem_model_id,
    ] {
        let raw = id.to_string();
        bytes.extend_from_slice(&(raw.len() as u32).to_be_bytes());
        bytes.extend_from_slice(raw.as_bytes());
    }
    bytes.extend_from_slice(&source.stem_generation.get().to_be_bytes());
    bytes.extend_from_slice(&source.authority_epoch.to_be_bytes());
    bytes.extend_from_slice(&source.lease_expires_at_ms.to_be_bytes());
    bytes.extend_from_slice(&(source.feature_width as u32).to_be_bytes());
    for digest in [
        source.stem_weights_digest,
        source.tokenizer_digest,
        source.preprocessor_digest,
        source.projection_digest,
        source.input_digest,
        source.feature_digest,
    ] {
        bytes.extend_from_slice(digest.as_array());
    }
    Digest32::of_bytes(&bytes)
}

#[cfg(test)]
#[path = "stem_feature_binding_tests.rs"]
mod tests;
