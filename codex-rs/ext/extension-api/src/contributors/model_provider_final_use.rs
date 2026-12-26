use super::ModelProviderInvocationInput;
use super::ModelProviderRequestKind;
use super::ModelProviderSha256Digest;
use super::ModelProviderTransport;

/// Owned, secret-free facts copied from the finalized physical invocation.
///
/// This is an observation, not provider authority. Core passes it to an
/// attempt's one-shot guard only after the real policy lease was acquired.
/// Its digests describe the host's actual request; no raw request is retained.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct EphemeralModelInputFinalUseBinding {
    pub attempt_id: String,
    pub request_binding_id: String,
    pub thread_id: String,
    pub turn_id: String,
    pub request_kind: ModelProviderRequestKind,
    pub provider_id: String,
    pub provider_config_sha256: ModelProviderSha256Digest,
    pub model: String,
    pub transport: ModelProviderTransport,
    pub logical_request_sha256: ModelProviderSha256Digest,
    pub wire_semantic_sha256: ModelProviderSha256Digest,
    pub ephemeral_input_sha256: Option<ModelProviderSha256Digest>,
    pub ephemeral_input_witness_sha256: Option<ModelProviderSha256Digest>,
    pub previous_response_id_sha256: Option<ModelProviderSha256Digest>,
    pub generate: bool,
}

impl From<&ModelProviderInvocationInput<'_>> for EphemeralModelInputFinalUseBinding {
    fn from(input: &ModelProviderInvocationInput<'_>) -> Self {
        Self {
            attempt_id: input.attempt_id.to_owned(),
            request_binding_id: input.request_binding_id.to_owned(),
            thread_id: input.thread_id.to_owned(),
            turn_id: input.turn_id.to_owned(),
            request_kind: input.request_kind,
            provider_id: input.provider_id.to_owned(),
            provider_config_sha256: input.provider_config_sha256.clone(),
            model: input.model.to_owned(),
            transport: input.transport,
            logical_request_sha256: input.logical_request_sha256.clone(),
            wire_semantic_sha256: input.wire_semantic_sha256.clone(),
            ephemeral_input_sha256: input.ephemeral_input_sha256.cloned(),
            ephemeral_input_witness_sha256: input.ephemeral_input_witness_sha256.cloned(),
            previous_response_id_sha256: input.previous_response_id_sha256.cloned(),
            generate: input.generate,
        }
    }
}
