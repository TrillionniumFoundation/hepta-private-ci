use std::sync::Arc;

use codex_api::RequestDispatchGuard;
use codex_api::ResponsesApiRequest;
use codex_extension_api::HostedModelConfigurationObservationV1;
use codex_extension_api::HostedModelConfigurationV1;
use codex_extension_api::HostedModelRequestEncodingV1;
use codex_extension_api::ModelProviderPolicyError;
use codex_extension_api::ModelProviderRequestKind;
use codex_protocol::models::ResponseItem;
use codex_protocol::openai_models::ModelInfo;

use crate::client::ModelClient;
use crate::client_common::Prompt;
use crate::model_provider_policy::canonical_sha256;

/// Projects configuration from the request that the real host just constructed.
/// Nothing here is a model-weight, exact-tokenizer or complete Lane-C identity.
fn configuration(
    provider_id: &str,
    purpose: Option<ModelProviderRequestKind>,
    prompt: &Prompt,
    model_info: &ModelInfo,
    request: &ResponsesApiRequest,
) -> Result<HostedModelConfigurationV1, ModelProviderPolicyError> {
    let tools_sha256 = if model_info.use_responses_lite {
        let Some(ResponseItem::AdditionalTools { tools, .. }) = request.input.first() else {
            return Err(ModelProviderPolicyError::new(
                "hosted_model_configuration_missing_tools",
                "the built Responses Lite request lacks its host tools prefix",
            ));
        };
        canonical_sha256(&("hosted-model-tools:v1", tools))?
    } else {
        canonical_sha256(&("hosted-model-tools:v1", &request.tools))?
    };
    Ok(HostedModelConfigurationV1 {
        provider_id: provider_id.to_string(),
        model: request.model.clone(),
        purpose,
        encoding: if model_info.use_responses_lite {
            HostedModelRequestEncodingV1::ResponsesLiteJson
        } else {
            HostedModelRequestEncodingV1::ResponsesJson
        },
        model_info_sha256: canonical_sha256(&("hosted-model-catalog:v1", model_info))?,
        instructions_sha256: canonical_sha256(&(
            "hosted-base-instructions:v1",
            &prompt.base_instructions.text,
        ))?,
        tools_sha256,
        // Do not include input, client metadata, cache keys, incremental state,
        // or an ephemeral attachment. These vary within one configuration.
        request_settings_sha256: canonical_sha256(&(
            "hosted-model-request-settings:v1",
            &request.tool_choice,
            request.parallel_tool_calls,
            &request.reasoning,
            &request.stream_options,
            &request.include,
            &request.service_tier,
            &request.text,
        ))?,
    })
}

impl ModelClient {
    /// Explicit host configuration write. No selection is inferred from the
    /// catalog or from a request observation; missing configuration stays absent.
    pub fn select_generation(
        &self,
        selection: codex_extension_api::HostedGenerationSelectionV1,
    ) -> Result<codex_extension_api::HostedGenerationSelectionObservationV1, ModelProviderPolicyError>
    {
        self.state.hosted_configuration.select_generation(selection)
    }

    /// Read the original client's already selected generation capability.
    pub fn generation_selection(
        &self,
    ) -> Result<codex_extension_api::HostedGenerationSelectionObservationV1, ModelProviderPolicyError>
    {
        self.state.hosted_configuration.generation_selection()
    }

    /// Explicitly retire that client's selection without resetting its counter.
    pub fn retire_generation_selection(&self) -> Result<(), ModelProviderPolicyError> {
        self.state
            .hosted_configuration
            .retire_generation_selection()
    }

    /// Reads the last actual selection from this client owner without minting
    /// a new value. No request has selected a configuration before the first
    /// real streaming request is built.
    pub fn hosted_configuration_observation(
        &self,
    ) -> Result<HostedModelConfigurationObservationV1, ModelProviderPolicyError> {
        self.state.hosted_configuration.current_observation()
    }

    pub(super) fn hosted_configuration_for_attempt(
        &self,
        previous: &mut Option<HostedModelConfigurationObservationV1>,
        provider_id: &str,
        purpose: Option<ModelProviderRequestKind>,
        prompt: &Prompt,
        model_info: &ModelInfo,
        request: &ResponsesApiRequest,
    ) -> Result<HostedModelConfigurationObservationV1, ModelProviderPolicyError> {
        let configuration = configuration(provider_id, purpose, prompt, model_info, request)?;
        if let Some(observation) = previous.as_ref() {
            self.state
                .hosted_configuration
                .revalidate(observation, &configuration)?;
            return Ok(observation.clone());
        }
        let observation = self.state.hosted_configuration.observe(configuration)?;
        *previous = Some(observation.clone());
        Ok(observation)
    }
}

pub(super) fn dispatch_guard(
    observation: &HostedModelConfigurationObservationV1,
) -> Arc<dyn RequestDispatchGuard> {
    Arc::new(HostedConfigurationDispatchGuard(observation.clone()))
}

struct HostedConfigurationDispatchGuard(HostedModelConfigurationObservationV1);

impl RequestDispatchGuard for HostedConfigurationDispatchGuard {
    fn revalidate(&self) -> Result<(), String> {
        self.0
            .revalidate()
            .map_err(|error| format!("{}: {}", error.reason_code(), error.detail()))
    }
}
