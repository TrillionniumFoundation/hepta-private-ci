//! Typed V3 capture carried inside the unchanged protected Observer transport.
use super::super::NativeObservedTurnV1;
use super::NATIVE_OBSERVER_SCHEMA_V1;
use super::NativeObserverPayloadV1;
use super::Result;
use codex_app_server_protocol::TurnStartParams;
use codex_hepta_agentd::NativeTypedRetrievalCaptureBindingV3;
use codex_hepta_agentd::decode_native_typed_retrieval_capture_payload_v3;
use codex_hepta_agentd::native_terminal_capture_payload_v1;
use codex_hepta_infer_core::durable_control::native::NativeRunOutput;
use codex_hepta_types::Digest32;
use serde::Deserialize;
use serde::Serialize;

pub const NATIVE_TYPED_RETRIEVAL_OBSERVER_SCHEMA_V3: u16 = 3;

/// UTF-8 canonical capture bytes avoid multiplying the existing bounded JSON
/// request by encoding each byte as an integer. The original 64 KiB outer
/// request bound still rejects oversized input; no automatic truncation occurs.
#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct NativeTypedRetrievalObserverPayloadV3 {
    pub schema_version: u16,
    pub binding_payload: String,
    pub expected_predecessor: String,
    pub ledger_binding_digest: String,
    pub native_record_digest: String,
    pub observer_endpoint_digest: String,
    pub output: NativeRunOutput,
}

impl NativeTypedRetrievalObserverPayloadV3 {
    pub fn binding(&self) -> Result<NativeTypedRetrievalCaptureBindingV3> {
        if self.schema_version != NATIVE_TYPED_RETRIEVAL_OBSERVER_SCHEMA_V3 {
            return Err("unsupported typed retrieval Observer schema".into());
        }
        let binding =
            decode_native_typed_retrieval_capture_payload_v3(self.binding_payload.as_bytes())?;
        if binding.learning_ledger_binding_digest.to_string() != self.ledger_binding_digest
            || binding.input.native_use.physical_record_digest != self.native_record_digest
        {
            return Err("typed Observer owner bindings differ".into());
        }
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

    pub(in crate::native_app_server) fn require_observed_context(
        &self,
        observed: &NativeObservedTurnV1,
    ) -> Result<()> {
        let binding = self.binding()?;
        let expected = &binding.input.native_use;
        let params: TurnStartParams = serde_json::from_slice(observed.request_payload())?;
        let additional = serde_json::to_value(&params.additional_context)?;
        let value = additional
            .get("hepta-cognitive-owner")
            .and_then(|item| item.get("value"))
            .and_then(serde_json::Value::as_str)
            .ok_or("observed owner Context missing")?;
        let expected_container =
            serde_json::json!({"hepta-cognitive-owner":{"value":value,"kind":"untrusted"}});
        if additional != expected_container
            || Digest32::of_bytes(observed.request_payload()).to_string()
                != expected.turn_payload_digest
            || observed.binding().payload_digest.to_string() != expected.turn_payload_digest
            || Digest32::of_bytes(value.as_bytes()).to_string() != expected.owner_context_digest
            || Digest32::of_bytes(&serde_json::to_vec(&params.additional_context)?).to_string()
                != expected.additional_context_digest
        {
            return Err("typed capture differs from original observed Context bytes".into());
        }
        Ok(())
    }
}
