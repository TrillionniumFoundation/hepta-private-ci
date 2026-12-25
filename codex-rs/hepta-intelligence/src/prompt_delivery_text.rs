//! Explicit canonical UTF-8 delivery for the current prompt registry owner.
//!
//! This entry requires the Context text V3 serializer and template identities.
//! It keeps the original registry exercise, materialization and attachment gates.
//! The original binary entry and its byte format remain independent. Full
//! Prompt roles stay bound by the selected deliveries and source digests; their
//! existing Context role projection is used by the canonical text framing.

use std::collections::BTreeMap;

use codex_hepta_context_compiler::ContextRealizedItemV2;
use codex_hepta_context_compiler::ContextRoleV2;
use codex_hepta_context_compiler::ExactTokenizerV2;
use codex_hepta_context_compiler::MandatoryContextGroupV2;
use codex_hepta_context_compiler::canonical_context_text_serializer_digest_v3;
use codex_hepta_context_compiler::canonical_context_text_template_digest_v3;
use codex_hepta_context_compiler::record_canonical_text_serialization_v3;
use codex_hepta_prompt_optimizer::canonical::PromptExerciseRequestV1;
use codex_hepta_prompt_optimizer::canonical::SelectedPromptPortfolioV1;
use codex_hepta_prompt_registry::DurablePromptRegistry;
use codex_hepta_prompt_registry::PromptRoleV2;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::PromptContextCompileRequestV1;
use crate::PromptDeliveryPrepareRequestV1;
use crate::PromptPipelineErrorV1;
use crate::PromptRegistryCompilationErrorV2;
use crate::PromptRegistryCompilationRequestV2;
use crate::PromptRegistryCompiledContextV2;
use crate::compile_exercised_prompt_context_v1;
use crate::prepare_prompt_delivery_v1;

/// Compile the current registry's exact selected bytes with an explicit text
/// profile. The supplied tokenizer counts the complete canonical bundle,
/// including framing. This is not evidence for a provider's complete request
/// encoding, chat template or billing; the physical provider owner binds those.
pub fn compile_prompt_registry_text_v3(
    registry: &DurablePromptRegistry,
    portfolio: &SelectedPromptPortfolioV1,
    exercise_request: &PromptExerciseRequestV1,
    request: PromptRegistryCompilationRequestV2,
    tokenizer: &impl ExactTokenizerV2,
) -> Result<PromptRegistryCompiledContextV2, PromptRegistryCompilationErrorV2> {
    if request.registry_model_tuple != portfolio.model_tuple
        || request.now_unix_ms != exercise_request.now_unix_ms
        || request.context_model_profile.serializer_digest
            != canonical_context_text_serializer_digest_v3()
        || request.context_model_profile.template_digest
            != canonical_context_text_template_digest_v3()
    {
        return Err(PromptRegistryCompilationErrorV2::ProfileMismatch);
    }
    let model_profile = request.context_model_profile.clone();
    let prepared = compile_exercised_prompt_context_v1(
        registry,
        portfolio,
        PromptContextCompileRequestV1 {
            exercise: exercise_request.clone(),
            compilation_id: request.compilation_id,
            model_profile: request.context_model_profile,
            token_budget: request.token_budget,
            truncation_policy_digest: request.truncation_policy_digest,
            base_candidates: Vec::new(),
            mandatory_groups: vec![MandatoryContextGroupV2 {
                group_id: StableId::new("prompt:exercise-selected")
                    .map_err(|_| PromptRegistryCompilationErrorV2::Integrity)?,
                item_ids: portfolio
                    .selected
                    .iter()
                    .map(|selected| selected.realization.realization_id.clone())
                    .collect(),
                reason_digest: portfolio.receipt.receipt_digest,
            }],
        },
        tokenizer,
    )
    .map_err(PromptRegistryCompilationErrorV2::Pipeline)?;
    let by_id = prepared
        .materialization
        .payloads
        .iter()
        .map(|delivery| (delivery.binding.realization_id.clone(), delivery.clone()))
        .collect::<BTreeMap<_, _>>();
    let selected_deliveries = prepared
        .compiled
        .receipt()
        .selected_item_ids()
        .iter()
        .map(|id| {
            by_id
                .get(id)
                .cloned()
                .ok_or(PromptRegistryCompilationErrorV2::Integrity)
        })
        .collect::<Result<Vec<_>, _>>()?;
    let realizations = selected_deliveries
        .iter()
        .map(|delivery| ContextRealizedItemV2 {
            item_id: delivery.binding.realization_id.clone(),
            role: match delivery.binding.role {
                PromptRoleV2::ToolSchemaFragment => ContextRoleV2::Schema,
                PromptRoleV2::SystemInstruction
                | PromptRoleV2::DeveloperInstruction
                | PromptRoleV2::UserTemplate => ContextRoleV2::TrustedInstruction,
            },
            content: delivery.payload.clone(),
        })
        .collect();
    let canonical = record_canonical_text_serialization_v3(
        &prepared.compiled,
        &model_profile,
        request.serialization_id.clone(),
        realizations,
        tokenizer,
    )
    .map_err(|error| {
        PromptRegistryCompilationErrorV2::Pipeline(PromptPipelineErrorV1::ContextCompiler(format!(
            "{error:?}"
        )))
    })?;
    let serialized_payload = canonical.serialized_context().payload().to_vec();
    let delivery = prepare_prompt_delivery_v1(
        registry,
        portfolio,
        &prepared,
        PromptDeliveryPrepareRequestV1 {
            exercise: exercise_request.clone(),
            serialization_id: request.serialization_id,
            serialized_payload: serialized_payload.clone(),
            attachment_id: request.attachment_id,
        },
        tokenizer,
    )
    .map_err(PromptRegistryCompilationErrorV2::Pipeline)?;
    // Preserve the original second registry/admission observation and complete
    // payload measurement. Both paths must attest to exactly the same result.
    if &delivery.serialized_context != canonical.serialized_context()
        || delivery.serialized_payload != serialized_payload
    {
        return Err(PromptRegistryCompilationErrorV2::Integrity);
    }
    let snapshot = registry
        .snapshot_v2(portfolio.generation_vector_digest, &portfolio.model_tuple)
        .map_err(PromptRegistryCompilationErrorV2::Registry)?;
    let compatible = registry
        .read_compatible_v2(
            &snapshot,
            portfolio.generation_vector_digest,
            &portfolio.model_tuple,
            request.now_unix_ms,
            portfolio.receipt.factor_ids.clone(),
            u32::try_from(portfolio.selected.len())
                .map_err(|_| PromptRegistryCompilationErrorV2::Integrity)?,
        )
        .map_err(PromptRegistryCompilationErrorV2::Registry)?;
    let mut output = PromptRegistryCompiledContextV2 {
        compatible,
        exercise_receipt_digest: delivery.exercise.receipt_digest,
        portfolio_receipt_digest: portfolio.receipt.receipt_digest,
        compiled: prepared.compiled,
        model_profile,
        selected_deliveries,
        serialized_payload,
        serialization: delivery.serialization,
        serialized_context: delivery.serialized_context,
        attachment: delivery.attachment,
        delivery_set_digest: Digest32::ZERO,
        authority: AuthorityPosture::DENY_ALL,
    };
    output.delivery_set_digest = output.compute_delivery_set_digest();
    output.validate()?;
    Ok(output)
}

#[cfg(test)]
#[path = "prompt_delivery_text_tests.rs"]
mod tests;
