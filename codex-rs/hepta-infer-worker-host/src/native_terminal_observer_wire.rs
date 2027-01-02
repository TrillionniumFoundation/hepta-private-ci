//! Bounded, versioned Observer transport values. Decoding authenticates nothing.
//! Original signature bytes, Q32 values, and timestamps are preserved exactly;
//! only the existing learning owner can admit a current append or return history.

use codex_hepta_agentd::NativeTerminalBoundaryV1;
use codex_hepta_agentd::NativeTerminalCaptureBindingV1;
use codex_hepta_agentd::NativeTerminalPhysicalStatusV1;
use codex_hepta_infer_core::durable_control::native::NativeBoundaryStatus;
use codex_hepta_infer_core::durable_control::native::NativeOwnerAuthority;
use codex_hepta_infer_core::durable_control::native::NativeRunOutput;
use codex_hepta_infer_core::durable_control::native::NativeRunStatus;
use codex_hepta_types::Digest32;
use serde::Deserialize;
use serde::Serialize;

use codex_hepta_agentd::NativeTerminalSignedOutcomeWireV1;
use codex_hepta_agentd::decode_native_terminal_capture_payload_v1;

use super::Result;

#[path = "native_retrieval_observer_wire.rs"]
mod retrieval;
pub use retrieval::NATIVE_RETRIEVAL_OBSERVER_SCHEMA_V2;
pub use retrieval::NativeRetrievalObserverPayloadV2;
pub(super) use retrieval::VersionedNativeObserverPayload;

#[path = "native_typed_retrieval_observer_wire.rs"]
mod typed_retrieval;
pub use typed_retrieval::NATIVE_TYPED_RETRIEVAL_OBSERVER_SCHEMA_V3;
pub use typed_retrieval::NativeTypedRetrievalObserverPayloadV3;

pub const NATIVE_OBSERVER_SCHEMA_V1: u16 = 1;

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct NativeObserverPayloadV1 {
    pub schema_version: u16,
    /// Exact canonical capture payload; the independent Observer signs its
    /// relation to the complete Outcome. This is not an opaque owner handle.
    pub binding_bytes: Vec<u8>,
    pub expected_predecessor: String,
    pub ledger_binding_digest: String,
    pub native_record_digest: String,
    pub observer_endpoint_digest: String,
    pub output: NativeRunOutput,
}

impl NativeObserverPayloadV1 {
    pub fn binding(&self) -> Result<NativeTerminalCaptureBindingV1> {
        if self.schema_version != NATIVE_OBSERVER_SCHEMA_V1 {
            return Err("unsupported native Observer payload schema".into());
        }
        for value in [
            &self.expected_predecessor,
            &self.ledger_binding_digest,
            &self.native_record_digest,
            &self.observer_endpoint_digest,
        ] {
            if value.parse::<Digest32>()?.is_zero() {
                return Err("zero native Observer payload binding".into());
            }
        }
        let binding = decode_native_terminal_capture_payload_v1(&self.binding_bytes)?;
        let observed = &binding.observation;
        let physical = match self.output.status {
            NativeRunStatus::Completed => NativeTerminalPhysicalStatusV1::Completed,
            NativeRunStatus::Failed => NativeTerminalPhysicalStatusV1::Failed,
            NativeRunStatus::Interrupted => NativeTerminalPhysicalStatusV1::Interrupted,
            NativeRunStatus::Indeterminate => return Err("nonterminal Observer output".into()),
        };
        let boundary = match self.output.boundary_status {
            NativeBoundaryStatus::Succeeded => NativeTerminalBoundaryV1::Succeeded,
            NativeBoundaryStatus::Failed => NativeTerminalBoundaryV1::Failed,
            NativeBoundaryStatus::Interrupted => NativeTerminalBoundaryV1::Interrupted,
            NativeBoundaryStatus::Cancelled => NativeTerminalBoundaryV1::Cancelled,
            NativeBoundaryStatus::TimedOut => NativeTerminalBoundaryV1::TimedOut,
            NativeBoundaryStatus::Quarantined => NativeTerminalBoundaryV1::Quarantined,
            NativeBoundaryStatus::Indeterminate => NativeTerminalBoundaryV1::Indeterminate,
        };
        let correlation = observed.correlation_digest.to_string();
        if physical != observed.physical_status
            || boundary != observed.boundary
            || self.output.owner_authority != NativeOwnerAuthority::ObservedReady
            || self.output.thread_id != observed.thread_id.as_str()
            || self.output.turn_id != observed.turn_id.as_str()
            || self.output.model != observed.model
            || self.output.model_provider != observed.model_provider
            || self.output.observed_output_tokens != observed.output_tokens
            || Digest32::of_bytes(self.output.output.as_bytes()) != observed.output_digest
            || self.output.codex_terminal_correlation_digest.as_deref()
                != Some(correlation.as_str())
            || !self.output.terminal_observed
        {
            return Err("native Observer output differs from capture binding".into());
        }
        Ok(binding)
    }
}

#[derive(Clone, Copy, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum NativeObserverOperationV1 {
    Submit,
    Query,
}

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct NativeObserverRequestV1 {
    pub schema_version: u16,
    pub operation: NativeObserverOperationV1,
    pub attempt_id: String,
    pub request_digest: String,
    /// Present only for first submission; Query never supplies another task.
    pub request_json: Option<String>,
}

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct NativeObserverResponseV1 {
    pub schema_version: u16,
    pub attempt_id: String,
    pub request_digest: String,
    pub result: NativeObserverResponseStateV1,
}

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(tag = "state", rename_all = "snake_case", deny_unknown_fields)]
pub enum NativeObserverResponseStateV1 {
    /// Includes unknown/not-yet-found. It never authorizes resubmission.
    Pending,
    Refused {
        reason: String,
    },
    Signed {
        signed: Box<NativeTerminalSignedOutcomeWireV1>,
    },
}
