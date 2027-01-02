//! Version adapter for the existing durable capture state machine.
//! Only the retrieval branch requires a borrowed Started/terminal view.

use codex_hepta_agentd::HistoricalAppendReceiptV1;
use codex_hepta_agentd::HistoricalAppendStateV1;
use codex_hepta_agentd::NativeRetrievalTerminalCaptureBindingV2;
use codex_hepta_agentd::NativeRetrievalTerminalInputV1;
use codex_hepta_agentd::NativeRetrievalTerminalUseV1;
use codex_hepta_agentd::NativeTerminalObservationV1;
use codex_hepta_agentd::PreparedNativeRetrievalTerminalCaptureV2;
use codex_hepta_agentd::PreparedNativeTerminalCaptureV1;
use codex_hepta_agentd::PreparedNativeTypedRetrievalCaptureV3;
use codex_hepta_agentd::SharedRetrievalOutcomeRelationV1;
use codex_hepta_agentd::SharedTerminalRuntimeReplyV1 as Reply;
use codex_hepta_agentd::SharedTerminalRuntimeRequestV1 as Request;
use codex_hepta_agentd::SignedNativeTerminalOutcomeV1;
use codex_hepta_agentd::native_retrieval_terminal_capture_payload_v2;
use codex_hepta_agentd::native_terminal_capture_payload_v1;
use codex_hepta_agentd::native_typed_retrieval_capture_payload_v3;
use codex_hepta_infer_core::durable_control::DurableInferenceControl;
use codex_hepta_infer_core::durable_control::capture::NativeCaptureRequestV1;
use codex_hepta_infer_core::durable_control::capture::native_capture_record_digest_v1;
use codex_hepta_infer_core::durable_control::capture::native_capture_request_v1;
use codex_hepta_types::Digest32;
use tokio::time::Instant;
use tokio::time::timeout_at;
use tokio_util::sync::CancellationToken;

use super::super::observer_wire::NATIVE_OBSERVER_SCHEMA_V1;
use super::super::observer_wire::NATIVE_RETRIEVAL_OBSERVER_SCHEMA_V2;
use super::super::observer_wire::NATIVE_TYPED_RETRIEVAL_OBSERVER_SCHEMA_V3;
use super::super::observer_wire::NativeObserverPayloadV1;
use super::super::observer_wire::NativeRetrievalObserverPayloadV2;
use super::super::observer_wire::NativeTypedRetrievalObserverPayloadV3;
use super::super::observer_wire::VersionedNativeObserverPayload;
use super::AppServerModelDriver;
use super::NativeDurableTerminalLearningV1;
use super::NativeRunOutput;
use super::Result;
use super::signed_response;

#[derive(Clone, Copy)]
pub(super) enum CaptureProfile {
    Ordinary,
    Retrieval,
}

pub(super) enum PreparedCapture {
    Ordinary(Box<PreparedNativeTerminalCaptureV1>),
    Retrieval(Box<PreparedNativeRetrievalTerminalCaptureV2>),
    TypedRetrieval(Box<PreparedNativeTypedRetrievalCaptureV3>),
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
        match (profile, learning.recovery.runtime.call(request).await?) {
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
        let endpoint = learning.recovery.observer.endpoint_digest();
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
            Self::TypedRetrieval(prepared) => {
                let payload = NativeTypedRetrievalObserverPayloadV3 {
                    schema_version: NATIVE_TYPED_RETRIEVAL_OBSERVER_SCHEMA_V3,
                    binding_payload: String::from_utf8(native_typed_retrieval_capture_payload_v3(
                        prepared.binding(),
                    )?)?,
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
        match self {
            Self::Ordinary(_) => Ok(()),
            Self::Retrieval(prepared) => {
                require_current_retrieval_binding(control, request_id, prepared.binding())
            }
            Self::TypedRetrieval(prepared) => {
                super::typed_retrieval::require_current_typed_binding(
                    control,
                    request_id,
                    prepared.binding(),
                )
            }
        }
    }

    pub(super) fn commit_request(self, signed: SignedNativeTerminalOutcomeV1) -> Request {
        match self {
            Self::Ordinary(prepared) => Request::CommitNativeTerminal {
                prepared,
                signed: Box::new(signed),
            },
            Self::TypedRetrieval(prepared) => Request::CommitNativeTypedRetrievalTerminal {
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

fn require_current_retrieval_binding(
    control: &DurableInferenceControl,
    request_id: &str,
    binding: &NativeRetrievalTerminalCaptureBindingV2,
) -> Result<()> {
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

impl NativeDurableTerminalLearningV1 {
    /// Read the exact retained v2 relation after the original learning owner
    /// confirms its witness-acknowledged Outcome. This never submits to the
    /// Observer, retries an append, or invokes the physical provider.
    ///
    /// The returned relation remains historical signed input. FreezeRetrieval
    /// must independently re-admit both Ledger owners and all signatures; the
    /// receipt does not grant current Memory use, training or publication.
    pub async fn retained_retrieval_outcome_relation(
        &self,
        control: &DurableInferenceControl,
        request_id: &str,
        cancellation: &CancellationToken,
    ) -> Result<(SharedRetrievalOutcomeRelationV1, HistoricalAppendReceiptV1)> {
        let record = control
            .native_capture_record(request_id)?
            .ok_or("missing retained native capture")?
            .clone();
        let VersionedNativeObserverPayload::Retrieval(payload) =
            VersionedNativeObserverPayload::decode(&record.request.request_json)?
        else {
            return Err("retained capture is not a retrieval v2 relation".into());
        };
        let binding = payload.binding()?;
        if binding.terminal.source_policy_id.to_string() != self.policy_id.as_str()
            || binding.terminal.observation.run_id != self.decision.decision.episode_id
            || binding.terminal.decision_record_id != self.decision.decision.record_id
            || binding.terminal.decision_support_digest != self.decision.decision.support_digest
            || binding.terminal.decision_snapshot_digest
                != self.decision.decision.run_snapshot_digest
        {
            return Err("retained retrieval source policy or original Decision differs".into());
        }
        require_current_retrieval_binding(control, request_id, &binding)?;
        let signed = signed_response(&record, &self.recovery.observer)?;
        let predecessor = record.request.expected_predecessor.parse::<Digest32>()?;
        let deadline = Instant::now() + self.recovery.timeout;
        // The complete configured Decision (including its original evidence and
        // predecessor) is compared by its sole owner. Matching only an episode
        // or the three local binding fields cannot establish that identity.
        let decision = self.recovery.runtime.call(Request::HistoricalDecision {
            predecessor: self.decision.predecessor,
            decision: Box::new(self.decision.decision.clone()),
            evidence: Box::new(self.decision.evidence.clone()),
        });
        let decision = tokio::select! {
            biased;
            _ = cancellation.cancelled() => return Err("retained retrieval Decision query cancelled".into()),
            result = timeout_at(deadline, decision) =>
                result.map_err(|_| "retained retrieval Decision query timed out")??,
        };
        let Reply::HistoricalAppend(Some(decision)) = decision else {
            return Err("no exact original retrieval Decision receipt observed".into());
        };
        if decision.state != HistoricalAppendStateV1::WitnessAcknowledged
            || decision.ledger_binding_digest != binding.learning_ledger_binding_digest
            || decision.append.event_digest != binding.terminal.decision_event_digest
        {
            return Err("retained retrieval original Decision identity differs".into());
        }
        let history = self.recovery.runtime.call(Request::HistoricalOutcome {
            predecessor,
            outcome: Box::new(signed.outcome.clone()),
            evidence: Box::new(signed.outcome_evidence.clone()),
        });
        let reply = tokio::select! {
            biased;
            _ = cancellation.cancelled() => return Err("retained retrieval history query cancelled".into()),
            result = timeout_at(deadline, history) =>
                result.map_err(|_| "retained retrieval history query timed out")??,
        };
        let Reply::HistoricalAppend(Some(receipt)) = reply else {
            return Err("no exact original retrieval Outcome receipt observed".into());
        };
        if receipt.state != HistoricalAppendStateV1::WitnessAcknowledged
            || receipt.ledger_binding_digest != binding.learning_ledger_binding_digest
        {
            return Err(
                "retained retrieval Outcome lacks its original witness acknowledgement".into(),
            );
        }
        let relation =
            SharedRetrievalOutcomeRelationV1::new(payload.binding_bytes, predecessor, signed)?;
        Ok((relation, *receipt))
    }
}
