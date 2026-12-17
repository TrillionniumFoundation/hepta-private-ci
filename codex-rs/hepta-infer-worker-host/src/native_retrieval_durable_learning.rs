//! Version adapter for the existing durable capture state machine.
//! Only the retrieval branch requires a borrowed Started/terminal view.

use codex_hepta_agentd::NativeRetrievalTerminalInputV1;
use codex_hepta_agentd::NativeRetrievalTerminalUseV1;
use codex_hepta_agentd::NativeTerminalObservationV1;
use codex_hepta_agentd::PreparedNativeRetrievalTerminalCaptureV2;
use codex_hepta_agentd::PreparedNativeTerminalCaptureV1;
use codex_hepta_agentd::SharedTerminalRuntimeReplyV1 as Reply;
use codex_hepta_agentd::SharedTerminalRuntimeRequestV1 as Request;
use codex_hepta_agentd::SignedNativeTerminalOutcomeV1;
use codex_hepta_agentd::native_retrieval_terminal_capture_payload_v2;
use codex_hepta_agentd::native_terminal_capture_payload_v1;
use codex_hepta_infer_core::durable_control::DurableInferenceControl;
use codex_hepta_infer_core::durable_control::capture::NativeCaptureRequestV1;
use codex_hepta_infer_core::durable_control::capture::native_capture_record_digest_v1;
use codex_hepta_infer_core::durable_control::capture::native_capture_request_v1;
use codex_hepta_types::Digest32;

use super::super::observer_wire::NATIVE_OBSERVER_SCHEMA_V1;
use super::super::observer_wire::NATIVE_RETRIEVAL_OBSERVER_SCHEMA_V2;
use super::super::observer_wire::NativeObserverPayloadV1;
use super::super::observer_wire::NativeRetrievalObserverPayloadV2;
use super::AppServerModelDriver;
use super::NativeDurableTerminalLearningV1;
use super::NativeRunOutput;
use super::Result;

#[derive(Clone, Copy)]
pub(super) enum CaptureProfile {
    Ordinary,
    Retrieval,
}

pub(super) enum PreparedCapture {
    Ordinary(Box<PreparedNativeTerminalCaptureV1>),
    Retrieval(Box<PreparedNativeRetrievalTerminalCaptureV2>),
}

impl AppServerModelDriver {
    pub(super) async fn prepare_durable_capture(
        &self,
        control: &DurableInferenceControl,
        request_id: &str,
        observation: NativeTerminalObservationV1,
        learning: &NativeDurableTerminalLearningV1,
        profile: CaptureProfile,
    ) -> Result<PreparedCapture> {
        let request = match profile {
            CaptureProfile::Ordinary => Request::PrepareNativeTerminal {
                policy_id: learning.policy_id.clone(),
                observation: Box::new(observation),
                decision: Box::new(learning.decision.clone()),
            },
            CaptureProfile::Retrieval => {
                let record = control
                    .native_record(request_id)
                    .ok_or("missing native record")?;
                let physical = native_capture_record_digest_v1(record)?;
                let selector_digest =
                    control.native_retrieval_selector_binding_digest(request_id)?;
                let relation = self
                    .current_retrieval_relation_v1(control, request_id, physical, selector_digest)
                    .await?;
                let native = relation.native();
                let terminal = native.terminal();
                let record = terminal.record();
                let dispatch = record.dispatch.as_ref().ok_or("missing native dispatch")?;
                let retrieval = NativeRetrievalTerminalInputV1 {
                    selector: relation.ledger_observation().selector.clone(),
                    native_use: NativeRetrievalTerminalUseV1 {
                        native_request_id: record.request.request_id.clone(),
                        physical_record_digest: terminal.physical_record_digest().to_string(),
                        selector_binding_digest: native.binding_digest().to_string(),
                        native_request_digest: native.native_request_digest().to_string(),
                        native_dispatch_digest: native.native_dispatch_digest().to_string(),
                        owner_context_digest: terminal.owner_context_digest().to_string(),
                        additional_context_digest: dispatch.context_digest.clone(),
                        dispatch_revision: native.dispatch_revision(),
                        started_revision: terminal.started_revision(),
                        terminal_revision: record.revision,
                    },
                };
                retrieval.validate(&observation)?;
                Request::PrepareNativeRetrievalTerminal {
                    policy_id: learning.policy_id.clone(),
                    observation: Box::new(observation),
                    decision: Box::new(learning.decision.clone()),
                    retrieval: Box::new(retrieval),
                }
            }
        };
        match (profile, learning.runtime.call(request).await?) {
            (CaptureProfile::Ordinary, Reply::NativeTerminalPrepared(prepared)) => {
                Ok(PreparedCapture::Ordinary(prepared))
            }
            (CaptureProfile::Retrieval, Reply::NativeRetrievalTerminalPrepared(prepared)) => {
                Ok(PreparedCapture::Retrieval(prepared))
            }
            (CaptureProfile::Ordinary, _) => Err("unexpected capture preparation reply".into()),
            (CaptureProfile::Retrieval, _) => {
                Err("unexpected retrieval capture preparation reply".into())
            }
        }
    }
}

impl PreparedCapture {
    pub(super) fn journal_request(
        &self,
        control: &DurableInferenceControl,
        request_id: &str,
        output: &NativeRunOutput,
        learning: &NativeDurableTerminalLearningV1,
    ) -> Result<NativeCaptureRequestV1> {
        self.require_current_native(control, request_id)?;
        let native = control
            .native_record(request_id)
            .ok_or("missing physical record")?;
        let endpoint = learning.observer.endpoint_digest();
        let physical = native_capture_record_digest_v1(native)?.to_string();
        let (ledger, predecessor, json) = match self {
            Self::Ordinary(prepared) => {
                let payload = NativeObserverPayloadV1 {
                    schema_version: NATIVE_OBSERVER_SCHEMA_V1,
                    binding_bytes: native_terminal_capture_payload_v1(prepared.binding())?,
                    expected_predecessor: prepared.expected_predecessor().to_string(),
                    ledger_binding_digest: prepared.ledger_binding_digest().to_string(),
                    native_record_digest: physical,
                    observer_endpoint_digest: endpoint.to_string(),
                    output: output.clone(),
                };
                payload.binding()?;
                (
                    prepared.ledger_binding_digest(),
                    prepared.expected_predecessor(),
                    serde_json::to_string(&payload)?,
                )
            }
            Self::Retrieval(prepared) => {
                let payload = NativeRetrievalObserverPayloadV2 {
                    schema_version: NATIVE_RETRIEVAL_OBSERVER_SCHEMA_V2,
                    binding_bytes: native_retrieval_terminal_capture_payload_v2(
                        prepared.binding(),
                    )?,
                    expected_predecessor: prepared.expected_predecessor().to_string(),
                    ledger_binding_digest: prepared.ledger_binding_digest().to_string(),
                    native_record_digest: physical,
                    observer_endpoint_digest: endpoint.to_string(),
                    output: output.clone(),
                };
                payload.binding()?;
                (
                    prepared.ledger_binding_digest(),
                    prepared.expected_predecessor(),
                    serde_json::to_string(&payload)?,
                )
            }
        };
        Ok(native_capture_request_v1(
            native,
            ledger,
            endpoint,
            predecessor,
            json,
        )?)
    }

    pub(super) fn require_current_native(
        &self,
        control: &DurableInferenceControl,
        request_id: &str,
    ) -> Result<()> {
        let Self::Retrieval(prepared) = self else {
            return Ok(());
        };
        let binding = prepared.binding();
        let expected = &binding.native_use;
        if expected.native_request_id != request_id {
            return Err("retrieval capture native request changed".into());
        }
        let native = control.current_native_retrieval_assignment_terminal(
            request_id,
            expected.physical_record_digest.parse::<Digest32>()?,
            expected.selector_binding_digest.parse::<Digest32>()?,
        )?;
        let terminal = native.terminal();
        let dispatch = terminal
            .record()
            .dispatch
            .as_ref()
            .ok_or("missing native dispatch")?;
        if native.dispatch_revision() != expected.dispatch_revision
            || native.native_request_digest() != expected.native_request_digest
            || native.native_dispatch_digest() != expected.native_dispatch_digest
            || terminal.started_revision() != expected.started_revision
            || terminal.record().revision != expected.terminal_revision
            || terminal.owner_context_digest().to_string() != expected.owner_context_digest
            || dispatch.context_digest != expected.additional_context_digest
            || serde_json::to_value(native.selector())?
                != serde_json::to_value(&binding.retrieval.selector)?
        {
            return Err("retrieval capture native owner view changed".into());
        }
        Ok(())
    }

    pub(super) fn commit_request(self, signed: SignedNativeTerminalOutcomeV1) -> Request {
        match self {
            Self::Ordinary(prepared) => Request::CommitNativeTerminal {
                prepared,
                signed: Box::new(signed),
            },
            Self::Retrieval(prepared) => Request::CommitNativeRetrievalTerminal {
                prepared,
                signed: Box::new(signed),
            },
        }
    }
}
