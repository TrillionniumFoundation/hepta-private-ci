//! Read-only join of a live intelligence ACK to its settled physical turn.
//! No public constructor, wire hydration, selection grant or current authority.
use std::sync::Arc;

use codex_hepta_agentd::AgentRunPhase;
use codex_hepta_agentd::AgentRunReceipt;
use codex_hepta_codex_adapter::CodexOperationIntent;
use codex_hepta_codex_adapter::request_digest;
use codex_hepta_infer_core::durable_control::native::NativeDispatch;
use codex_hepta_infer_core::durable_control::native::NativeRequest;
use codex_hepta_infer_core::durable_control::native::NativeReservationState;
use codex_hepta_infer_core::durable_control::native::NativeRunRecord;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use serde::Serialize;

use super::super::IntelligenceHandoffFence;
use super::super::NativeIntelligenceRunBinding;
use super::super::NativeWorkerConfig;
use super::super::Result;
use super::BoundedPayload;

const MAX_SOURCE_BYTES: usize = 8192;

/// Process-local evidence for a later, separately authorized host read.
/// Fleet generation in the ACK is distinct from NativeRequest worker generation.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct NativeObservedIntelligenceSourceV1 {
    payload: Arc<[u8]>,
    observed_turn_digest: Digest32,
    settled_revision: u64,
    digest: Digest32,
}

impl NativeObservedIntelligenceSourceV1 {
    /// Bounded serialized original request, durable dispatch and actual ACK.
    /// It contains no reconstructed objective, consent or successor RunStart.
    pub fn payload(&self) -> &[u8] {
        &self.payload
    }
    pub fn observed_turn_digest(&self) -> Digest32 {
        self.observed_turn_digest
    }
    pub fn settled_revision(&self) -> u64 {
        self.settled_revision
    }
    pub fn digest(&self) -> Digest32 {
        self.digest
    }
    pub fn authority(&self) -> AuthorityPosture {
        AuthorityPosture::DENY_ALL
    }
}

#[derive(Serialize)]
struct SourcePayload<'a> {
    schema: &'static str,
    native_request: &'a NativeRequest,
    native_dispatch_revision: u64,
    native_dispatch: &'a NativeDispatch,
    intelligence_run_id: &'a str,
    expected_run_revision: u64,
    context_digest: &'a str,
    envelope_digest: &'a str,
    dispatch_ack: &'a AgentRunReceipt,
}

/// Exists only after this live owner's original non-idempotent dispatch ACK.
/// Failed or unknown ACK paths return before this constructor is called.
pub(in crate::native_app_server) struct PendingIntelligenceSource {
    request: NativeRequest,
    dispatch: NativeDispatch,
    dispatch_revision: u64,
    pub(super) payload: Vec<u8>,
    pub(super) intelligence_run_id: String,
}

impl PendingIntelligenceSource {
    pub(in crate::native_app_server) fn after_dispatch_ack(
        record: &NativeRunRecord,
        binding: &NativeIntelligenceRunBinding,
        handoff: IntelligenceHandoffFence,
        ack: &AgentRunReceipt,
    ) -> Result<Self> {
        let dispatch = record
            .dispatch
            .as_ref()
            .ok_or("source requires durable dispatch")?;
        if record.state != NativeReservationState::Dispatching
            || record.observation.is_some()
            || record.turn_id.is_some()
            || record.cancel_requested
            || record.pre_dispatch_stop.is_some()
            || record.dispatch_rejection.is_some()
            || dispatch.codex_source_admission_digest.as_deref()
                != Some(record.request.payload_digest.as_str())
            || handoff.revision != binding.expected_revision
            || ack.run_id != binding.run_id
            || ack.revision <= binding.expected_revision
            || ack.generation != handoff.generation
            || ack.phase != AgentRunPhase::Dispatched
            || ack.idempotent
            || ack.terminal_observed
            || ack.cancel_reason.is_some()
            || ack.cancel_ack_deadline_ms.is_some()
            || ack.context_digest.as_deref() != Some(binding.context_digest.as_str())
            || ack.compilation_receipt_digest.as_deref() != Some(binding.envelope_digest.as_str())
        {
            return Err("native intelligence source dispatch/ACK mismatch".into());
        }
        let mut encoded = BoundedPayload {
            bytes: Vec::new(),
            maximum: MAX_SOURCE_BYTES,
            exceeded: false,
        };
        serde_json::to_writer(
            &mut encoded,
            &SourcePayload {
                schema: "hepta.native.intelligence-source.v1",
                native_request: &record.request,
                native_dispatch_revision: record.revision,
                native_dispatch: dispatch,
                intelligence_run_id: &binding.run_id,
                expected_run_revision: binding.expected_revision,
                context_digest: &binding.context_digest,
                envelope_digest: &binding.envelope_digest,
                dispatch_ack: ack,
            },
        )?;
        Ok(Self {
            request: record.request.clone(),
            dispatch: dispatch.clone(),
            dispatch_revision: record.revision,
            payload: encoded.bytes,
            intelligence_run_id: binding.run_id.clone(),
        })
    }

    pub(super) fn finish(
        self,
        record: &NativeRunRecord,
        config: &NativeWorkerConfig,
        intent: &CodexOperationIntent,
        observed_turn_digest: Digest32,
    ) -> Result<NativeObservedIntelligenceSourceV1> {
        let output = record
            .observation
            .as_ref()
            .ok_or("source requires durable settlement")?;
        let app = intent
            .app_server_binding
            .as_ref()
            .ok_or("source requires App Server binding")?;
        if record.state != NativeReservationState::Released
            || record.revision <= self.dispatch_revision
            || record.request != self.request
            || record.dispatch.as_ref() != Some(&self.dispatch)
            || record.cancel_requested
            || record.pre_dispatch_stop.is_some()
            || record.dispatch_rejection.is_some()
            || !output.succeeded()
            || record.turn_id.as_deref() != Some(output.turn_id.as_str())
            || self.request.principal_id != config.agent_id.as_str()
            || self.request.worker_generation != config.generation
            || self.request.model != config.model
            || app.client_user_message_id.as_str() != self.request.request_id
            || app.source_admission_digest.to_string() != self.request.payload_digest
            || self.dispatch.codex_payload_digest != Some(intent.payload_digest.to_string())
            || self.dispatch.codex_request_digest != Some(request_digest(intent).to_string())
        {
            return Err("native intelligence source settlement association mismatch".into());
        }
        let digest = Digest32::of_parts(&[
            b"hepta.native.observed-intelligence-source.v1",
            observed_turn_digest.as_array(),
            &record.revision.to_be_bytes(),
            Digest32::of_bytes(&self.payload).as_array(),
        ]);
        Ok(NativeObservedIntelligenceSourceV1 {
            payload: Arc::from(self.payload.into_boxed_slice()),
            observed_turn_digest,
            settled_revision: record.revision,
            digest,
        })
    }
}
