//! Keep one actual Memory/rank read while an independent owner supplies material.
//!
//! Retaining this read grants no admission, refresh, deadline or provider use.
//! Compilation consumes it and retains the original contribution and final gates.

use std::sync::Arc;

use codex_extension_api::EPHEMERAL_OBJECTIVE_MEMORY_CONTEXT_SOURCE;
use codex_extension_api::EphemeralModelInputContext;
use codex_extension_api::EphemeralModelInputProposal;
use codex_extension_api::EphemeralModelInputSource;
use codex_extension_api::HostedModelConfigurationObservationV1;
use codex_extension_api::HostedModelRequestEncodingV1;
use codex_extension_api::ModelProviderRequestKind;
use codex_extension_api::ModelProviderSha256Digest;
use codex_extension_api::ModelProviderTransport;
use codex_hepta_types::Digest32;

use crate::AgentdError;

use super::AgentdMemoryPhysicalAdaptersV1;
use super::AgentdMemoryPhysicalEvidenceV1;
use super::AgentdMemoryPhysicalInputV1;
use super::AgentdMemoryPhysicalMaterialsV1;
use super::AgentdMemoryRankPredictionsV1;
use super::AgentdOwnedMemoryCandidatesV1;
use super::AttemptIdentity;
use super::attempt::MemoryAttempt;
use super::attempt::MemoryGuard;
use super::compile_memory;
use super::encoding::MemoryPayload;
use super::invalid;
use super::policy_error;
use super::preparation;
use super::source_binding;

/// The exact first read and prepared adapters of one physical request.
/// Fields are private and the value is consumed by `compile`; no fresh read can
/// silently replace the receipt an independent material owner actually admitted.
#[must_use = "Consume this read with independent materials or drop the attempt."]
pub struct AgentdMemoryPhysicalReadV1<'a, A: AgentdMemoryPhysicalAdaptersV1> {
    staged: &'a AgentdMemoryPhysicalInputV1<A>,
    input: EphemeralModelInputContext<'a>,
    configuration: Arc<HostedModelConfigurationObservationV1>,
    adapters: Arc<A>,
    memory: AgentdOwnedMemoryCandidatesV1,
    predictions: AgentdMemoryRankPredictionsV1,
}

impl<A: AgentdMemoryPhysicalAdaptersV1 + 'static> AgentdMemoryPhysicalInputV1<A> {
    /// Read the original bounded SQLite/KG/rank path once, after the original
    /// per-attempt worker preparation. A separate issuer may then inspect this
    /// exact receipt before supplying materials; this method performs no issue.
    pub async fn read_for_materials<'a>(
        &'a self,
        input: EphemeralModelInputContext<'a>,
    ) -> Result<AgentdMemoryPhysicalReadV1<'a, A>, AgentdError> {
        if input.schema_version != codex_extension_api::EPHEMERAL_MODEL_INPUT_SCHEMA_VERSION
            || input.max_content_bytes == 0
            || input.max_content_tokens == 0
            || input.max_content_bytes
                > codex_extension_api::EPHEMERAL_MODEL_INPUT_MAX_CONTENT_BYTES
            || input.max_content_tokens
                > codex_extension_api::EPHEMERAL_MODEL_INPUT_MAX_CONTENT_TOKENS
            || input.request_kind != ModelProviderRequestKind::Turn
            || !input.generate
            || input.transport != ModelProviderTransport::Http
            || input.thread_id != self.scope.thread_id
            || input.turn_id != self.scope.turn_id
            || input.cwd != self.scope.cwd
            || input.thread_store.level_id() != input.thread_id
            || input.turn_store.level_id() != input.turn_id
        {
            return Err(invalid(
                "physical Memory request differs from the actual host scope",
            ));
        }
        let configuration = input
            .turn_store
            .get::<HostedModelConfigurationObservationV1>()
            .ok_or_else(|| invalid("actual model-client configuration observation missing"))?;
        configuration
            .revalidate_for_request(input.provider_id, input.model, Some(input.request_kind))
            .map_err(policy_error)?;
        if configuration.configuration().encoding != HostedModelRequestEncodingV1::ResponsesJson {
            return Err(invalid(
                "Memory exact-request composition requires Responses JSON",
            ));
        }
        let adapters = preparation::prepare(
            &self.source,
            Arc::clone(&self.adapters),
            &input,
            &configuration,
        )
        .await?;
        // Every physical attempt starts at the original signed publication and
        // actual SQLite/KG/rank route. Retained rows are never replayed as current.
        let memory = self.source.read_candidates(&self.query, self.limit).await?;
        let predictions = memory.observe_rank_predictions().await?;
        Ok(AgentdMemoryPhysicalReadV1 {
            staged: self,
            input,
            configuration,
            adapters,
            memory,
            predictions,
        })
    }

    /// Run the explicit issuer once on the retained read, then the read-only
    /// material callback and all original compilation/final-use gates.
    /// Manual hosts may still consume `read_for_materials` with their own phase.
    pub async fn prepare_attempt(
        &self,
        input: EphemeralModelInputContext<'_>,
    ) -> Result<
        (
            EphemeralModelInputProposal,
            AgentdMemoryPhysicalEvidenceV1<A>,
        ),
        AgentdError,
    > {
        let read = self.read_for_materials(input).await?;
        read.adapters
            .issue_for_physical_attempt(&read.memory, &read.predictions, &read.input)?;
        let materials =
            read.adapters
                .compilation_materials(&read.memory, &read.predictions, &read.input)?;
        read.compile(materials).await
    }
}

impl<'a, A: AgentdMemoryPhysicalAdaptersV1 + 'static> AgentdMemoryPhysicalReadV1<'a, A> {
    pub fn memory(&self) -> &AgentdOwnedMemoryCandidatesV1 {
        &self.memory
    }

    pub fn rank_predictions(&self) -> &AgentdMemoryRankPredictionsV1 {
        &self.predictions
    }

    pub fn request(&self) -> &EphemeralModelInputContext<'a> {
        &self.input
    }

    /// The same prepared instance subsequently verifies records and tokenizes
    /// the Context and complete provider body. It is never replaced on resume.
    pub fn prepared_adapters(&self) -> &A {
        self.adapters.as_ref()
    }

    /// Consume the retained read with independently admitted material. The
    /// existing complete compilation, budgets, current owners, guard and body
    /// checks still apply; elapsed time cannot renew any original deadline.
    pub async fn compile(
        self,
        materials: AgentdMemoryPhysicalMaterialsV1,
    ) -> Result<
        (
            EphemeralModelInputProposal,
            AgentdMemoryPhysicalEvidenceV1<A>,
        ),
        AgentdError,
    > {
        let Self {
            staged,
            input,
            configuration,
            adapters,
            memory,
            predictions,
        } = self;
        let canonical_request_budget = if let Some(original) = &staged.canonical_prompt {
            original
                .require_provider(input.provider_id, input.model)
                .map_err(invalid)?;
            if &materials.request.model_profile != original.model_profile()
                || materials.request.prompt_portfolio_digest
                    != original.compiled().portfolio_receipt_digest
            {
                return Err(invalid(
                    "Memory material differs from the prepared canonical profile or Prompt portfolio",
                ));
            }
            Some(original.compiled().compiled.receipt().token_upper_bound())
        } else {
            None
        };
        let mut compilation =
            compile_memory(memory, predictions, materials, adapters.as_ref(), &input)?;
        if let Some(budget) = canonical_request_budget {
            // The actual complete provider body must fit both original Context
            // owners' budgets. A later Memory material cannot widen the original
            // canonical Prompt preparation's request limit.
            compilation.maximum_final_request_tokens =
                compilation.maximum_final_request_tokens.min(budget);
        }
        let payload = MemoryPayload::from_memory(&compilation.context)?;
        let byte_count =
            u32::try_from(payload.content.len()).map_err(|_| invalid("Memory byte bounds"))?;
        if byte_count == 0 || byte_count > input.max_content_bytes {
            return Err(invalid(
                "complete Memory payload exceeds the unchanged physical input byte budget",
            ));
        }
        let exact_tokens = adapters
            .count_tokens(payload.content.as_bytes())
            .map_err(invalid)?;
        if adapters.tokenizer_digest() != compilation.context.profile.tokenizer_digest
            || exact_tokens == 0
        {
            return Err(invalid(
                "physical payload tokenizer changed or returned an empty count",
            ));
        }
        let claim = u32::try_from(exact_tokens.max(u64::from(byte_count)))
            .map_err(|_| invalid("Memory token claim"))?;
        if claim > input.max_content_tokens
            || input
                .model_context_window
                .is_some_and(|window| window <= 0 || i64::from(claim) > window)
        {
            return Err(invalid(
                "complete Memory payload exceeds the unchanged physical input token budget",
            ));
        }
        let contribution_read = compilation.context.revalidate_memory().await?;
        adapters.require_ready_for_physical_attempt(input.attempt_id, &configuration)?;
        configuration.revalidate().map_err(policy_error)?;
        let source_binding = source_binding(&compilation, &payload, &input, &configuration)?;
        let content_hash = ModelProviderSha256Digest::parse(
            Digest32::of_bytes(payload.content.as_bytes()).to_string(),
        )
        .map_err(policy_error)?;
        let proposal = EphemeralModelInputProposal::new(
            EphemeralModelInputSource::parse(EPHEMERAL_OBJECTIVE_MEMORY_CONTEXT_SOURCE)
                .map_err(policy_error)?,
            input.attempt_id,
            input.base_logical_request_sha256.clone(),
            input.thread_id,
            input.turn_id,
            source_binding,
            content_hash,
            payload.content.clone(),
            claim,
        )
        .map_err(policy_error)?;
        let attempt = Arc::new(MemoryAttempt::new(
            AttemptIdentity {
                attempt_id: input.attempt_id.to_owned(),
                thread_id: input.thread_id.to_owned(),
                turn_id: input.turn_id.to_owned(),
                provider_id: input.provider_id.to_owned(),
                model: input.model.to_owned(),
                configuration: configuration.as_ref().clone(),
            },
            compilation,
            payload,
            adapters,
            contribution_read,
        ));
        let proposal = proposal
            .with_final_use_guard(Box::new(MemoryGuard(Arc::clone(&attempt))))
            .with_encoded_body_observer(attempt.clone());
        Ok((proposal, AgentdMemoryPhysicalEvidenceV1(attempt)))
    }
}
