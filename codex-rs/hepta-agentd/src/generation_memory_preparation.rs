//! Actual Core attempt/configuration capture and bounded cold preparation.
//! Startup precedes the original Memory read lease. A prepared owner cannot
//! adopt another attempt, extend its expiry, or restart a failed worker.

use std::sync::Arc;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::Ordering;
use std::time::Instant;

use codex_extension_api::EPHEMERAL_MODEL_INPUT_SCHEMA_VERSION;
use codex_extension_api::EphemeralModelInputContext;
use codex_extension_api::HostedModelConfigurationObservationV1;
use codex_extension_api::HostedModelRequestEncodingV1;
use codex_extension_api::ModelProviderPolicyError;
use codex_extension_api::ModelProviderPolicyFuture;
use codex_extension_api::ModelProviderRequestKind;
use codex_extension_api::ModelProviderTransport;
use codex_hepta_context_compiler::ExactProviderRequestTokenizerV2;
use codex_hepta_context_compiler::ExactTokenizerIdentityV2;
use codex_hepta_context_compiler::GenerationTokenizerArtifactV1;
use codex_hepta_types::StableId;

use super::AgentdError;
use super::AgentdGenerationMemoryAdaptersV1;
use super::AgentdGenerationMemoryMaterialOwnerV1;
use super::AgentdMemoryPhysicalAdaptersV1;
use super::invalid;
use super::invalid_policy;

pub(super) struct GenerationAttempt {
    pub(super) attempt_id: StableId,
    pub(super) configuration: HostedModelConfigurationObservationV1,
    pub(super) worker: GenerationTokenizerArtifactV1,
    pub(super) identity: ExactTokenizerIdentityV2,
}

pub(super) fn observe_request<M: AgentdGenerationMemoryMaterialOwnerV1>(
    template: &AgentdGenerationMemoryAdaptersV1<M>,
    request: &EphemeralModelInputContext<'_>,
) -> Result<(StableId, HostedModelConfigurationObservationV1), AgentdError> {
    let attempt = StableId::new(request.attempt_id).map_err(invalid)?;
    if request.schema_version != EPHEMERAL_MODEL_INPUT_SCHEMA_VERSION
        || request.request_kind != ModelProviderRequestKind::Turn
        || request.transport != ModelProviderTransport::Http
        || !request.generate
        || request.thread_store.level_id() != request.thread_id
        || request.turn_store.level_id() != request.turn_id
        || request.provider_id != template.selection.provider_id
        || request.model != template.selection.model
    {
        return Err(invalid(
            "generation preparation differs from the actual physical request",
        ));
    }
    let configuration = request
        .turn_store
        .get::<HostedModelConfigurationObservationV1>()
        .ok_or_else(|| invalid("actual model-client configuration observation missing"))?
        .as_ref()
        .clone();
    configuration
        .revalidate_for_request(
            request.provider_id,
            request.model,
            Some(request.request_kind),
        )
        .map_err(invalid_policy)?;
    if configuration.configuration().encoding != HostedModelRequestEncodingV1::ResponsesJson {
        return Err(invalid(
            "generation Memory requires the existing Responses JSON path",
        ));
    }
    Ok((attempt, configuration))
}

fn require_budget(deadline: Instant, cancelled: &AtomicBool) -> Result<(), AgentdError> {
    if Instant::now() >= deadline || cancelled.load(Ordering::Acquire) {
        return Err(invalid(
            "original Objective preparation deadline or ownership expired",
        ));
    }
    Ok(())
}

fn policy_error(error: impl std::fmt::Display) -> ModelProviderPolicyError {
    ModelProviderPolicyError::new("generation_memory_unavailable", error.to_string())
}

pub(super) fn prepare<M: AgentdGenerationMemoryMaterialOwnerV1 + 'static>(
    template: Arc<AgentdGenerationMemoryAdaptersV1<M>>,
    request: &EphemeralModelInputContext<'_>,
    original_deadline: Instant,
    cancelled: Arc<AtomicBool>,
) -> ModelProviderPolicyFuture<'static, Arc<AgentdGenerationMemoryAdaptersV1<M>>> {
    // Copy only the real Core identity and weak model-client observation while
    // the callback borrow is live. An Objective run ID is never substituted.
    let observed = observe_request(&template, request);
    Box::pin(async move {
        let (attempt, configuration) = observed.map_err(policy_error)?;
        require_budget(original_deadline, &cancelled).map_err(policy_error)?;
        template
            .check_material_owner(&configuration)
            .map_err(policy_error)?;
        require_budget(original_deadline, &cancelled).map_err(policy_error)?;
        if template.prepared.is_some() {
            template
                .require_ready_for_physical_attempt(attempt.as_str(), &configuration)
                .map_err(policy_error)?;
            require_budget(original_deadline, &cancelled).map_err(policy_error)?;
            return Ok(template);
        }

        let materials = Arc::clone(&template.materials)
            .for_physical_attempt(
                &attempt,
                &configuration,
                &template.selection,
                &template.profile,
            )
            .map_err(policy_error)?;
        require_budget(original_deadline, &cancelled).map_err(policy_error)?;
        let template = Arc::new(AgentdGenerationMemoryAdaptersV1 {
            runtime: template.runtime.clone(),
            selection: template.selection.clone(),
            profile: template.profile.clone(),
            materials,
            verifier: template.verifier,
            prepared: None,
        });
        template
            .check_material_owner(&configuration)
            .map_err(policy_error)?;
        require_budget(original_deadline, &cancelled).map_err(policy_error)?;

        let startup_template = Arc::clone(&template);
        let startup_configuration = configuration.clone();
        let startup_attempt = attempt.clone();
        let startup_cancelled = Arc::clone(&cancelled);
        let task = tokio::task::spawn_blocking(
            move || -> Result<GenerationTokenizerArtifactV1, AgentdError> {
                require_budget(original_deadline, &startup_cancelled)?;
                startup_template.check_material_owner(&startup_configuration)?;
                require_budget(original_deadline, &startup_cancelled)?;
                let worker = GenerationTokenizerArtifactV1::prepare_for_attempt_until(
                    startup_template.runtime.clone(),
                    startup_template.selection.clone(),
                    startup_attempt,
                    original_deadline,
                    startup_cancelled.as_ref(),
                )
                .map_err(invalid)?;
                let checked = require_budget(original_deadline, &startup_cancelled)
                    .and_then(|()| startup_template.check_material_owner(&startup_configuration))
                    .and_then(|()| require_budget(original_deadline, &startup_cancelled));
                if let Err(error) = checked {
                    worker.close().map_err(invalid)?;
                    return Err(error);
                }
                Ok(worker)
            },
        );
        // The original preparation owner sets the shared cancellation bit when
        // this future is dropped. The blocking worker receives that same bit;
        // timeout_at alone would not stop an in-flight synchronous startup.
        let worker = task.await.map_err(policy_error)?.map_err(policy_error)?;
        let admitted = (|| {
            require_budget(original_deadline, &cancelled)?;
            template.check_material_owner(&configuration)?;
            let identity = worker.identity().map_err(invalid)?;
            if identity.provider_id() != template.selection.provider_id
                || identity.model() != template.selection.model
                || identity.identity_digest() != template.profile.tokenizer_digest
                || worker.counting_profile_sha256() != template.selection.counting_profile_sha256
            {
                return Err(invalid(
                    "actual worker does not match the independently admitted profile",
                ));
            }
            require_budget(original_deadline, &cancelled)?;
            Ok(identity)
        })();
        let identity = match admitted {
            Ok(value) => value,
            Err(error) => {
                worker.close().map_err(policy_error)?;
                return Err(policy_error(error));
            }
        };
        let prepared = Arc::new(AgentdGenerationMemoryAdaptersV1 {
            runtime: template.runtime.clone(),
            selection: template.selection.clone(),
            profile: template.profile.clone(),
            materials: Arc::clone(&template.materials),
            verifier: template.verifier,
            prepared: Some(GenerationAttempt {
                attempt_id: attempt.clone(),
                configuration: configuration.clone(),
                worker,
                identity,
            }),
        });
        let ready = prepared
            .require_ready_for_physical_attempt(attempt.as_str(), &configuration)
            .and_then(|()| require_budget(original_deadline, &cancelled));
        if let Err(error) = ready {
            prepared.close_prepared().map_err(policy_error)?;
            return Err(policy_error(error));
        }
        Ok(prepared)
    })
}
