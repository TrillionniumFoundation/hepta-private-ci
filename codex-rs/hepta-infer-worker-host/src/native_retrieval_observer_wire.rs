//! Additive v2 payload inside the existing protected Observer transport.
//! The outer request/response protocol and ordinary v1 payload bytes are unchanged.

use codex_hepta_agentd::NativeRetrievalTerminalCaptureBindingV2;
use codex_hepta_agentd::SignedNativeTerminalOutcomeV1;
use codex_hepta_agentd::decode_native_retrieval_terminal_capture_payload_v2;
use codex_hepta_agentd::native_retrieval_terminal_outcome_relation_payload_v2;
use codex_hepta_agentd::native_terminal_capture_payload_v1;
use codex_hepta_agentd::native_terminal_outcome_relation_payload_v1;
use codex_hepta_infer_core::durable_control::capture::NativeCaptureRequestV1;
use codex_hepta_infer_core::durable_control::native::NativeRunOutput;
use serde::Deserialize;
use serde::Serialize;

use super::NATIVE_OBSERVER_SCHEMA_V1;
use super::NativeObserverPayloadV1;
use super::NativeTypedRetrievalObserverPayloadV3;
use super::Result;
use codex_hepta_agentd::native_typed_retrieval_outcome_relation_payload_v3;

pub const NATIVE_RETRIEVAL_OBSERVER_SCHEMA_V2: u16 = 2;

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct NativeRetrievalObserverPayloadV2 {
    pub schema_version: u16,
    pub binding_bytes: Vec<u8>,
    pub expected_predecessor: String,
    pub ledger_binding_digest: String,
    pub native_record_digest: String,
    pub observer_endpoint_digest: String,
    pub output: NativeRunOutput,
}

impl NativeRetrievalObserverPayloadV2 {
    pub fn binding(&self) -> Result<NativeRetrievalTerminalCaptureBindingV2> {
        if self.schema_version != NATIVE_RETRIEVAL_OBSERVER_SCHEMA_V2 {
            return Err("unsupported retrieval Observer payload schema".into());
        }
        let binding = decode_native_retrieval_terminal_capture_payload_v2(&self.binding_bytes)?;
        if binding.learning_ledger_binding_digest.to_string() != self.ledger_binding_digest
            || binding.native_use.physical_record_digest != self.native_record_digest
        {
            return Err("retrieval Observer owner bindings differ".into());
        }
        // Reuse the complete existing physical-output validation. The temporary
        // v1 value is never serialized back into the durable request.
        NativeObserverPayloadV1 {
            schema_version: NATIVE_OBSERVER_SCHEMA_V1,
            binding_bytes: native_terminal_capture_payload_v1(&binding.terminal)?,
            expected_predecessor: self.expected_predecessor.clone(),
            ledger_binding_digest: self.ledger_binding_digest.clone(),
            native_record_digest: self.native_record_digest.clone(),
            observer_endpoint_digest: self.observer_endpoint_digest.clone(),
            output: self.output.clone(),
        }
        .binding()?;
        Ok(binding)
    }
}

pub(in crate::native_app_server) enum VersionedNativeObserverPayload {
    Native(NativeObserverPayloadV1),
    Retrieval(NativeRetrievalObserverPayloadV2),
    TypedRetrieval(NativeTypedRetrievalObserverPayloadV3),
}

impl VersionedNativeObserverPayload {
    pub(in crate::native_app_server) fn decode(json: &str) -> Result<Self> {
        let value: serde_json::Value = serde_json::from_str(json)?;
        match value
            .get("schema_version")
            .and_then(serde_json::Value::as_u64)
        {
            Some(1) => Ok(Self::Native(serde_json::from_str(json)?)),
            Some(2) => Ok(Self::Retrieval(serde_json::from_str(json)?)),
            Some(3) => Ok(Self::TypedRetrieval(serde_json::from_str(json)?)),
            _ => Err("unsupported durable Observer payload schema".into()),
        }
    }

    pub(in crate::native_app_server) fn validate_request(
        &self,
        request: &NativeCaptureRequestV1,
        observer_endpoint: &str,
    ) -> Result<()> {
        let (predecessor, ledger, physical, endpoint, operation) = match self {
            Self::Native(payload) => (
                &payload.expected_predecessor,
                &payload.ledger_binding_digest,
                &payload.native_record_digest,
                &payload.observer_endpoint_digest,
                payload.binding()?.observation.operation_id,
            ),
            Self::TypedRetrieval(payload) => (
                &payload.expected_predecessor,
                &payload.ledger_binding_digest,
                &payload.native_record_digest,
                &payload.observer_endpoint_digest,
                payload.binding()?.terminal.observation.operation_id,
            ),
            Self::Retrieval(payload) => (
                &payload.expected_predecessor,
                &payload.ledger_binding_digest,
                &payload.native_record_digest,
                &payload.observer_endpoint_digest,
                payload.binding()?.terminal.observation.operation_id,
            ),
        };
        if predecessor != &request.expected_predecessor
            || ledger != &request.ledger_binding_digest
            || physical != &request.native_record_digest
            || endpoint != &request.observer_endpoint_digest
            || observer_endpoint != request.observer_endpoint_digest
            || operation.as_str() != request.native_request_id
        {
            return Err("durable Observer request bindings differ".into());
        }
        Ok(())
    }

    pub(in crate::native_app_server) fn relation_payload(
        &self,
        signed: &SignedNativeTerminalOutcomeV1,
    ) -> Result<Vec<u8>> {
        match self {
            Self::Native(payload) => Ok(native_terminal_outcome_relation_payload_v1(
                &payload.binding()?,
                &signed.outcome,
            )?),
            Self::TypedRetrieval(payload) => {
                Ok(native_typed_retrieval_outcome_relation_payload_v3(
                    &payload.binding()?,
                    &signed.outcome,
                )?)
            }
            Self::Retrieval(payload) => Ok(native_retrieval_terminal_outcome_relation_payload_v2(
                &payload.binding()?,
                &signed.outcome,
            )?),
        }
    }
}
