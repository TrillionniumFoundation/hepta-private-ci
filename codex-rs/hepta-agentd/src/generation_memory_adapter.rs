//! One actual generation tokenizer shared by Context and physical Memory use.
//!
//! The host supplies an independently admitted model/profile and a read-only
//! material owner. This adapter does not classify content, infer utility from
//! Bellman predictions, authorize a provider, or create admission snapshots.

use std::sync::Arc;
use std::sync::atomic::AtomicBool;
use std::time::Instant;

use codex_extension_api::EphemeralModelInputContext;
use codex_extension_api::HostedModelConfigurationObservationV1;
use codex_extension_api::ModelProviderPolicyError;
use codex_extension_api::ModelProviderPolicyFuture;
use codex_hepta_context_compiler::ContextAdmissionRecordV2;
use codex_hepta_context_compiler::ContextAdmissionSnapshotV2;
use codex_hepta_context_compiler::ContextAdmissionVerifierV2;
use codex_hepta_context_compiler::ContextCompilerV2Error;
use codex_hepta_context_compiler::ContextModelProfileV2;
use codex_hepta_context_compiler::ExactProviderRequestTokenizerV2;
use codex_hepta_context_compiler::ExactTokenizerIdentityV2;
use codex_hepta_context_compiler::ExactTokenizerV2;
use codex_hepta_context_compiler::GenerationTokenizerArtifactRuntimeV1;
use codex_hepta_context_compiler::GenerationTokenizerSelectionV1;
use codex_hepta_context_compiler::ProviderRequestProofErrorV2;
use codex_hepta_context_compiler::VerifiedAdmissionSnapshotV2;
use codex_hepta_context_compiler::canonical_context_text_serializer_digest_v3;
use codex_hepta_context_compiler::canonical_context_text_template_digest_v3;
use codex_hepta_types::Digest32;

use crate::AgentdError;
use crate::AgentdMemoryPhysicalAdaptersV1;
use crate::AgentdMemoryPhysicalMaterialsV1;
use crate::AgentdMemoryRankPredictionsV1;
use crate::AgentdOwnedMemoryCandidatesV1;

#[path = "generation_memory_preparation.rs"]
mod preparation;

use preparation::GenerationAttempt;

/// Independent, bounded host sources. Model admission has no permissive default.
/// Material and currentness callbacks remain read-only; authorizing writes run
/// only in the separate explicit issuer phase, never as a currentness check.
pub trait AgentdGenerationMemoryMaterialOwnerV1: ContextAdmissionVerifierV2 + Send + Sync {
    /// Fork an actual attempt's material state before its first Memory read.
    /// The default is only for immutable, already-admitted read-only owners.
    /// Owners with reader/issuer slots must return a fresh bounded instance.
    fn for_physical_attempt(
        self: Arc<Self>,
        _attempt: &codex_hepta_types::StableId,
        _configuration: &HostedModelConfigurationObservationV1,
        _selection: &GenerationTokenizerSelectionV1,
        _profile: &ContextModelProfileV2,
    ) -> Result<Arc<Self>, AgentdError> {
        Ok(self)
    }

    /// Explicit authorizing phase, separate from all read-only callbacks.
    /// The default performs no write for already-admitted material owners.
    fn issue_for_physical_attempt(
        &self,
        _memory: &AgentdOwnedMemoryCandidatesV1,
        _predictions: &AgentdMemoryRankPredictionsV1,
        _request: &EphemeralModelInputContext<'_>,
        _tokenizer_identity: &ExactTokenizerIdentityV2,
    ) -> Result<(), AgentdError> {
        Ok(())
    }

    /// Bind this explicit manifest/profile to the actual live model client.
    /// Catalog metadata, a matching model name, or a tokenizer hash alone is
    /// not an admission. This check must retain the original owner's lifetime.
    fn require_current_generation_selection(
        &self,
        configuration: &HostedModelConfigurationObservationV1,
        selection: &GenerationTokenizerSelectionV1,
        profile: &ContextModelProfileV2,
    ) -> Result<(), AgentdError>;

    fn compilation_materials(
        &self,
        memory: &AgentdOwnedMemoryCandidatesV1,
        predictions: &AgentdMemoryRankPredictionsV1,
        request: &EphemeralModelInputContext<'_>,
        tokenizer_identity: &ExactTokenizerIdentityV2,
    ) -> Result<AgentdMemoryPhysicalMaterialsV1, AgentdError>;

    fn current_admission_successor(
        &self,
        predecessor: &VerifiedAdmissionSnapshotV2,
    ) -> Result<ContextAdmissionSnapshotV2, AgentdError>;
}

/// An unprepared template yields one new owner for each actual physical attempt.
/// Only its prepared result can count bytes. The two tokenizer traits below
/// call the same fixed worker; no caller-supplied counting implementation exists.
pub struct AgentdGenerationMemoryAdaptersV1<M: AgentdGenerationMemoryMaterialOwnerV1> {
    runtime: GenerationTokenizerArtifactRuntimeV1,
    selection: GenerationTokenizerSelectionV1,
    profile: ContextModelProfileV2,
    materials: Arc<M>,
    verifier: Digest32,
    prepared: Option<GenerationAttempt>,
}

impl<M: AgentdGenerationMemoryMaterialOwnerV1> AgentdGenerationMemoryAdaptersV1<M> {
    /// Supplying these values does not admit them. The independent material
    /// owner must validate them against each real host configuration before
    /// startup and after all external preparation/counting operations.
    pub fn new(
        runtime: GenerationTokenizerArtifactRuntimeV1,
        selection: GenerationTokenizerSelectionV1,
        profile: ContextModelProfileV2,
        materials: Arc<M>,
    ) -> Result<Arc<Self>, AgentdError> {
        profile.validate().map_err(invalid)?;
        let verifier = materials.verifier_digest();
        if verifier.is_zero()
            || selection.manifest_sha256.is_zero()
            || selection.counting_profile_sha256.is_zero()
            || selection.provider_id.is_empty()
            || selection.model.is_empty()
            || selection.revision.len() != 40
            || !selection
                .revision
                .bytes()
                .all(|value| value.is_ascii_digit() || (b'a'..=b'f').contains(&value))
            || profile.provider_id_digest != Digest32::of_bytes(selection.provider_id.as_bytes())
            || profile.provider_model_digest != Digest32::of_bytes(selection.model.as_bytes())
            || profile.serializer_digest != canonical_context_text_serializer_digest_v3()
            || profile.template_digest != canonical_context_text_template_digest_v3()
        {
            return Err(invalid(
                "explicit generation selection and canonical text profile differ",
            ));
        }
        Ok(Arc::new(Self {
            runtime,
            selection,
            profile,
            materials,
            verifier,
            prepared: None,
        }))
    }

    fn check_material_owner(
        &self,
        configuration: &HostedModelConfigurationObservationV1,
    ) -> Result<(), AgentdError> {
        configuration.revalidate().map_err(invalid_policy)?;
        if self.materials.verifier_digest() != self.verifier {
            return Err(invalid("independent admission verifier changed"));
        }
        self.materials.require_current_generation_selection(
            configuration,
            &self.selection,
            &self.profile,
        )?;
        configuration.revalidate().map_err(invalid_policy)?;
        if self.materials.verifier_digest() != self.verifier {
            return Err(invalid(
                "independent admission verifier changed during observation",
            ));
        }
        Ok(())
    }

    fn prepared_owner(&self) -> Result<&GenerationAttempt, AgentdError> {
        let prepared = self.prepared.as_ref().ok_or_else(|| {
            invalid("generation template has not prepared an actual physical attempt")
        })?;
        self.check_material_owner(&prepared.configuration)?;
        Ok(prepared)
    }

    /// Complete the fixed worker lifecycle explicitly when the host retires
    /// this prepared owner. This never creates or renews another worker.
    pub fn close_prepared(&self) -> Result<(), AgentdError> {
        self.prepared
            .as_ref()
            .ok_or_else(|| invalid("generation template has no worker"))?
            .worker
            .close()
            .map_err(invalid)
    }
}

impl<M: AgentdGenerationMemoryMaterialOwnerV1 + 'static> AgentdMemoryPhysicalAdaptersV1
    for AgentdGenerationMemoryAdaptersV1<M>
{
    fn prepare_for_physical_attempt(
        self: Arc<Self>,
        request: &EphemeralModelInputContext<'_>,
        original_deadline: Instant,
        cancelled: Arc<AtomicBool>,
    ) -> ModelProviderPolicyFuture<'static, Arc<Self>> {
        preparation::prepare(self, request, original_deadline, cancelled)
    }

    fn require_ready_for_physical_attempt(
        &self,
        attempt_id: &str,
        configuration: &HostedModelConfigurationObservationV1,
    ) -> Result<(), AgentdError> {
        let prepared = self.prepared_owner()?;
        if prepared.attempt_id.as_str() != attempt_id {
            return Err(invalid(
                "generation worker belongs to another physical attempt",
            ));
        }
        prepared
            .configuration
            .require_same_observation(configuration)
            .map_err(invalid_policy)?;
        let ready = prepared
            .worker
            .assert_ready_for_attempt(&prepared.attempt_id)
            .map_err(invalid)?;
        if ready.attempt_id() != &prepared.attempt_id
            || ready.tokenizer_identity_digest() != prepared.identity.identity_digest()
            || ready.counting_profile_sha256() != self.selection.counting_profile_sha256
        {
            return Err(invalid(
                "generation readiness differs from its original owner",
            ));
        }
        self.check_material_owner(&prepared.configuration)?;
        prepared
            .configuration
            .require_same_observation(configuration)
            .map_err(invalid_policy)
    }

    fn issue_for_physical_attempt(
        &self,
        memory: &AgentdOwnedMemoryCandidatesV1,
        predictions: &AgentdMemoryRankPredictionsV1,
        request: &EphemeralModelInputContext<'_>,
    ) -> Result<(), AgentdError> {
        let (_, configuration) = preparation::observe_request(self, request)?;
        self.require_ready_for_physical_attempt(request.attempt_id, &configuration)?;
        let prepared = self.prepared_owner()?;
        self.materials.issue_for_physical_attempt(
            memory,
            predictions,
            request,
            &prepared.identity,
        )?;
        self.require_ready_for_physical_attempt(request.attempt_id, &configuration)
    }

    fn compilation_materials(
        &self,
        memory: &AgentdOwnedMemoryCandidatesV1,
        predictions: &AgentdMemoryRankPredictionsV1,
        request: &EphemeralModelInputContext<'_>,
    ) -> Result<AgentdMemoryPhysicalMaterialsV1, AgentdError> {
        let (_, configuration) = preparation::observe_request(self, request)?;
        self.require_ready_for_physical_attempt(request.attempt_id, &configuration)?;
        let prepared = self.prepared_owner()?;
        let result = self.materials.compilation_materials(
            memory,
            predictions,
            request,
            &prepared.identity,
        )?;
        if result.request.model_profile != self.profile
            || result.provider_tokenizer_identity != prepared.identity
            || result.request.admission_verifier_digest != self.verifier
            || result.snapshot.verifier_digest() != self.verifier
        {
            return Err(invalid(
                "independent materials do not bind the actual admitted generation owner",
            ));
        }
        self.require_ready_for_physical_attempt(request.attempt_id, &configuration)?;
        Ok(result)
    }

    fn current_admission_successor(
        &self,
        predecessor: &VerifiedAdmissionSnapshotV2,
    ) -> Result<ContextAdmissionSnapshotV2, AgentdError> {
        self.prepared_owner()?;
        if predecessor.verifier_digest() != self.verifier {
            return Err(invalid("admission predecessor belongs to another verifier"));
        }
        let successor = self.materials.current_admission_successor(predecessor)?;
        self.prepared_owner()?;
        Ok(successor)
    }
}

impl<M: AgentdGenerationMemoryMaterialOwnerV1> ContextAdmissionVerifierV2
    for AgentdGenerationMemoryAdaptersV1<M>
{
    fn verifier_digest(&self) -> Digest32 {
        self.verifier
    }

    fn verify_record(&self, record: &ContextAdmissionRecordV2) -> bool {
        self.prepared_owner().is_ok()
            && self.materials.verify_record(record)
            && self.prepared_owner().is_ok()
    }

    fn verify_snapshot(&self, snapshot: &ContextAdmissionSnapshotV2) -> bool {
        self.prepared_owner().is_ok()
            && self.materials.verify_snapshot(snapshot)
            && self.prepared_owner().is_ok()
    }
}

impl<M: AgentdGenerationMemoryMaterialOwnerV1> ExactTokenizerV2
    for AgentdGenerationMemoryAdaptersV1<M>
{
    fn tokenizer_digest(&self) -> Digest32 {
        self.prepared_owner().map_or(Digest32::ZERO, |prepared| {
            prepared.identity.identity_digest()
        })
    }

    fn count_tokens(&self, payload: &[u8]) -> Result<u64, ContextCompilerV2Error> {
        let prepared = self.prepared_owner().map_err(tokenizer_error)?;
        let count = prepared.worker.count_tokens(payload)?;
        self.prepared_owner().map_err(tokenizer_error)?;
        Ok(count)
    }
}

impl<M: AgentdGenerationMemoryMaterialOwnerV1> ExactProviderRequestTokenizerV2
    for AgentdGenerationMemoryAdaptersV1<M>
{
    fn identity(&self) -> Result<ExactTokenizerIdentityV2, ProviderRequestProofErrorV2> {
        Ok(self
            .prepared_owner()
            .map_err(|error| ProviderRequestProofErrorV2::Context(tokenizer_error(error)))?
            .identity
            .clone())
    }

    fn count_final_request_tokens(
        &self,
        payload: &[u8],
    ) -> Result<u64, ProviderRequestProofErrorV2> {
        let prepared = self
            .prepared_owner()
            .map_err(|error| ProviderRequestProofErrorV2::Context(tokenizer_error(error)))?;
        let count = prepared.worker.count_final_request_tokens(payload)?;
        self.prepared_owner()
            .map_err(|error| ProviderRequestProofErrorV2::Context(tokenizer_error(error)))?;
        Ok(count)
    }
}

fn invalid(detail: impl std::fmt::Display) -> AgentdError {
    AgentdError::Protocol(format!("actual generation Memory adapter: {detail}"))
}

fn invalid_policy(error: ModelProviderPolicyError) -> AgentdError {
    invalid(format!("{}: {}", error.reason_code(), error.detail()))
}

fn tokenizer_error(detail: impl std::fmt::Display) -> ContextCompilerV2Error {
    ContextCompilerV2Error::Tokenizer(format!("actual generation Memory adapter: {detail}"))
}

#[cfg(test)]
#[path = "generation_memory_adapter_tests.rs"]
mod tests;
