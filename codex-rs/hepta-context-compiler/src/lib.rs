//! Source-aware context compiler.
//!
//! Trusted instructions and untrusted evidence remain separate sections. The
//! compiler accepts digests, never raw secrets, and cannot call a model.

#![forbid(unsafe_code)]

use std::collections::BTreeSet;
use std::error::Error as StdError;
use std::fmt;

use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

mod artifact_tokenizer;
mod candidate_bound;
#[cfg(feature = "hia-native")]
mod context_v1_selection_native;
mod developer_serializer;
mod error_code;
mod generation_tokenizer;
mod memory_cell;
mod provider_bound_delivery;
#[path = "provider_bound.rs"]
mod provider_bound_impl;
mod provider_delivery;
mod provider_request;
#[path = "qualified_codec.rs"]
mod qualified_codec_impl;
mod redacted;
mod requirements;
mod signed_admission;
mod snapshot_lineage;
mod v2;
mod wire;

pub use artifact_tokenizer::ExactTokenizerArtifactRuntimeV1;
pub use artifact_tokenizer::ExactTokenizerArtifactV1;
pub use candidate_bound::CandidateBoundContextCompilationReceipt;
pub use candidate_bound::compile_candidate_bound;
pub use candidate_bound::compile_candidate_bound_with_requirements;
pub use generation_tokenizer::GenerationTokenizerArtifactRuntimeV1;
pub use generation_tokenizer::GenerationTokenizerArtifactV1;
pub use generation_tokenizer::GenerationTokenizerAttemptReadinessV1;
pub use generation_tokenizer::GenerationTokenizerSelectionV1;
pub use memory_cell::MAX_MEMORY_CELL_EVIDENCE_BYTES_V1;
pub use memory_cell::MemoryCellEvidenceV1;
pub use memory_cell::realize_memory_cell_evidence_v1;
pub use provider_bound_delivery::VerifiedProviderBoundDeliveryReceiptV2;
pub use provider_bound_delivery::observe_provider_bound_delivery_v2;
pub use provider_request::CanonicalContextSegmentKindV2;
pub use provider_request::CanonicalContextSegmentV2;
pub use provider_request::CanonicalSerializedContextV2;
pub use provider_request::ExactProviderRequestTokenizerV2;
pub use provider_request::ExactTokenizerIdentityV2;
pub use provider_request::MAX_CANONICAL_CONTEXT_SEGMENTS_V2;
pub use provider_request::MAX_PROVIDER_FINAL_REQUEST_BYTES_V2;
pub use provider_request::MAX_PROVIDER_ID_BYTES_V2;
pub use provider_request::MAX_PROVIDER_MODEL_BYTES_V2;
pub use provider_request::MAX_PROVIDER_REQUEST_SEGMENTS_V2;
pub use provider_request::ProviderBoundDeliveryPreparationRecordV2;
pub use provider_request::ProviderBoundDeliveryPreparationV2;
pub use provider_request::ProviderBoundDeliveryReceiptV2;
pub use provider_request::ProviderBoundTerminalV2;
pub use provider_request::ProviderFinalRequestProofV2;
pub use provider_request::ProviderFinalRequestTokenizationV2;
pub use provider_request::ProviderRequestProofErrorV2;
pub use provider_request::ProviderRequestSegmentKindV2;
pub use provider_request::ProviderRequestSegmentMapV2;
pub use provider_request::ProviderRequestSegmentV2;
pub use provider_request::VerifiedAdmissionSnapshotSuccessorV2;
pub use provider_request::canonical_context_text_serializer_digest_v3;
pub use provider_request::canonical_context_text_template_digest_v3;
pub use provider_request::prepare_provider_bound_delivery_v2;
pub use provider_request::record_canonical_serialization_v2;
pub use provider_request::record_canonical_text_serialization_v3;
pub use provider_request::verify_typed_admission_snapshot_successor_v2;
/// Canonical-payload provider proofs with their own V2 digest domains.
///
/// These records are distinct from the provider-request proofs exported at the
/// crate root. Keep serialization, tokenizer, successor and delivery records
/// within one namespace; no conversion between the proof domains is implied.
pub mod provider_bound {
    pub use super::provider_bound_impl::CanonicalContextCoverageV2;
    pub use super::provider_bound_impl::CanonicalContextPayloadV2;
    pub use super::provider_bound_impl::CanonicalContextSegmentKindV2;
    pub use super::provider_bound_impl::CanonicalContextSegmentV2;
    pub use super::provider_bound_impl::CanonicalContextSerializerV2;
    pub use super::provider_bound_impl::CanonicalSerializedContextProofV2;
    pub use super::provider_bound_impl::ExactProviderRequestTokenizerV2;
    pub use super::provider_bound_impl::FinalProviderRequestTokenizationV2;
    pub use super::provider_bound_impl::MAX_PROVIDER_REQUEST_BYTES_V2;
    pub use super::provider_bound_impl::MAX_PROVIDER_REQUEST_SEGMENTS_V2;
    pub use super::provider_bound_impl::ProviderBoundContextErrorV2;
    pub use super::provider_bound_impl::ProviderRequestFramingPolicyV2;
    pub use super::provider_bound_impl::ProviderRequestSegmentKindV2;
    pub use super::provider_bound_impl::ProviderRequestSegmentV2;
    pub use super::provider_bound_impl::ProviderTokenizerIdentityV2;
    pub use super::provider_bound_impl::VerifiedAdmissionSnapshotSuccessorV2;
    pub use super::provider_bound_impl::VerifiedProviderRequestV2;
    pub use super::provider_bound_impl::canonical_context_serializer_digest;
    pub use super::provider_bound_impl::prepare_delivery_from_successor_v2;
    pub use super::provider_bound_impl::record_canonical_serialization_v2;
    pub use super::provider_bound_impl::tokenize_verified_provider_request_v2;
    pub use super::provider_bound_impl::verify_provider_request_coverage_v2;
    pub use super::provider_bound_impl::verify_typed_admission_snapshot_successor_v2;
    pub use super::provider_delivery::ProviderBoundDeliveryErrorV2;
    pub use super::provider_delivery::ProviderBoundDeliveryReceiptV2;
    pub use super::provider_delivery::observe_provider_bound_delivery_v2;
}
pub use developer_serializer::CanonicalDeveloperPolicySerializerV2;
pub use developer_serializer::DeveloperPolicyPayloadV2;
pub use developer_serializer::DeveloperPolicySegmentKindV2;
pub use developer_serializer::DeveloperPolicySegmentV2;
pub use developer_serializer::developer_policy_framing_digest_v2;
pub use error_code::ContextCompilerV2ErrorExt;
pub use error_code::ContextCompilerV2RetryClass;
pub use redacted::RedactedRealizedItemV2;
pub use redacted::RedactedSerializedContextV2;
pub use signed_admission::SignedAdmissionAuthorityErrorV2;
pub use signed_admission::SignedAdmissionRecordV2;
pub use signed_admission::SignedAdmissionSnapshotV2;
pub use signed_admission::SignedAdmissionVerifierV2;
pub use signed_admission::admission_record_signing_payload_v2;
pub use signed_admission::admission_snapshot_signing_payload_v2;
pub use snapshot_lineage::VerifiedSnapshotLineageV2;

/// Canonical context codecs with explicit tokenizer and serializer identities.
///
/// These framing and digest domains differ from the root provider-request and
/// provider_bound contracts; their segment records are not interchangeable.
pub mod qualified_codec {
    pub use super::qualified_codec_impl::CanonicalContextSegmentKindV2;
    pub use super::qualified_codec_impl::CanonicalContextSegmentV2;
    pub use super::qualified_codec_impl::CanonicalContextSerializerV2;
    pub use super::qualified_codec_impl::CanonicalSerializedPayloadV2;
    pub use super::qualified_codec_impl::CanonicalSerializerIdentityV2;
    pub use super::qualified_codec_impl::ExactTokenCounterV2;
    pub use super::qualified_codec_impl::QualifiedContextProfileV2;
    pub use super::qualified_codec_impl::QualifiedExactTokenizerV2;
    pub use super::qualified_codec_impl::TokenizerIdentityV2;
}

pub use requirements::CompilationRequirementsV1;
pub use requirements::MandatoryContextGroup;
pub use requirements::compile_with_requirements;
pub use v2::CompiledContextV2;
pub use v2::ContextAdmissionBindingV2;
pub use v2::ContextAdmissionRecordV2;
pub use v2::ContextAdmissionSnapshotV2;
pub use v2::ContextAdmissionVerifierV2;
pub use v2::ContextAttachmentV2;
pub use v2::ContextCandidateV2;
pub use v2::ContextCompilationReceiptV2;
pub use v2::ContextCompilationRequestV2;
pub use v2::ContextCompilerV2Error;
pub use v2::ContextDeliveryDispositionV2;
pub use v2::ContextDeliveryObservationV2;
pub use v2::ContextDeliveryPreparationV2;
pub use v2::ContextDeliveryReceiptV2;
pub use v2::ContextDeliveryStampV2;
pub use v2::ContextModelProfileV2;
pub use v2::ContextProviderDeliveryDecisionV2;
pub use v2::ContextProviderDeliveryVerifierV2;
pub use v2::ContextRealizedItemV2;
pub use v2::ContextRoleV2;
pub use v2::ContextSerializationReceiptV2;
pub use v2::ContextSerializerV2;
pub use v2::ExactTokenizerV2;
pub use v2::MAX_CONTEXT_CANDIDATES_V2;
pub use v2::MAX_CONTEXT_GROUPS_V2;
pub use v2::MAX_CONTEXT_ITEM_BYTES_V2;
pub use v2::MAX_CONTEXT_TOKENS_V2;
pub use v2::MAX_MANDATORY_REFERENCES_V2;
pub use v2::MAX_REALIZATION_BYTES_V2;
pub use v2::MAX_REVOKED_ADMISSIONS_V2;
pub use v2::MAX_SERIALIZED_PAYLOAD_BYTES_V2;
pub use v2::MandatoryContextGroupV2;
pub use v2::SerializedContextV2;
pub use v2::TokenizationReceiptV2;
pub use v2::VerifiedAdmissionSnapshotV2;
pub use v2::VerifiedAdmissionV2;
pub use v2::build_attachment;
pub use v2::compile_v2;
pub use v2::observe_delivery;
pub use v2::observe_delivery_with_stamp;
pub use v2::prepare_delivery_v2;
pub use v2::record_serialization;
pub use v2::verify_admission_snapshot_successor_v2;
pub use v2::verify_admission_snapshot_v2;
pub use v2::verify_admission_v2;
pub use wire::CONTEXT_COMPILATION_WIRE_PRODUCER_V2;
pub use wire::CONTEXT_COMPILATION_WIRE_SCHEMA_V2;
pub use wire::CompileWireError;
pub use wire::ContextCompilationWireV2;
pub use wire::ContextWireError;
pub use wire::compile_to_wire_v2;
pub use wire::context_compilation_wire_schema_v2;
pub use wire::decode_compilation_receipt_wire_v2;
pub use wire::encode_compilation_receipt_wire_v2;

const MAX_ITEMS: usize = 4_096;
const MAX_TOKENS: u64 = 1_000_000;

#[derive(Clone, Copy, Debug, Eq, Ord, PartialEq, PartialOrd)]
pub enum ContextRole {
    TrustedInstruction,
    UntrustedEvidence,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ContextItem {
    pub item_id: StableId,
    pub role: ContextRole,
    pub content_digest: Digest32,
    pub source_digest: Digest32,
    pub token_count: u64,
    pub contains_secret: bool,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CompilationRequest {
    pub compilation_id: StableId,
    pub run_snapshot_digest: Digest32,
    pub objective_digest: Digest32,
    pub token_budget: u64,
    pub items: Vec<ContextItem>,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ContextCompilationReceipt {
    pub compilation_id: StableId,
    pub trusted_instruction_ids: Vec<StableId>,
    pub untrusted_evidence_ids: Vec<StableId>,
    pub omitted_ids: Vec<StableId>,
    pub used_tokens: u64,
    pub context_digest: Digest32,
    pub authority: AuthorityPosture,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum Error {
    ItemLimitExceeded,
    InvalidTokenBudget,
    EmptyDigest(&'static str),
    DuplicateItem(String),
    ZeroTokenItem(String),
    SecretRejected(String),
    InsufficientContext {
        required_tokens: u128,
        token_budget: u64,
    },
    RequirementLimitExceeded,
    RequirementSnapshotMismatch,
    RequirementObjectiveMismatch,
    EmptyRequirementGroup(String),
    DuplicateRequirementGroup(String),
    DuplicateRequirementItem(String),
    UnknownRequiredItem(String),
    RequiredItemMismatch(String),
    Arithmetic,
    NativeBoundary(String),
}

impl fmt::Display for Error {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl StdError for Error {}

/// Compile with all trusted instructions treated as non-tradable context floors.
/// Explicit provenance/contradiction groups use `compile_with_requirements`.
pub fn compile(request: CompilationRequest) -> Result<ContextCompilationReceipt, Error> {
    compile_internal(request, Requirements::InstructionsOnly)
}

enum Requirements {
    InstructionsOnly,
    Explicit(CompilationRequirementsV1),
}

fn compile_internal(
    mut request: CompilationRequest,
    requirements: Requirements,
) -> Result<ContextCompilationReceipt, Error> {
    if request.items.len() > MAX_ITEMS {
        return Err(Error::ItemLimitExceeded);
    }
    if request.token_budget == 0 || request.token_budget > MAX_TOKENS {
        return Err(Error::InvalidTokenBudget);
    }
    if request.run_snapshot_digest.is_zero() {
        return Err(Error::EmptyDigest("run snapshot"));
    }
    if request.objective_digest.is_zero() {
        return Err(Error::EmptyDigest("objective"));
    }
    request.items.sort_by(|left, right| {
        left.role
            .cmp(&right.role)
            .then_with(|| left.item_id.cmp(&right.item_id))
    });
    let mut seen = BTreeSet::new();
    for item in &request.items {
        if !seen.insert(item.item_id.clone()) {
            return Err(Error::DuplicateItem(item.item_id.to_string()));
        }
        if item.content_digest.is_zero() || item.source_digest.is_zero() {
            return Err(Error::EmptyDigest("context item"));
        }
        if item.token_count == 0 {
            return Err(Error::ZeroTokenItem(item.item_id.to_string()));
        }
        if item.contains_secret {
            return Err(Error::SecretRejected(item.item_id.to_string()));
        }
    }
    let (mut mandatory_ids, requirements_digest) = match requirements {
        Requirements::InstructionsOnly => (BTreeSet::new(), None),
        Requirements::Explicit(requirements) => {
            let (ids, digest) = requirements::validate_and_digest(&request, requirements)?;
            (ids, Some(digest))
        }
    };
    mandatory_ids.extend(
        request
            .items
            .iter()
            .filter(|item| item.role == ContextRole::TrustedInstruction)
            .map(|item| item.item_id.clone()),
    );
    #[cfg(feature = "hia-native")]
    let (trusted, evidence, omitted, used_tokens, included) =
        context_v1_selection_native::select(request.items, &mandatory_ids, request.token_budget)?;
    #[cfg(not(feature = "hia-native"))]
    let (trusted, evidence, omitted, used_tokens, included) = {
        let required_tokens = request
            .items
            .iter()
            .filter(|item| mandatory_ids.contains(&item.item_id))
            .map(|item| u128::from(item.token_count))
            .sum::<u128>();
        if required_tokens > u128::from(request.token_budget) {
            return Err(Error::InsufficientContext {
                required_tokens,
                token_budget: request.token_budget,
            });
        }
        let mut optional_budget =
            request.token_budget - u64::try_from(required_tokens).map_err(|_| Error::Arithmetic)?;
        let mut trusted = Vec::new();
        let mut evidence = Vec::new();
        let mut omitted = Vec::new();
        let mut used_tokens = 0_u64;
        let mut included = Vec::new();
        for item in request.items {
            if !mandatory_ids.contains(&item.item_id) && item.token_count > optional_budget {
                omitted.push(item.item_id);
                continue;
            }
            if !mandatory_ids.contains(&item.item_id) {
                optional_budget -= item.token_count;
            }
            used_tokens += item.token_count;
            match item.role {
                ContextRole::TrustedInstruction => trusted.push(item.item_id.clone()),
                ContextRole::UntrustedEvidence => evidence.push(item.item_id.clone()),
            }
            included.push(item);
        }
        (trusted, evidence, omitted, used_tokens, included)
    };

    let mut bytes = Vec::new();
    if let Some(digest) = requirements_digest {
        bytes.extend_from_slice(b"hepta.context.compilation.with-requirements.v1");
        bytes.extend_from_slice(digest.as_array());
    } else {
        bytes.extend_from_slice(b"hepta.context.compilation.v1");
    }
    push_id(&mut bytes, &request.compilation_id);
    bytes.extend_from_slice(request.run_snapshot_digest.as_array());
    bytes.extend_from_slice(request.objective_digest.as_array());
    bytes.extend_from_slice(&request.token_budget.to_be_bytes());
    for item in included {
        bytes.push(match item.role {
            ContextRole::TrustedInstruction => 0,
            ContextRole::UntrustedEvidence => 1,
        });
        push_id(&mut bytes, &item.item_id);
        bytes.extend_from_slice(item.content_digest.as_array());
        bytes.extend_from_slice(item.source_digest.as_array());
        bytes.extend_from_slice(&item.token_count.to_be_bytes());
    }

    Ok(ContextCompilationReceipt {
        compilation_id: request.compilation_id,
        trusted_instruction_ids: trusted,
        untrusted_evidence_ids: evidence,
        omitted_ids: omitted,
        used_tokens,
        context_digest: Digest32::of_bytes(&bytes),
        authority: AuthorityPosture::DENY_ALL,
    })
}

fn push_id(bytes: &mut Vec<u8>, value: &StableId) {
    let raw = value.as_str().as_bytes();
    bytes.extend_from_slice(&u32::try_from(raw.len()).unwrap_or(u32::MAX).to_be_bytes());
    bytes.extend_from_slice(raw);
}

#[cfg(test)]
#[path = "lib_tests.rs"]
mod tests;
