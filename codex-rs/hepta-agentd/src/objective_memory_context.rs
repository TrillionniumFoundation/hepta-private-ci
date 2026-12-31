//! Actual Memory bytes become Context V2 untrusted evidence. This adapter never
//! manufactures an admission snapshot, generation vector, utility score, model
//! profile, secret classification or revocation frontier. Those remain inputs
//! of their original host owners and pass the existing Context compiler gates.

use codex_hepta_context_compiler::CompiledContextV2;
use codex_hepta_context_compiler::ContextAdmissionRecordV2;
use codex_hepta_context_compiler::ContextAdmissionVerifierV2;
use codex_hepta_context_compiler::ContextCandidateV2;
use codex_hepta_context_compiler::ContextCompilationRequestV2;
use codex_hepta_context_compiler::ContextCompilerV2Error;
use codex_hepta_context_compiler::ContextModelProfileV2;
use codex_hepta_context_compiler::ContextRealizedItemV2;
use codex_hepta_context_compiler::ContextRoleV2;
use codex_hepta_context_compiler::ContextSerializerV2;
use codex_hepta_context_compiler::ExactTokenizerV2;
use codex_hepta_context_compiler::MAX_CONTEXT_CANDIDATES_V2;
use codex_hepta_context_compiler::SerializedContextV2;
use codex_hepta_context_compiler::TokenizationReceiptV2;
use codex_hepta_context_compiler::VerifiedAdmissionSnapshotV2;
use codex_hepta_context_compiler::compile_v2;
use codex_hepta_context_compiler::record_serialization;
use codex_hepta_context_compiler::verify_admission_v2;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::StableId;

use crate::AgentdError;
use crate::ObjectiveMemoryCandidatesV1;

use super::AgentdOwnedMemoryCandidatesV1;
use super::unavailable;

#[path = "objective_memory_physical.rs"]
mod physical;
pub use physical::AgentdMemoryPhysicalAdaptersV1;
pub use physical::AgentdMemoryPhysicalEvidenceV1;
pub use physical::AgentdMemoryPhysicalInputV1;
pub use physical::AgentdMemoryPhysicalMaterialsV1;
pub use physical::AgentdMemoryPhysicalReadV1;
pub use physical::AgentdMemoryPhysicalScopeV1;

/// The host's existing Context admission and value for one exact owner record.
/// The adapter does not choose defaults or infer utility from retrieval rank.
pub struct AgentdMemoryContextAdmissionV1 {
    pub admission: ContextAdmissionRecordV2,
    pub expected_value: FixedQ32,
}

/// Original compiler output plus the exact selected Memory payloads and their
/// weak source. Compilation and serialization grant no attachment/final use.
pub struct AgentdCompiledMemoryContextV1 {
    observation: AgentdOwnedMemoryCandidatesV1,
    compiled: CompiledContextV2,
    profile: ContextModelProfileV2,
    memory: Vec<ContextRealizedItemV2>,
}

/// Two distinct actual owner observations of the same Context payload. The
/// generator transcripts retain their original times and digests; this proves
/// payload/current-owner equality, not an updated utility or identical ranking
/// transcript. Neither observation extends the signed Objective deadline.
pub struct AgentdMemoryContextRevalidationV1 {
    original: AgentdOwnedMemoryCandidatesV1,
    current: AgentdOwnedMemoryCandidatesV1,
}

/// Exact serialization together with its actual pre-serialization owner read.
/// Attachment, dispatch and learning still require their original live gates.
pub struct AgentdSerializedMemoryContextV1 {
    context: SerializedContextV2,
    memory: AgentdMemoryContextRevalidationV1,
}

impl AgentdMemoryContextRevalidationV1 {
    /// The exact immutable read whose bytes entered the compiler.
    pub fn original_observation(&self) -> &ObjectiveMemoryCandidatesV1 {
        self.original.observation()
    }

    /// A separate actual owner read used to revalidate the same payload.
    pub fn current_observation(&self) -> &ObjectiveMemoryCandidatesV1 {
        self.current.observation()
    }
}

impl AgentdSerializedMemoryContextV1 {
    /// The original serializer result, including all framing and token checks.
    pub fn context(&self) -> &SerializedContextV2 {
        &self.context
    }

    /// Both real read receipts, kept distinct without granting final use.
    pub fn memory_revalidation(&self) -> &AgentdMemoryContextRevalidationV1 {
        &self.memory
    }
}

impl AgentdOwnedMemoryCandidatesV1 {
    /// Append actual nonempty Memory candidates to the caller's explicit
    /// Context request. The Prompt-only compiler's base-candidate guard is not
    /// bypassed or changed. Mixed admission must come from its own real owner.
    pub fn compile_context(
        &self,
        mut request: ContextCompilationRequestV2,
        admissions: Vec<AgentdMemoryContextAdmissionV1>,
        snapshot: &VerifiedAdmissionSnapshotV2,
        verifier: &impl ContextAdmissionVerifierV2,
        tokenizer: &impl ExactTokenizerV2,
    ) -> Result<AgentdCompiledMemoryContextV1, AgentdError> {
        let state = self
            .source
            .owner
            .upgrade()
            .ok_or_else(|| unavailable("the original Agentd owner retired"))?;
        self.source.require_current(&state)?;
        if request
            .candidates
            .len()
            .checked_add(self.response.candidates.len())
            .is_none_or(|count| count > MAX_CONTEXT_CANDIDATES_V2)
        {
            return Err(context_error(
                ContextCompilerV2Error::CandidateLimitExceeded,
            ));
        }
        let source_digest: Digest32 = self
            .response
            .candidate_receipt_digest
            .parse()
            .map_err(|_| unavailable("the actual Memory candidate receipt is invalid"))?;
        let objective_digest: Digest32 = self
            .response
            .input
            .objective_digest
            .parse()
            .map_err(|_| unavailable("the actual Memory Objective digest is invalid"))?;
        if self.response.candidates.is_empty()
            || admissions.len() != self.response.candidates.len()
            || request.objective_digest != objective_digest
            || request.scope_digest != snapshot.scope_digest()
            || request.authority_domain_digest != snapshot.authority_domain_digest()
            || request.admission_verifier_digest != verifier.verifier_digest()
            || request.model_profile.tokenizer_digest != tokenizer.tokenizer_digest()
        {
            return Err(unavailable(
                "Context request does not bind the actual Memory input and admission owner",
            ));
        }
        let deadline = self
            .response
            .input
            .deadline_unix_ms
            .min(self.source.expected.record().authentication.expires_at_ms);
        let mut memory = Vec::with_capacity(self.response.candidates.len());
        for (item, policy) in self.response.candidates.iter().zip(admissions) {
            let item_id = StableId::new(&item.memory_id)
                .map_err(|error| unavailable(&format!("actual Memory item ID: {error}")))?;
            let content_digest = Digest32::of_bytes(item.content.as_bytes());
            let record = policy.admission;
            if content_digest.to_string() != item.content_sha256
                || record.item_id != item_id
                || record.role != ContextRoleV2::UntrustedEvidence
                || record.content_digest != content_digest
                || record.source_digest != source_digest
                || record.generation_vector_digest != request.generation_vector_digest
                || record.scope_digest != request.scope_digest
                || record.authority_domain_digest != request.authority_domain_digest
                || record.expires_unix_ms > deadline
                || request
                    .candidates
                    .iter()
                    .any(|existing| existing.item_id == item_id)
            {
                return Err(unavailable(
                    "Context admission differs from the exact Memory payload, owner receipt or deadline",
                ));
            }
            let tokenization = TokenizationReceiptV2::from_exact_bytes(
                item_id.clone(),
                item.content.as_bytes(),
                tokenizer,
            )
            .map_err(context_error)?;
            let admission =
                verify_admission_v2(record, snapshot, verifier).map_err(context_error)?;
            request.candidates.push(ContextCandidateV2 {
                item_id: item_id.clone(),
                role: ContextRoleV2::UntrustedEvidence,
                content_digest,
                source_digest,
                generation_vector_digest: request.generation_vector_digest,
                tokenization,
                expected_value: policy.expected_value,
                admission,
            });
            memory.push(ContextRealizedItemV2 {
                item_id,
                role: ContextRoleV2::UntrustedEvidence,
                content: item.content.as_bytes().to_vec(),
            });
        }
        let profile = request.model_profile.clone();
        let compiled = compile_v2(request).map_err(context_error)?;
        memory.retain(|item| {
            compiled
                .receipt()
                .selected_item_ids()
                .contains(&item.item_id)
        });
        self.source.require_current(&state)?;
        Ok(AgentdCompiledMemoryContextV1 {
            observation: owned_copy(self),
            compiled,
            profile,
            memory,
        })
    }
}

impl AgentdCompiledMemoryContextV1 {
    /// The original Context compiler output and selected candidate identities.
    pub fn compiled(&self) -> &CompiledContextV2 {
        &self.compiled
    }

    /// The complete owner observation that supplied the compiled Memory bytes.
    pub fn memory_observation(&self) -> &ObjectiveMemoryCandidatesV1 {
        self.observation.observation()
    }

    /// Exact selected evidence bytes; they are never promoted to instructions.
    pub fn memory_realizations(&self) -> &[ContextRealizedItemV2] {
        &self.memory
    }

    /// Repeat the full original read and preserve both actual observations.
    /// The generator includes its real clock in its digest. We never rewrite
    /// it or pretend the fresh observation is the original transcript.
    pub async fn revalidate_memory(
        &self,
    ) -> Result<AgentdMemoryContextRevalidationV1, AgentdError> {
        let current = self.observation.refresh().await?;
        if !same_context_payload(&self.observation.response, &current.response) {
            return Err(unavailable(
                "the actual Memory payload or source frontier changed before Context use",
            ));
        }
        Ok(AgentdMemoryContextRevalidationV1 {
            original: owned_copy(&self.observation),
            current,
        })
    }

    /// Revalidate the original Memory owner, then use the existing exact-byte
    /// Context serializer. Its final-use/attachment gates remain mandatory;
    /// this pure operation neither stages a prompt nor records an exposure.
    pub async fn serialize(
        &self,
        serialization_id: StableId,
        mut other_realizations: Vec<ContextRealizedItemV2>,
        serializer: &impl ContextSerializerV2,
        tokenizer: &impl ExactTokenizerV2,
    ) -> Result<AgentdSerializedMemoryContextV1, AgentdError> {
        let memory = self.revalidate_memory().await?;
        if other_realizations.len().checked_add(self.memory.len())
            != Some(self.compiled.selected_candidates().len())
        {
            return Err(context_error(
                ContextCompilerV2Error::RealizationSetMismatch,
            ));
        }
        other_realizations.extend(self.memory.iter().cloned());
        let serialized = record_serialization(
            &self.compiled,
            &self.profile,
            serialization_id,
            other_realizations,
            serializer,
            tokenizer,
        )
        .map_err(context_error)?;
        let state = self
            .observation
            .source
            .owner
            .upgrade()
            .ok_or_else(|| unavailable("the original Agentd owner retired"))?;
        self.observation.source.require_current(&state)?;
        Ok(AgentdSerializedMemoryContextV1 {
            context: serialized,
            memory,
        })
    }
}

pub(super) fn owned_copy(value: &AgentdOwnedMemoryCandidatesV1) -> AgentdOwnedMemoryCandidatesV1 {
    AgentdOwnedMemoryCandidatesV1 {
        source: value.source.clone(),
        query: value.query.clone(),
        response: value.response.clone(),
    }
}

pub(super) fn same_context_payload(
    old: &ObjectiveMemoryCandidatesV1,
    current: &ObjectiveMemoryCandidatesV1,
) -> bool {
    // These are actual complete observations from the same private source.
    // Only observation time and its two original transcript digests may differ;
    // all authoritative snapshot/read and full visible payload fields match.
    old.stage == current.stage
        && old.input == current.input
        && old.request_digest == current.request_digest
        && old.query_sha256 == current.query_sha256
        && old.requested_limit == current.requested_limit
        && old.maximum_response_bytes == current.maximum_response_bytes
        && old.observed_at_unix_seconds <= current.observed_at_unix_seconds
        && old.memory_cut_digest == current.memory_cut_digest
        && old.memory_snapshot_digest == current.memory_snapshot_digest
        && old.memory_read_receipt_digest == current.memory_read_receipt_digest
        && old.frontiers == current.frontiers
        && old.generator_profile_digest == current.generator_profile_digest
        && old.generator_limit_reached == current.generator_limit_reached
        && old.selected_rank_policy_digest == current.selected_rank_policy_digest
        && old.selected_rank_policy_applied == current.selected_rank_policy_applied
        && old.live_authority_binding_digest == current.live_authority_binding_digest
        && old.observed_candidates == current.observed_candidates
        && old.omitted_observed_candidates == current.omitted_observed_candidates
        && old.candidates == current.candidates
}

fn context_error(error: codex_hepta_context_compiler::ContextCompilerV2Error) -> AgentdError {
    AgentdError::Invalid(format!("actual Memory Context candidate: {error:?}"))
}
