//! Explicit dispatch for the two preserved provider-client contracts.
//! Current remains the default; Source16d is selected before session creation.
use super::binding;
#[cfg(feature = "source16d-client-v1")]
use super::binding_source16d_v1;
use super::ephemeral_input;
#[cfg(feature = "source16d-client-v1")]
use super::ephemeral_input_source16d_v1;
use super::lifecycle::ActiveModelProviderPolicies;
use codex_extension_api::EphemeralModelInputFinalUseGuard;
use codex_extension_api::ModelProviderPolicyError;
use codex_extension_api::ModelProviderTransport;
use codex_protocol::models::ResponseItem;
use serde::Serialize;

#[derive(Debug, Clone, Copy, Default, Eq, PartialEq)]
pub(crate) enum ProviderClientProfile {
    #[default]
    Current,
    #[cfg(feature = "source16d-client-v1")]
    Source16dV1,
}
pub(crate) enum ProfiledAttemptEnvelope {
    Current(binding::ModelProviderAttemptEnvelope),
    #[cfg(feature = "source16d-client-v1")]
    Source16dV1(binding_source16d_v1::ModelProviderAttemptEnvelope),
}
pub(crate) enum ProfiledEphemeralInput {
    Current(ephemeral_input::PreparedEphemeralModelInput),
    #[cfg(feature = "source16d-client-v1")]
    Source16dV1(ephemeral_input_source16d_v1::PreparedEphemeralModelInput),
}
pub(crate) enum ProfiledEphemeralBinding {
    Current(ephemeral_input::EphemeralModelInputBinding),
    #[cfg(feature = "source16d-client-v1")]
    Source16dV1(ephemeral_input_source16d_v1::EphemeralModelInputBinding),
}
impl ProfiledEphemeralInput {
    pub(crate) fn into_parts(
        self,
    ) -> (
        ResponseItem,
        ProfiledEphemeralBinding,
        Option<Box<dyn EphemeralModelInputFinalUseGuard>>,
    ) {
        match self {
            Self::Current(prepared) => {
                let (item, binding, guard) = prepared.into_parts();
                (item, ProfiledEphemeralBinding::Current(binding), guard)
            }
            #[cfg(feature = "source16d-client-v1")]
            Self::Source16dV1(prepared) => {
                let (item, binding, guard) = prepared.into_parts();
                (item, ProfiledEphemeralBinding::Source16dV1(binding), guard)
            }
        }
    }
}
#[cfg(feature = "source16d-client-v1")]
fn profile_mismatch() -> ModelProviderPolicyError {
    ModelProviderPolicyError::new(
        "model_provider_input_profile_mismatch",
        "attempt and ephemeral input belong to different explicit client profiles",
    )
}
impl ProfiledAttemptEnvelope {
    pub(crate) async fn resolve_ephemeral_input(
        &self,
        context: &binding::ModelProviderPolicyContext<'_>,
        active_policies: &ActiveModelProviderPolicies,
        model_context_window: Option<i64>,
    ) -> Result<Option<ProfiledEphemeralInput>, ModelProviderPolicyError> {
        match self {
            Self::Current(attempt) => super::resolve_ephemeral_model_input(
                context,
                attempt,
                active_policies,
                model_context_window,
            )
            .await
            .map(|p| p.map(ProfiledEphemeralInput::Current)),
            #[cfg(feature = "source16d-client-v1")]
            Self::Source16dV1(attempt) => {
                ephemeral_input_source16d_v1::resolve_ephemeral_model_input(
                    context,
                    attempt,
                    active_policies,
                    model_context_window,
                )
                .await
                .map(|p| p.map(ProfiledEphemeralInput::Source16dV1))
            }
        }
    }
    pub(crate) fn finalize<L: Serialize, W: Serialize>(
        self,
        logical_request: &L,
        wire_semantic: &W,
        ephemeral: Option<ProfiledEphemeralBinding>,
    ) -> Result<binding::PreparedModelProviderPolicy, ModelProviderPolicyError> {
        match (self, ephemeral) {
            (Self::Current(attempt), None) => {
                attempt.finalize(logical_request, wire_semantic, None)
            }
            (Self::Current(attempt), Some(ProfiledEphemeralBinding::Current(binding))) => {
                attempt.finalize(logical_request, wire_semantic, Some(binding))
            }
            #[cfg(feature = "source16d-client-v1")]
            (Self::Source16dV1(attempt), None) => {
                attempt.finalize(logical_request, wire_semantic, None)
            }
            #[cfg(feature = "source16d-client-v1")]
            (Self::Source16dV1(attempt), Some(ProfiledEphemeralBinding::Source16dV1(binding))) => {
                attempt.finalize(logical_request, wire_semantic, Some(binding))
            }
            #[cfg(feature = "source16d-client-v1")]
            _ => Err(profile_mismatch()),
        }
    }
}
impl ProviderClientProfile {
    #[allow(clippy::too_many_arguments)]
    pub(crate) fn prepare_attempt<L: Serialize>(
        self,
        context: &binding::ModelProviderPolicyContext<'_>,
        provider_id: &str,
        model: &str,
        transport: ModelProviderTransport,
        endpoint: &str,
        logical_request: &L,
        previous_response_id: Option<&str>,
        generate: bool,
    ) -> Result<ProfiledAttemptEnvelope, ModelProviderPolicyError> {
        match self {
            Self::Current => super::prepare_model_provider_attempt(
                context,
                provider_id,
                model,
                transport,
                endpoint,
                logical_request,
                previous_response_id,
                generate,
            )
            .map(ProfiledAttemptEnvelope::Current),
            #[cfg(feature = "source16d-client-v1")]
            Self::Source16dV1 => binding_source16d_v1::prepare_model_provider_attempt(
                context,
                provider_id,
                model,
                transport,
                endpoint,
                logical_request,
                previous_response_id,
                generate,
            )
            .map(ProfiledAttemptEnvelope::Source16dV1),
        }
    }
    #[allow(clippy::too_many_arguments)]
    pub(crate) fn prepare_policy<L: Serialize, W: Serialize>(
        self,
        context: &binding::ModelProviderPolicyContext<'_>,
        provider_id: &str,
        model: &str,
        transport: ModelProviderTransport,
        endpoint: &str,
        logical_request: &L,
        wire_semantic: &W,
        previous_response_id: Option<&str>,
        generate: bool,
    ) -> Result<binding::PreparedModelProviderPolicy, ModelProviderPolicyError> {
        match self {
            Self::Current => super::prepare_model_provider_policy(
                context,
                provider_id,
                model,
                transport,
                endpoint,
                logical_request,
                wire_semantic,
                previous_response_id,
                generate,
            ),
            #[cfg(feature = "source16d-client-v1")]
            Self::Source16dV1 => binding_source16d_v1::prepare_model_provider_policy(
                context,
                provider_id,
                model,
                transport,
                endpoint,
                logical_request,
                wire_semantic,
                previous_response_id,
                generate,
            ),
        }
    }
}

#[cfg(all(test, feature = "source16d-client-v1"))]
#[path = "client_profile_tests.rs"]
mod tests;
