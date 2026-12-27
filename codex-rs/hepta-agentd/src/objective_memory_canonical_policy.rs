//! Per-canonical-run production policy. It retains the actual prepared Prompt,
//! signed publication, explicit host generation selection, content labels and
//! evaluated value owner. Every policy callback is readonly; the separate
//! authority material owner alone performs the explicit CAS0 issuer phase.

use std::sync::Arc;
use std::sync::Weak;

use codex_extension_api::EPHEMERAL_MODEL_INPUT_SCHEMA_VERSION;
use codex_extension_api::EphemeralModelInputContext;
use codex_extension_api::HostedGenerationConfigurationObservationV1;
use codex_extension_api::HostedGenerationSelectionObservationV1;
use codex_extension_api::HostedModelConfigurationObservationV1;
use codex_extension_api::ModelProviderPolicyError;
use codex_extension_api::ModelProviderRequestKind;
use codex_extension_api::ModelProviderTransport;
use codex_hepta_context_compiler::ContextAdmissionBindingV2;
use codex_hepta_context_compiler::ContextAdmissionRecordV2;
use codex_hepta_context_compiler::ContextCompilationRequestV2;
use codex_hepta_context_compiler::ContextModelProfileV2;
use codex_hepta_context_compiler::ContextRoleV2;
use codex_hepta_context_compiler::ExactTokenizerIdentityV2;
use codex_hepta_context_compiler::GenerationTokenizerSelectionV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::StableId;

use crate::AgentdAuthorityMemoryPolicyV1;
use crate::AgentdError;
use crate::AgentdMemoryClassificationObservationV1;
use crate::AgentdMemoryClassificationOwnerV1;
use crate::AgentdMemoryContextAdmissionV1;
use crate::AgentdMemoryContextValuesV1;
use crate::AgentdMemoryRankPredictionsV1;
use crate::AgentdUnissuedMemoryMaterialsV1;
use crate::PinnedMemoryContextValueOwnerV1;
use crate::prompt_runtime::PromptContextObservation;

use super::AgentdInitialMemorySourceV1;
use super::AgentdOwnedMemoryCandidatesV1;
use super::context::owned_copy;

#[path = "objective_memory_canonical_identity.rs"]
mod identity;

/// Required caller policy. No default budget, truncation rule or authority
/// namespace is inferred from a model name or from a returned Memory row.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct AgentdCanonicalMemoryPolicyConfigurationV1 {
    pub memory_token_budget: u64,
    pub truncation_policy_digest: Digest32,
    pub scope_digest: Digest32,
    pub authority_domain_digest: Digest32,
}

pub struct AgentdCanonicalMemoryPolicyV1 {
    source: AgentdInitialMemorySourceV1,
    prompt: PromptContextObservation,
    selection: GenerationTokenizerSelectionV1,
    generation: HostedGenerationSelectionObservationV1,
    identity: ExactTokenizerIdentityV2,
    classification: Weak<AgentdMemoryClassificationOwnerV1>,
    values: Weak<PinnedMemoryContextValueOwnerV1>,
    config: AgentdCanonicalMemoryPolicyConfigurationV1,
}

/// This opaque observation holds no writer. Its immutable plan is tied to the
/// original owners and actual attempt, never reconstructed by current callbacks.
pub struct AgentdCanonicalMemoryPolicyObservationV1 {
    source: AgentdOwnedMemoryCandidatesV1,
    prompt: PromptContextObservation,
    generation: HostedGenerationConfigurationObservationV1,
    identity: ExactTokenizerIdentityV2,
    classification_owner: Weak<AgentdMemoryClassificationOwnerV1>,
    value_owner: Weak<PinnedMemoryContextValueOwnerV1>,
    classification: AgentdMemoryClassificationObservationV1,
    values: AgentdMemoryContextValuesV1,
    request: ContextCompilationRequestV2,
    maximum_final_request_tokens: u64,
    admissions: Vec<(ContextAdmissionRecordV2, FixedQ32)>,
    issued_unix_ms: u64,
    expires_unix_ms: u64,
}

fn invalid(detail: impl std::fmt::Display) -> AgentdError {
    AgentdError::Protocol(format!("canonical Memory material policy: {detail}"))
}

fn host_error(error: ModelProviderPolicyError) -> AgentdError {
    invalid(format!("{}: {}", error.reason_code(), error.detail()))
}

impl AgentdCanonicalMemoryPolicyV1 {
    #[allow(clippy::too_many_arguments)]
    pub(crate) fn new(
        source: &AgentdInitialMemorySourceV1,
        prompt: &PromptContextObservation,
        selection: GenerationTokenizerSelectionV1,
        generation: &HostedGenerationSelectionObservationV1,
        classification: &Arc<AgentdMemoryClassificationOwnerV1>,
        values: &Arc<PinnedMemoryContextValueOwnerV1>,
        config: AgentdCanonicalMemoryPolicyConfigurationV1,
    ) -> Result<Arc<Self>, AgentdError> {
        generation.revalidate().map_err(host_error)?;
        let profile = prompt.model_profile();
        let identity = identity::selected_identity(generation.selection(), &selection, profile)?;
        let record = source.expected.record();
        if values.pin().task_digest != record.admission.intent_digest
            || values.pin().objective_protocol_digest != record.objective_function_v1_digest
            || values.pin().model_pin.objective_digest != record.snapshot.objective_digest
        {
            return Err(invalid(
                "the value owner belongs to another original task or Objective",
            ));
        }
        values
            .require_identity(source.expected.owner(), source.expected.generation())
            .map_err(invalid)?;
        values.revalidate().map_err(invalid)?;
        let policy = Arc::new(Self {
            source: source.clone(),
            prompt: prompt.clone(),
            selection,
            generation: generation.clone(),
            identity,
            classification: Arc::downgrade(classification),
            values: Arc::downgrade(values),
            config,
        });
        policy.require_original()?;
        Ok(policy)
    }

    fn require_original(&self) -> Result<(u64, u64), AgentdError> {
        self.source.current_admission_publication_digest()?;
        self.prompt
            .require_provider(&self.selection.provider_id, &self.selection.model)
            .map_err(invalid)?;
        let observed = self
            .prompt
            .require_memory_policy_source(
                self.source.expected.record(),
                self.source.expected.record_digest(),
                self.source.expected.publication_sequence(),
                self.source.expected.chain_digest(),
            )
            .map_err(invalid)?;
        let compiled = self.prompt.compiled();
        compiled.validate().map_err(invalid)?;
        let receipt = compiled.compiled.receipt();
        let remaining = compiled
            .model_profile
            .maximum_context_tokens
            .checked_sub(compiled.serialization.serialized_token_count())
            .ok_or_else(|| invalid("original Prompt already exceeds the admitted profile"))?;
        if self.config.memory_token_budget == 0
            || self.config.memory_token_budget > remaining
            || self.config.truncation_policy_digest.is_zero()
            || self.config.scope_digest != receipt.scope_digest()
            || self.config.authority_domain_digest != receipt.authority_domain_digest()
            || receipt.objective_digest() != self.source.expected.record().snapshot.objective_digest
        {
            return Err(invalid(
                "explicit Memory policy differs from original Prompt scope or remaining profile budget",
            ));
        }
        // This is a conservative reservation, not an additive count of the
        // eventual provider body. Its unchanged complete-byte token gate remains.
        self.generation.revalidate().map_err(host_error)?;
        if identity::selected_identity(
            self.generation.selection(),
            &self.selection,
            &compiled.model_profile,
        )? != self.identity
        {
            return Err(invalid("the original complete generation identity changed"));
        }
        Ok((
            observed.0,
            observed.1.min(self.generation.selection().expires_unix_ms),
        ))
    }

    fn actual_configuration(
        &self,
        request: &EphemeralModelInputContext<'_>,
    ) -> Result<HostedModelConfigurationObservationV1, AgentdError> {
        let original = self.prompt.memory_turn_input().map_err(invalid)?;
        if request.schema_version != EPHEMERAL_MODEL_INPUT_SCHEMA_VERSION
            || request.request_kind != ModelProviderRequestKind::Turn
            || request.transport != ModelProviderTransport::Http
            || !request.generate
            || request.thread_store.level_id() != request.thread_id
            || request.turn_store.level_id() != request.turn_id
            || request.thread_id != original.thread_id.to_string()
        {
            return Err(invalid(
                "Memory policy received another original turn or physical attempt kind",
            ));
        }
        let configuration = request
            .turn_store
            .get::<HostedModelConfigurationObservationV1>()
            .ok_or_else(|| invalid("the actual request has no original model configuration"))?;
        configuration
            .revalidate_for_request(
                request.provider_id,
                request.model,
                Some(request.request_kind),
            )
            .map_err(host_error)?;
        self.require_current_generation_selection(
            &configuration,
            &self.selection,
            self.prompt.model_profile(),
        )?;
        Ok(configuration.as_ref().clone())
    }
}

impl AgentdAuthorityMemoryPolicyV1 for AgentdCanonicalMemoryPolicyV1 {
    type Observation = AgentdCanonicalMemoryPolicyObservationV1;

    fn require_current_generation_selection(
        &self,
        configuration: &HostedModelConfigurationObservationV1,
        selection: &GenerationTokenizerSelectionV1,
        profile: &ContextModelProfileV2,
    ) -> Result<(), AgentdError> {
        if !identity::same_selection(&self.selection, selection)
            || profile != self.prompt.model_profile()
        {
            return Err(invalid(
                "actual attempt replaced the original selected generation or Prompt profile",
            ));
        }
        self.require_original()?;
        self.generation
            .bind_configuration(configuration)
            .map_err(host_error)?
            .revalidate()
            .map_err(host_error)?;
        Ok(())
    }

    fn unissued_materials(
        &self,
        memory: &AgentdOwnedMemoryCandidatesV1,
        predictions: &AgentdMemoryRankPredictionsV1,
        request: &EphemeralModelInputContext<'_>,
        tokenizer: &ExactTokenizerIdentityV2,
        verifier: Digest32,
    ) -> Result<AgentdUnissuedMemoryMaterialsV1<Self::Observation>, AgentdError> {
        self.source.require_admission_memory(memory)?;
        let configuration = self.actual_configuration(request)?;
        tokenizer.validate().map_err(invalid)?;
        let original_turn = self.prompt.memory_turn_input().map_err(invalid)?;
        if tokenizer != &self.identity
            || verifier.is_zero()
            || predictions.original_observation() != memory.observation()
            || memory.query != original_turn.memory_query
            || memory.response.requested_limit != original_turn.memory_limit
        {
            return Err(invalid(
                "actual tokenizer, prediction group or original retrieval input differs",
            ));
        }
        let classifier = self
            .classification
            .upgrade()
            .ok_or_else(|| invalid("original classification owner retired"))?;
        let classification = memory.observe_classifications(&classifier)?;
        drop(classifier);
        let owner = self
            .values
            .upgrade()
            .ok_or_else(|| invalid("original value owner retired"))?;
        let values = memory.observe_context_values(predictions, &owner)?;
        drop(owner);
        if classification.original_observation() != memory.observation()
            || values.original_observation() != memory.observation()
            || classification.records().len() != values.expected_values().len()
        {
            return Err(invalid(
                "classification and value owners observed different complete Memory reads",
            ));
        }
        let (now, prompt_deadline) = self.require_original()?;
        let issued = now
            .max(classification.observed_unix_ms())
            .max(values.observed_unix_ms())
            .max(self.generation.selected_unix_ms());
        let expires = prompt_deadline
            .min(classification.deadline_unix_ms())
            .min(values.deadline_unix_ms())
            .min(self.source.admission_deadline_for_memory(memory)?);
        if issued >= expires || issued > now {
            return Err(invalid(
                "original policy observations have no common current validity interval",
            ));
        }
        let attempt = StableId::new(request.attempt_id).map_err(invalid)?;
        let original = self.source.expected.record();
        let receipt = self.prompt.compiled().compiled.receipt();
        let source: Digest32 = memory
            .response
            .candidate_receipt_digest
            .parse()
            .map_err(invalid)?;
        let mut admissions = Vec::with_capacity(memory.response.candidates.len());
        for ((item, label), value) in memory
            .response
            .candidates
            .iter()
            .zip(classification.records())
            .zip(values.expected_values())
        {
            if label.binding.scope_digest != self.config.scope_digest
                || label.binding.authority_domain_digest != self.config.authority_domain_digest
                || *value < FixedQ32::ZERO
                || *value > FixedQ32::ONE
            {
                return Err(invalid(
                    "the real classification scope or selected bounded value differs",
                ));
            }
            let content = Digest32::of_bytes(item.content.as_bytes());
            admissions.push(AgentdMemoryContextAdmissionV1 {
                admission: ContextAdmissionRecordV2::new(
                    identity::admission_id(
                        &original.snapshot.run_id,
                        self.source.expected.record_digest(),
                        &attempt,
                        &item.memory_id,
                        item.revision,
                        content,
                    )?,
                    ContextAdmissionBindingV2 {
                        item_id: StableId::new(&item.memory_id).map_err(invalid)?,
                        role: ContextRoleV2::UntrustedEvidence,
                        content_digest: content,
                        source_digest: source,
                        generation_vector_digest: receipt.generation_vector_digest(),
                        scope_digest: receipt.scope_digest(),
                        authority_domain_digest: receipt.authority_domain_digest(),
                        // observe_classifications rejected every absent, unknown or secret label.
                        contains_secret: false,
                    },
                    issued,
                    expires,
                )
                .map_err(invalid)?,
                expected_value: *value,
            });
        }
        // Memory owns only its reservation. The full body retains the original
        // Prompt request limit, selected profile and actual host window.
        let mut maximum_final_request_tokens = receipt
            .token_upper_bound()
            .min(self.prompt.model_profile().maximum_context_tokens);
        if let Some(window) = request.model_context_window {
            maximum_final_request_tokens = maximum_final_request_tokens
                .min(u64::try_from(window).map_err(|_| invalid("actual model context window"))?);
        }
        if maximum_final_request_tokens == 0 {
            return Err(invalid("the original complete request cap is empty"));
        }
        let compiled_request = ContextCompilationRequestV2 {
            compilation_id: identity::compilation_id(
                &original.snapshot.run_id,
                self.source.expected.record_digest(),
                &attempt,
            )?,
            objective_digest: receipt.objective_digest(),
            prompt_portfolio_digest: receipt.prompt_portfolio_digest(),
            generation_vector_digest: receipt.generation_vector_digest(),
            scope_digest: receipt.scope_digest(),
            authority_domain_digest: receipt.authority_domain_digest(),
            admission_verifier_digest: verifier,
            model_profile: self.prompt.model_profile().clone(),
            token_budget: self.config.memory_token_budget,
            truncation_policy_digest: self.config.truncation_policy_digest,
            candidates: Vec::new(),
            mandatory_groups: Vec::new(),
        };
        let observed_admissions = admissions
            .iter()
            .map(|row| (row.admission.clone(), row.expected_value))
            .collect();
        let plan = AgentdUnissuedMemoryMaterialsV1 {
            request: compiled_request.clone(),
            maximum_final_request_tokens,
            admissions,
            observation: AgentdCanonicalMemoryPolicyObservationV1 {
                source: owned_copy(memory),
                prompt: self.prompt.clone(),
                generation: self
                    .generation
                    .bind_configuration(&configuration)
                    .map_err(host_error)?,
                identity: tokenizer.clone(),
                classification_owner: self.classification.clone(),
                value_owner: self.values.clone(),
                classification,
                values,
                request: compiled_request,
                maximum_final_request_tokens,
                admissions: observed_admissions,
                issued_unix_ms: issued,
                expires_unix_ms: expires,
            },
        };
        self.require_current_materials(&plan)?;
        Ok(plan)
    }

    fn require_current_materials(
        &self,
        materials: &AgentdUnissuedMemoryMaterialsV1<Self::Observation>,
    ) -> Result<(), AgentdError> {
        let observed = &materials.observation;
        self.source.require_admission_memory(&observed.source)?;
        if self.prompt != observed.prompt
            || self.identity != observed.identity
            || !Weak::ptr_eq(&self.classification, &observed.classification_owner)
            || !Weak::ptr_eq(&self.values, &observed.value_owner)
            || materials.request != observed.request
            || materials.maximum_final_request_tokens != observed.maximum_final_request_tokens
            || materials.admissions.len() != observed.admissions.len()
            || materials
                .admissions
                .iter()
                .zip(&observed.admissions)
                .any(|(row, expected)| {
                    row.admission != expected.0 || row.expected_value != expected.1
                })
        {
            return Err(invalid(
                "a current callback replaced the original policy owners or retained plan",
            ));
        }
        self.generation
            .require_same_selection(observed.generation.selection())
            .map_err(host_error)?;
        observed.generation.revalidate().map_err(host_error)?;
        observed
            .classification
            .require_current_admissions(&materials.admissions)?;
        observed
            .values
            .require_current_admissions(&materials.admissions)?;
        let (now, deadline) = self.require_original()?;
        if now < observed.issued_unix_ms
            || now >= observed.expires_unix_ms
            || observed.expires_unix_ms > deadline
        {
            return Err(invalid(
                "the original material validity interval no longer holds",
            ));
        }
        observed.generation.revalidate().map_err(host_error)?;
        self.source.require_admission_memory(&observed.source)?;
        Ok(())
    }
}

#[cfg(test)]
#[path = "objective_memory_canonical_policy_tests.rs"]
mod tests;
