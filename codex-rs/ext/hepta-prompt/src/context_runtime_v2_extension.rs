use super::ContextCompilerRuntimeAttachmentMetadataV2;
use super::ContextCompilerRuntimeDispatchV2;
use super::ContextCompilerRuntimeFinalUseV2;
use super::ContextCompilerRuntimeHostErrorV2;
use super::ContextCompilerRuntimeHostV2;
use super::ContextCompilerRuntimePrepareRequestV2;
use super::ContextCompilerRuntimeTerminalV2;
use crate::provider_bound;
use codex_extension_api::ContextContributor;
use codex_extension_api::EphemeralModelInputContext;
use codex_extension_api::EphemeralModelInputContributor;
use codex_extension_api::EphemeralModelInputFinalUseGuard;
use codex_extension_api::EphemeralModelInputProposal;
use codex_extension_api::EphemeralModelInputSource;
use codex_extension_api::ExtensionData;
use codex_extension_api::ExtensionFuture;
use codex_extension_api::ExtensionRegistryBuilder;
use codex_extension_api::MODEL_PROVIDER_POLICY_INPUT_SCHEMA_VERSION;
use codex_extension_api::ModelProviderAttemptLease;
use codex_extension_api::ModelProviderInvocationInput;
use codex_extension_api::ModelProviderPolicyContributor;
use codex_extension_api::ModelProviderPolicyDecision;
use codex_extension_api::ModelProviderPolicyError;
use codex_extension_api::ModelProviderPolicyFuture;
use codex_extension_api::ModelProviderRequestKind;
use codex_extension_api::ModelProviderSha256Digest;
use codex_extension_api::ModelProviderTerminal as ApiTerminal;
use codex_extension_api::ModelProviderTransport as ApiTransport;
use codex_extension_api::PromptFragment;
use codex_extension_api::TurnContextContributionInput;
use codex_hepta_contracts::PROVIDER_EVIDENCE_SCHEMA_VERSION;
use codex_hepta_contracts::ProviderInvocationIntent;
use codex_hepta_contracts::ProviderRequestBinding;
use codex_hepta_contracts::ProviderRequestKind;
use codex_hepta_contracts::ProviderTerminal;
use codex_hepta_contracts::ProviderTransport;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_types::Digest32;
use std::collections::BTreeMap;
use std::sync::Arc;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;
use tokio::sync::Mutex;

const SOURCE_ID: &str = "hepta_context_compiler_v2";
const MAX_ID_BYTES: usize = 256;

#[derive(Clone)]
struct PreparedAttemptV2 {
    metadata: ContextCompilerRuntimeAttachmentMetadataV2,
    thread_id: String,
    turn_id: String,
    provider_id: String,
    model: String,
}

#[derive(Default)]
struct ContextCompilerRuntimeTurnStateV2 {
    attempts: Mutex<BTreeMap<String, PreparedAttemptV2>>,
}

#[derive(Clone)]
struct ContextCompilerRuntimeExtensionV2 {
    host: ContextCompilerRuntimeHostV2,
}

impl ContextContributor for ContextCompilerRuntimeExtensionV2 {
    fn contribute_turn_context<'a>(
        &'a self,
        input: TurnContextContributionInput<'a>,
    ) -> ExtensionFuture<'a, Vec<PromptFragment>> {
        Box::pin(async move {
            // Core captures the tokenizer before physical-send input preparation.
            if let Some(tokenizer) = &self.host.exact_tokenizer {
                provider_bound::install_turn_tokenizer(input.turn_store, tokenizer);
            }
            Vec::new()
        })
    }
}

impl EphemeralModelInputContributor for ContextCompilerRuntimeExtensionV2 {
    fn is_active(&self, _thread_store: &ExtensionData, _turn_store: &ExtensionData) -> bool {
        true
    }

    fn contribute<'a>(
        &'a self,
        input: EphemeralModelInputContext<'a>,
    ) -> ModelProviderPolicyFuture<'a, Option<EphemeralModelInputProposal>> {
        Box::pin(async move {
            if input.request_kind != ModelProviderRequestKind::Turn || !input.generate {
                return Ok(None);
            }
            let prepared = self
                .host
                .prepare(ContextCompilerRuntimePrepareRequestV2 {
                    attempt_id: input.attempt_id.to_owned(),
                    base_logical_request_sha256: input.base_logical_request_sha256.clone(),
                    thread_id: input.thread_id.to_owned(),
                    turn_id: input.turn_id.to_owned(),
                    provider_id: input.provider_id.to_owned(),
                    model: input.model.to_owned(),
                    model_context_window: input.model_context_window,
                })
                .await
                .map_err(policy_error)?;
            let Some(prepared) = prepared else {
                return Ok(None);
            };
            let (metadata, payload) = prepared.into_parts();
            metadata.validate().map_err(policy_error)?;
            let now = current_unix_ms().map_err(policy_error)?;
            if now >= metadata.deadline_ms
                || Digest32::of_bytes(input.provider_id.as_bytes()) != metadata.provider_id_digest
                || Digest32::of_bytes(input.model.as_bytes()) != metadata.provider_model_digest
                || input.model_context_window.is_some_and(|window| {
                    window <= 0 || metadata.serialized_token_count > window as u64
                })
            {
                return Err(ModelProviderPolicyError::new(
                    "context_compiler_runtime_prepare_binding_mismatch",
                    "prepared context does not match the physical provider attempt",
                ));
            }
            // This attachment is not authority to enlarge the host's input slot.
            // Match Core's conservative charge of the exact developer text before
            // registering any attempt state.
            let rendered_byte_charge = payload.len() as u64;
            if payload.len()
                > input
                    .max_content_bytes
                    .min(codex_extension_api::EPHEMERAL_MODEL_INPUT_MAX_CONTENT_BYTES)
                    as usize
                || metadata.serialized_token_count
                    > u64::from(
                        input
                            .max_content_tokens
                            .min(codex_extension_api::EPHEMERAL_MODEL_INPUT_MAX_CONTENT_TOKENS),
                    )
                || rendered_byte_charge
                    > u64::from(
                        input
                            .max_content_tokens
                            .min(codex_extension_api::EPHEMERAL_MODEL_INPUT_MAX_CONTENT_TOKENS),
                    )
                || input
                    .model_context_window
                    .is_some_and(|window| window <= 0 || rendered_byte_charge > window as u64)
            {
                return Err(ModelProviderPolicyError::new(
                    "context_compiler_runtime_host_budget_exceeded",
                    "prepared developer text exceeds the host-owned input slot",
                ));
            }
            let attempt = PreparedAttemptV2 {
                metadata: metadata.clone(),
                thread_id: input.thread_id.to_owned(),
                turn_id: input.turn_id.to_owned(),
                provider_id: input.provider_id.to_owned(),
                model: input.model.to_owned(),
            };
            let state = input
                .turn_store
                .get_or_init(ContextCompilerRuntimeTurnStateV2::default);
            let mut attempts = state.attempts.lock().await;
            if let Some(existing) = attempts.get(input.attempt_id) {
                if existing.metadata != attempt.metadata
                    || existing.thread_id != attempt.thread_id
                    || existing.turn_id != attempt.turn_id
                    || existing.provider_id != attempt.provider_id
                    || existing.model != attempt.model
                {
                    return Err(ModelProviderPolicyError::new(
                        "context_compiler_runtime_attempt_conflict",
                        "one physical attempt cannot bind two context preparations",
                    ));
                }
            } else {
                attempts.insert(input.attempt_id.to_owned(), attempt);
            }
            drop(attempts);

            let source = EphemeralModelInputSource::parse(SOURCE_ID)?;
            let source_binding =
                ModelProviderSha256Digest::parse(metadata.source_binding_digest.to_string())?;
            let content_digest =
                ModelProviderSha256Digest::parse(metadata.payload_digest.to_string())?;
            let claimed_token_count =
                u32::try_from(metadata.serialized_token_count).map_err(|_| {
                    ModelProviderPolicyError::new(
                        "context_compiler_runtime_token_count_invalid",
                        "compiled context token count exceeds the runtime contract",
                    )
                })?;
            let guard = ContextCompilerFinalUseGuardV2 {
                host: self.host.clone(),
                request: ContextCompilerRuntimeFinalUseV2 {
                    metadata,
                    attempt_id: input.attempt_id.to_owned(),
                    thread_id: input.thread_id.to_owned(),
                    turn_id: input.turn_id.to_owned(),
                    provider_id: input.provider_id.to_owned(),
                    model: input.model.to_owned(),
                },
            };
            EphemeralModelInputProposal::new_developer_policy(
                source,
                input.attempt_id,
                input.base_logical_request_sha256.clone(),
                input.thread_id,
                input.turn_id,
                source_binding,
                content_digest,
                payload,
                claimed_token_count,
            )
            .map(|proposal| Some(proposal.with_final_use_guard(Box::new(guard))))
        })
    }
}

struct ContextCompilerFinalUseGuardV2 {
    host: ContextCompilerRuntimeHostV2,
    request: ContextCompilerRuntimeFinalUseV2,
}

impl EphemeralModelInputFinalUseGuard for ContextCompilerFinalUseGuardV2 {
    fn revalidate(self: Box<Self>) -> ModelProviderPolicyFuture<'static, ()> {
        Box::pin(async move {
            self.host
                .final_use(self.request)
                .await
                .map_err(policy_error)
        })
    }
}

impl ModelProviderPolicyContributor for ContextCompilerRuntimeExtensionV2 {
    fn is_active(&self, _thread_store: &ExtensionData) -> bool {
        true
    }

    fn begin<'a>(
        &'a self,
        input: ModelProviderInvocationInput<'a>,
    ) -> ModelProviderPolicyFuture<'a, ModelProviderPolicyDecision> {
        Box::pin(async move {
            if input.request_kind != ModelProviderRequestKind::Turn || !input.generate {
                return Ok(ModelProviderPolicyDecision::Allow {
                    lease: Box::new(ContextCompilerNoopLeaseV2),
                });
            }
            if let Some(tokenizer) = &self.host.exact_tokenizer
                && let Some(blocked) = provider_bound::check_tokenization(&input, tokenizer)
            {
                return Ok(blocked);
            }
            let state = input
                .turn_store
                .get_or_init(ContextCompilerRuntimeTurnStateV2::default);
            let prepared = state.attempts.lock().await.get(input.attempt_id).cloned();
            let Some(prepared) = prepared else {
                return Ok(ModelProviderPolicyDecision::Allow {
                    lease: Box::new(ContextCompilerNoopLeaseV2),
                });
            };
            if input.thread_id != prepared.thread_id
                || input.turn_id != prepared.turn_id
                || input.provider_id != prepared.provider_id
                || input.model != prepared.model
                || input.thread_store.level_id() != input.thread_id
                || input.turn_store.level_id() != input.turn_id
            {
                return Err(ModelProviderPolicyError::new(
                    "context_compiler_runtime_scope_mismatch",
                    "compiled context attempt does not match provider scope",
                ));
            }
            let expected_input = prepared.metadata.payload_digest.to_string();
            if input
                .ephemeral_input_sha256
                .map(ModelProviderSha256Digest::as_str)
                != Some(expected_input.as_str())
                || input.ephemeral_input_witness_sha256.is_none()
            {
                return Err(ModelProviderPolicyError::new(
                    "context_compiler_runtime_provider_input_mismatch",
                    "provider request does not contain the exact compiled context bytes and host witness",
                ));
            }
            let now = current_unix_ms().map_err(policy_error)?;
            if now >= prepared.metadata.deadline_ms {
                return Ok(ModelProviderPolicyDecision::Block {
                    reason_code: "context_compiler_runtime_attachment_expired".to_owned(),
                    message: "compiled context expired before provider dispatch".to_owned(),
                });
            }
            let intent = provider_intent(&input)?;
            let dispatch = ContextCompilerRuntimeDispatchV2::new(prepared.metadata, intent, now)
                .map_err(policy_error)?;
            self.host
                .dispatch(dispatch.clone())
                .await
                .map_err(policy_error)?;
            Ok(ModelProviderPolicyDecision::Allow {
                lease: Box::new(ContextCompilerAttemptLeaseV2 {
                    host: self.host.clone(),
                    dispatch,
                }),
            })
        })
    }
}

struct ContextCompilerNoopLeaseV2;

impl ModelProviderAttemptLease for ContextCompilerNoopLeaseV2 {
    fn finish(self: Box<Self>, _terminal: ApiTerminal) -> ModelProviderPolicyFuture<'static, ()> {
        Box::pin(std::future::ready(Ok(())))
    }
}

struct ContextCompilerAttemptLeaseV2 {
    host: ContextCompilerRuntimeHostV2,
    dispatch: ContextCompilerRuntimeDispatchV2,
}

impl ModelProviderAttemptLease for ContextCompilerAttemptLeaseV2 {
    fn finish(self: Box<Self>, terminal: ApiTerminal) -> ModelProviderPolicyFuture<'static, ()> {
        Box::pin(async move {
            let observed_unix_ms = current_unix_ms().map_err(policy_error)?;
            let terminal = provider_terminal(terminal)?;
            let record =
                ContextCompilerRuntimeTerminalV2::new(self.dispatch, terminal, observed_unix_ms)
                    .map_err(policy_error)?;
            self.host.record(record).await.map_err(policy_error)
        })
    }
}

pub(crate) fn install_context_compiler_runtime_v2<C: Sync>(
    builder: &mut ExtensionRegistryBuilder<C>,
    host: ContextCompilerRuntimeHostV2,
) {
    let extension = Arc::new(ContextCompilerRuntimeExtensionV2 { host });
    if extension.host.exact_tokenizer.is_some() {
        builder.prompt_contributor(extension.clone());
    }
    builder.ephemeral_model_input_contributor(extension.clone());
    builder.model_provider_policy_contributor(extension);
}

fn provider_intent(
    input: &ModelProviderInvocationInput<'_>,
) -> Result<ProviderInvocationIntent, ModelProviderPolicyError> {
    if input.schema_version != MODEL_PROVIDER_POLICY_INPUT_SCHEMA_VERSION {
        return Err(ModelProviderPolicyError::new(
            "context_compiler_runtime_provider_schema_unsupported",
            "unsupported model-provider policy input schema version",
        ));
    }
    for (label, value) in [
        ("attempt id", input.attempt_id),
        ("request binding id", input.request_binding_id),
        ("thread id", input.thread_id),
        ("turn id", input.turn_id),
        ("provider id", input.provider_id),
        ("model", input.model),
    ] {
        if value.trim().is_empty() || value.len() > MAX_ID_BYTES {
            return Err(ModelProviderPolicyError::new(
                "context_compiler_runtime_provider_identity_invalid",
                format!("provider invocation requires a bounded non-empty {label}"),
            ));
        }
    }
    if input.ephemeral_input_sha256.is_some() != input.ephemeral_input_witness_sha256.is_some() {
        return Err(ModelProviderPolicyError::new(
            "context_compiler_runtime_ephemeral_input_incomplete",
            "context compiler provider input requires both content and witness digests",
        ));
    }
    let binding = ProviderRequestBinding {
        schema_version: PROVIDER_EVIDENCE_SCHEMA_VERSION,
        thread_id: input.thread_id.to_owned(),
        turn_id: input.turn_id.to_owned(),
        host_request_binding_id_sha256: Sha256Digest::for_bytes(
            input.request_binding_id.as_bytes(),
        ),
        request_kind: match input.request_kind {
            ModelProviderRequestKind::Turn => ProviderRequestKind::Turn,
            ModelProviderRequestKind::Prewarm => ProviderRequestKind::Prewarm,
            ModelProviderRequestKind::Compaction => ProviderRequestKind::Compaction,
            ModelProviderRequestKind::Memory => ProviderRequestKind::Memory,
        },
        provider_id: input.provider_id.to_owned(),
        provider_config_sha256: contract_digest(input.provider_config_sha256.as_str())?,
        model: input.model.to_owned(),
        transport: match input.transport {
            ApiTransport::Http => ProviderTransport::Http,
            ApiTransport::WebSocket => ProviderTransport::WebSocket,
        },
        endpoint_sha256: contract_digest(input.endpoint_sha256.as_str())?,
        logical_request_sha256: contract_digest(input.logical_request_sha256.as_str())?,
        wire_semantic_sha256: contract_digest(input.wire_semantic_sha256.as_str())?,
        ephemeral_input_sha256: input
            .ephemeral_input_sha256
            .map(|digest| contract_digest(digest.as_str()))
            .transpose()?,
        ephemeral_input_witness_sha256: input
            .ephemeral_input_witness_sha256
            .map(|digest| contract_digest(digest.as_str()))
            .transpose()?,
        previous_response_id_sha256: input
            .previous_response_id_sha256
            .map(|digest| contract_digest(digest.as_str()))
            .transpose()?,
        generate: input.generate,
    };
    let intent = ProviderInvocationIntent::for_host_attempt_id(input.attempt_id, binding);
    intent.validate().map_err(|detail| {
        ModelProviderPolicyError::new("context_compiler_runtime_provider_intent_invalid", detail)
    })?;
    Ok(intent)
}

fn provider_terminal(terminal: ApiTerminal) -> Result<ProviderTerminal, ModelProviderPolicyError> {
    Ok(match terminal {
        ApiTerminal::Completed {
            response_id_sha256,
            response_items_sha256,
            token_usage_sha256,
            end_turn,
        } => ProviderTerminal::Completed {
            response_id_sha256: contract_digest(response_id_sha256.as_str())?,
            response_items_sha256: contract_digest(response_items_sha256.as_str())?,
            token_usage_sha256: contract_digest(token_usage_sha256.as_str())?,
            end_turn,
        },
        ApiTerminal::CompletedUnary { .. } => ProviderTerminal::Indeterminate {
            reason_code: "unexpected_unary_terminal_for_turn".to_owned(),
            partial_response_sha256: None,
        },
        ApiTerminal::Rejected { reason_code } => ProviderTerminal::Rejected {
            reason_code: stable_reason_code(reason_code)?,
        },
        ApiTerminal::NotDispatched { reason_code } => ProviderTerminal::NotDispatched {
            reason_code: stable_reason_code(reason_code)?,
        },
        ApiTerminal::Indeterminate {
            reason_code,
            partial_response_sha256,
        } => ProviderTerminal::Indeterminate {
            reason_code: stable_reason_code(reason_code)?,
            partial_response_sha256: partial_response_sha256
                .map(|digest| contract_digest(digest.as_str()))
                .transpose()?,
        },
    })
}

fn stable_reason_code(value: String) -> Result<String, ModelProviderPolicyError> {
    if (1..=128).contains(&value.len())
        && value.bytes().all(|byte| {
            byte.is_ascii_lowercase() || byte.is_ascii_digit() || matches!(byte, b'_' | b'-' | b'.')
        })
    {
        Ok(value)
    } else {
        Err(ModelProviderPolicyError::new(
            "context_compiler_runtime_reason_code_invalid",
            "provider terminal reason code is not a stable secret-free identifier",
        ))
    }
}

fn contract_digest(value: &str) -> Result<Sha256Digest, ModelProviderPolicyError> {
    Sha256Digest::parse(value).map_err(|detail| {
        ModelProviderPolicyError::new("context_compiler_runtime_digest_invalid", detail)
    })
}

fn current_unix_ms() -> Result<u64, ContextCompilerRuntimeHostErrorV2> {
    let millis = SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .map_err(|_| {
            ContextCompilerRuntimeHostErrorV2::new(
                "context_compiler_runtime_clock_unavailable",
                "system clock is before the Unix epoch",
            )
        })?
        .as_millis();
    u64::try_from(millis).map_err(|_| {
        ContextCompilerRuntimeHostErrorV2::new(
            "context_compiler_runtime_clock_unavailable",
            "system clock does not fit the runtime timestamp",
        )
    })
}

fn policy_error(error: ContextCompilerRuntimeHostErrorV2) -> ModelProviderPolicyError {
    ModelProviderPolicyError::new(error.reason_code, error.detail)
}

#[cfg(test)]
#[path = "context_runtime_v2_extension_tests.rs"]
mod tests;

#[cfg(test)]
#[path = "context_runtime_v2_tokenizer_tests.rs"]
mod tokenizer_tests;
