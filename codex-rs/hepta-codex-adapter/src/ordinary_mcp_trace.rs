//! Explicit ordinary-client observation. This wrapper neither owns a client nor
//! consumes its event stream, changes permissions, or publishes native records.

use std::future::Future;
use std::io::Write;
use std::sync::Arc;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::Ordering;
use std::time::Duration;
use std::time::Instant;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

use codex_app_server_client::AppServerEvent;
use codex_app_server_client::RemoteAppServerClient;
use codex_app_server_client::RemoteAppServerObservedEvent;
use codex_app_server_client::RemoteAppServerObservedResponse;
use codex_app_server_protocol::ClientRequest;
use codex_app_server_protocol::RequestId;
use codex_app_server_protocol::ServerNotification;
use codex_app_server_protocol::ThreadItem;
use codex_app_server_protocol::ThreadStartResponse;
use codex_app_server_protocol::TurnStartParams;
use codex_app_server_protocol::TurnStartResponse;
use codex_app_server_protocol::TurnStatus;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use serde_json::json;

use crate::CodexOperationIntent;
use crate::TURN_START_METHOD_ID;
use crate::TURN_START_RPC_METHOD;
use crate::TerminalOutcome;
use crate::observed_mcp_pairing::BoundedCaptureBytes;
use crate::observed_mcp_pairing::CaptureResult;
use crate::observed_mcp_pairing::MAX_CALL_METADATA;
use crate::observed_mcp_pairing::MAX_CALLS;
use crate::observed_mcp_pairing::MAX_CAPTURE_BYTES;
use crate::observed_mcp_pairing::ObservedMcpCaptureErrorV1 as CaptureError;
use crate::observed_mcp_pairing::ObservedMcpPairingV1;
use crate::observed_mcp_pairing::PAIRING_METADATA_BASE;
use crate::request_digest;
use crate::validate_product_transport_binding;

const HEADER_RESERVE: usize = 4096;

#[path = "ordinary_mcp_history.rs"]
mod history;
pub use history::McpPrefixErrorV1;
pub use history::McpPrefixPurposeV1;
pub use history::ObservedMcpPrefixV1;
pub use history::OrdinaryMcpHistoryCaptureV1;
pub use history::OrdinaryObservedMcpHistoryV1;

/// Explicit local limits, not a consent or admission certificate. There is no
/// default-enabled scope. The original request and selected capture have separate
/// encoded-byte budgets. Capture reserves include pairing/dedup metadata and the
/// complete final JSON envelope. These logical charges exclude upstream parsing,
/// allocator overhead, temporary bounded encodings and caller-held copies.
#[derive(Clone, Copy, Debug)]
pub struct OrdinaryMcpTraceScopeV1 {
    pub maximum_request_bytes: usize,
    pub maximum_calls: usize,
    pub maximum_capture_bytes: usize,
    pub maximum_duration: Duration,
}

/// A monotonic local revocation signal. Revocation prevents later observation
/// export; it does not cancel the underlying turn or recall copies already made.
#[derive(Clone, Default)]
pub struct OrdinaryMcpTraceRevocationV1(Arc<AtomicBool>);

impl OrdinaryMcpTraceRevocationV1 {
    pub fn revoke(&self) {
        self.0.store(true, Ordering::Release);
    }
}

#[derive(Clone, Copy, Eq, PartialEq)]
enum Phase {
    Prepared,
    DispatchStarted,
    Observing,
    SourceEnded,
    Refused,
}

/// Single-use capture for an existing ordinary App Server client. Construction
/// checks an observed thread/start response and owns the exact request later sent.
/// Source admission/generation are still caller declarations, never owner grants.
/// The initial request reference is not the evolving state before each tool call.
pub struct OrdinaryMcpTraceCaptureV1 {
    scope: OrdinaryMcpTraceScopeV1,
    intent: CodexOperationIntent,
    request_id: RequestId,
    params: Option<TurnStartParams>,
    pairing: Option<ObservedMcpPairingV1>,
    turn_id: Option<StableId>,
    terminal: Option<TerminalOutcome>,
    revocation: OrdinaryMcpTraceRevocationV1,
    started: Instant,
    phase: Phase,
    refusal: Option<CaptureError>,
}

impl OrdinaryMcpTraceCaptureV1 {
    /// Retain observer-callback prefixes without replacing the existing stream.
    /// This opt-in transition must precede the original single-use dispatch.
    pub fn with_callback_history(self) -> CaptureResult<OrdinaryMcpHistoryCaptureV1> {
        OrdinaryMcpHistoryCaptureV1::new(self)
    }

    pub fn freeze(
        scope: OrdinaryMcpTraceScopeV1,
        intent: CodexOperationIntent,
        thread: &RemoteAppServerObservedResponse<ThreadStartResponse>,
        params: TurnStartParams,
        request_id: RequestId,
        revocation: OrdinaryMcpTraceRevocationV1,
    ) -> CaptureResult<Self> {
        let started = Instant::now();
        if !(1..=MAX_CAPTURE_BYTES).contains(&scope.maximum_request_bytes)
            || !(1..=MAX_CALLS).contains(&scope.maximum_calls)
            || !(1..=MAX_CAPTURE_BYTES).contains(&scope.maximum_capture_bytes)
            || scope.maximum_duration.is_zero()
            || scope.maximum_duration > Duration::from_secs(60)
        {
            return Err(CaptureError::InvalidScope);
        }
        validate_product_transport_binding(
            &intent,
            thread.connection_id(),
            thread.server_version(),
            thread.codex_home(),
        )?;
        let binding = intent
            .app_server_binding
            .as_ref()
            .ok_or(CaptureError::InvalidBinding("source"))?;
        if thread.method() != "thread/start"
            || intent.method_id.as_str() != TURN_START_METHOD_ID
            || thread.response().thread.id != intent.thread_id.as_str()
            || thread.response().thread.session_id != binding.session_id.as_str()
            || params.thread_id != intent.thread_id.as_str()
            || params.client_user_message_id.as_deref()
                != Some(binding.client_user_message_id.as_str())
        {
            return Err(CaptureError::InvalidBinding("thread/request"));
        }
        if let RequestId::String(value) = &request_id {
            StableId::new(value.clone()).map_err(|_| CaptureError::InvalidBinding("request ID"))?;
        }
        let input = BoundedCaptureBytes::encode(&params.input, scope.maximum_request_bytes)?;
        if Digest32::of_bytes(&input) != binding.user_input_digest {
            return Err(CaptureError::InvalidBinding("user input"));
        }
        let payload = BoundedCaptureBytes::encode(&params, scope.maximum_request_bytes)?;
        let reserved =
            HEADER_RESERVE + PAIRING_METADATA_BASE + scope.maximum_calls * MAX_CALL_METADATA;
        let payload_budget = scope
            .maximum_capture_bytes
            .checked_sub(reserved)
            .filter(|value| *value > 0)
            .ok_or(CaptureError::BudgetExceeded)?;
        let pairing = ObservedMcpPairingV1::freeze_request(
            scope.maximum_calls,
            payload_budget,
            &intent,
            &payload,
        )?;
        let capture = Self {
            scope,
            intent,
            request_id,
            params: Some(params),
            pairing: Some(pairing),
            turn_id: None,
            terminal: None,
            revocation,
            started,
            phase: Phase::Prepared,
            refusal: None,
        };
        capture.check_live()?;
        Ok(capture)
    }

    /// The irreversible DispatchStarted transition occurs synchronously, before
    /// this method returns its future. Dropping even an unpolled future consumes
    /// the request and prevents another send. No retry or reconnect occurs here.
    /// The caller retains its original identity, approvals, permissions and event
    /// receiver. Revocation is checked at entry and after the existing RPC await.
    pub fn dispatch<'a>(
        &'a mut self,
        client: &'a RemoteAppServerClient,
    ) -> impl Future<Output = CaptureResult<RemoteAppServerObservedResponse<TurnStartResponse>>> + 'a
    {
        let prepared = (|| {
            self.check_live()?;
            if self.phase != Phase::Prepared {
                return Err(self
                    .refusal
                    .clone()
                    .unwrap_or(CaptureError::DispatchAlreadyStarted));
            }
            validate_product_transport_binding(
                &self.intent,
                client.connection_id(),
                client.server_version(),
                client.codex_home(),
            )?;
            let params = self
                .params
                .take()
                .ok_or(CaptureError::DispatchAlreadyStarted)?;
            self.phase = Phase::DispatchStarted;
            Ok(ClientRequest::TurnStart {
                request_id: self.request_id.clone(),
                params,
            })
        })();
        if let Err(error) = &prepared {
            self.refuse(error.clone());
        }
        async move {
            let request = prepared?;
            // Recompute at first poll, not at future creation: both the local
            // monotonic budget and the absolute intent deadline keep expiring.
            let remaining = self.check_live().and_then(|()| now_ms()).and_then(|now| {
                let remaining = self
                    .scope
                    .maximum_duration
                    .saturating_sub(self.started.elapsed())
                    .min(Duration::from_millis(
                        self.intent.deadline_ms.saturating_sub(now),
                    ));
                if remaining.is_zero() {
                    Err(CaptureError::Expired)
                } else {
                    Ok(remaining)
                }
            });
            let remaining = match remaining {
                Ok(remaining) => remaining,
                Err(error) => {
                    self.refuse(error.clone());
                    return Err(error);
                }
            };
            let received = tokio::time::timeout(
                remaining,
                client.request_typed_observed_response::<TurnStartResponse>(request),
            )
            .await;
            let observed = match received {
                Ok(Ok(value)) => value,
                Ok(Err(_)) => {
                    self.refuse(CaptureError::DispatchResultUnknown);
                    return Err(CaptureError::DispatchResultUnknown);
                }
                Err(_) => {
                    self.refuse(CaptureError::Expired);
                    return Err(CaptureError::Expired);
                }
            };
            let checked = (|| {
                self.check_live()?;
                validate_product_transport_binding(
                    &self.intent,
                    observed.connection_id(),
                    observed.server_version(),
                    observed.codex_home(),
                )?;
                if observed.method() != TURN_START_RPC_METHOD
                    || observed.request_id() != &self.request_id
                {
                    return Err(CaptureError::InvalidBinding("turn response"));
                }
                StableId::new(observed.response().turn.id.clone())
                    .map_err(|_| CaptureError::InvalidBinding("turn ID"))
            })();
            match checked {
                Ok(turn_id) => {
                    self.turn_id = Some(turn_id);
                    self.phase = Phase::Observing;
                    Ok(observed)
                }
                Err(error) => {
                    self.refuse(error.clone());
                    Err(error)
                }
            }
        }
    }

    /// Call from the existing single event loop. No event receiver is installed
    /// and server requests are never answered by this observer. Matching source
    /// contradictions reject capture; unrelated turns on the same source ignore.
    pub fn observe(&mut self, event: &RemoteAppServerObservedEvent) -> CaptureResult<()> {
        let result = self.observe_checked(event);
        if let Err(error) = &result {
            self.refuse(error.clone());
        }
        result
    }

    fn observe_checked(&mut self, event: &RemoteAppServerObservedEvent) -> CaptureResult<()> {
        self.check_live()?;
        if !matches!(self.phase, Phase::Observing | Phase::SourceEnded) {
            return Err(self
                .refusal
                .clone()
                .unwrap_or(CaptureError::DispatchResultUnknown));
        }
        validate_product_transport_binding(
            &self.intent,
            event.connection_id(),
            event.server_version(),
            event.codex_home(),
        )?;
        let turn_id = self
            .turn_id
            .as_ref()
            .ok_or(CaptureError::DispatchResultUnknown)?;
        let notification = match event.event() {
            AppServerEvent::Lagged { .. } | AppServerEvent::Disconnected { .. } => {
                return Err(CaptureError::StreamLost);
            }
            AppServerEvent::ServerRequest(_) => return Ok(()),
            AppServerEvent::ServerNotification(value) => value,
        };
        if let ServerNotification::TurnCompleted(value) = notification.as_ref() {
            if value.turn.id == turn_id.as_str()
                && value.thread_id != self.intent.thread_id.as_str()
            {
                return Err(CaptureError::InvalidBinding("terminal turn/thread"));
            }
            if value.thread_id != self.intent.thread_id.as_str()
                || value.turn.id != turn_id.as_str()
            {
                return Ok(());
            }
            let terminal = match value.turn.status {
                TurnStatus::Completed => TerminalOutcome::Completed,
                TurnStatus::Failed => TerminalOutcome::Failed,
                TurnStatus::Interrupted => TerminalOutcome::Interrupted,
                TurnStatus::InProgress => {
                    return Err(CaptureError::InvalidSequence("nonterminal source end"));
                }
            };
            if self.terminal.is_some_and(|old| old != terminal) {
                return Err(CaptureError::InvalidSequence("changed source end"));
            }
            if !self
                .pairing
                .as_ref()
                .is_some_and(ObservedMcpPairingV1::is_complete)
            {
                return Err(CaptureError::Incomplete);
            }
            self.terminal = Some(terminal);
            self.phase = Phase::SourceEnded;
            return Ok(());
        }
        let selected = match notification.as_ref() {
            ServerNotification::ItemStarted(value) => {
                Some((&value.thread_id, &value.turn_id, &value.item))
            }
            ServerNotification::ItemCompleted(value) => {
                Some((&value.thread_id, &value.turn_id, &value.item))
            }
            _ => None,
        };
        if self.phase == Phase::SourceEnded
            && selected.is_some_and(|(thread, turn, item)| {
                thread == self.intent.thread_id.as_str()
                    && turn == turn_id.as_str()
                    && matches!(item, ThreadItem::McpToolCall { .. })
            })
        {
            return Err(CaptureError::InvalidSequence("MCP event after source end"));
        }
        self.pairing
            .as_mut()
            .ok_or(CaptureError::Incomplete)?
            .observe(&self.intent, turn_id, event)
    }

    pub fn cancel(&mut self) {
        self.refuse(CaptureError::Cancelled);
    }
    pub fn revoke(&mut self) {
        self.revocation.revoke();
        self.refuse(CaptureError::Revoked);
    }
    /// The original receiver ended without an event. A later terminal cannot
    /// repair this gap; the observer never opens a replacement stream.
    pub fn observation_gap(&mut self) {
        self.refuse(CaptureError::StreamLost);
    }

    fn refuse(&mut self, error: CaptureError) {
        self.params = None;
        self.pairing = None;
        self.terminal = None;
        self.phase = Phase::Refused;
        self.refusal.get_or_insert(error);
    }

    fn check_live(&self) -> CaptureResult<()> {
        if let Some(error) = &self.refusal {
            return Err(error.clone());
        }
        if self.revocation.0.load(Ordering::Acquire) {
            return Err(CaptureError::Revoked);
        }
        if self.started.elapsed() >= self.scope.maximum_duration
            || now_ms()? >= self.intent.deadline_ms
        {
            return Err(CaptureError::Expired);
        }
        Ok(())
    }

    /// Consumes the capture and rechecks both expiry and revocation, including
    /// after final encoding. Source end is not durable settlement, reward, useful
    /// work, or proof that every real action was visible in the upstream stream.
    pub fn finish(mut self) -> CaptureResult<OrdinaryObservedMcpTraceArtifactV1> {
        self.check_live()?;
        if self.phase != Phase::SourceEnded {
            return Err(CaptureError::Incomplete);
        }
        let terminal = self.terminal.ok_or(CaptureError::Incomplete)?;
        let turn_id = self.turn_id.as_ref().ok_or(CaptureError::Incomplete)?;
        let source = self
            .intent
            .app_server_binding
            .as_ref()
            .ok_or(CaptureError::InvalidBinding("source"))?;
        let header = json!({
            "schema": "hepta.observable_mcp_trace.v1",
            "contextProfile": "turn_start_request.v1",
            "callerClaims": { "sourceAdmissionDigest": source.source_admission_digest.to_string(), "agentGeneration": source.agent_generation.get() },
            "observedSource": { "connectionId": source.connection_id, "appServerVersion": source.app_server_version, "codexHomeDigest": source.codex_home_digest.to_string(), "protocolId": source.protocol_id.as_str() },
            "operationId": self.intent.operation_id.as_str(), "threadId": self.intent.thread_id.as_str(),
            "sessionId": source.session_id.as_str(), "turnId": turn_id.as_str(),
            "clientUserMessageId": source.client_user_message_id.as_str(), "rpcRequestId": self.request_id,
            "requestDigest": request_digest(&self.intent).to_string(), "contextDigest": self.intent.payload_digest.to_string(),
            "userInputDigest": source.user_input_digest.to_string(), "deadlineMs": self.intent.deadline_ms,
            "sourceTurnStatus": match terminal { TerminalOutcome::Completed => "completed", TerminalOutcome::Failed => "failed", TerminalOutcome::Interrupted => "interrupted" },
        });
        let mut prefix = BoundedCaptureBytes::encode(&header, HEADER_RESERVE - 16)?;
        if prefix.pop() != Some(b'}') {
            return Err(CaptureError::Encoding);
        }
        let pairs = self
            .pairing
            .take()
            .ok_or(CaptureError::Incomplete)?
            .finish(self.scope.maximum_capture_bytes)?;
        let call_count = pairs.call_count();
        let mut output = BoundedCaptureBytes::new(self.scope.maximum_capture_bytes);
        for bytes in [
            prefix.as_slice(),
            b",\"observedMcp\":",
            pairs.payload(),
            b"}",
        ] {
            output
                .write_all(bytes)
                .map_err(|_| CaptureError::BudgetExceeded)?;
        }
        self.check_live()?;
        let digest = Digest32::of_parts(&[b"hepta.observable_mcp_trace.v1", &output.bytes]);
        Ok(OrdinaryObservedMcpTraceArtifactV1 {
            payload: Arc::from(output.bytes),
            digest,
            terminal,
            call_count,
        })
    }
}

fn now_ms() -> CaptureResult<u64> {
    u64::try_from(
        SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .map_err(|_| CaptureError::Clock)?
            .as_millis(),
    )
    .map_err(|_| CaptureError::Clock)
}

/// Ordinary observed material only. Private construction and no Deserialize
/// prevent a file from becoming an observed capability. Subsequent owners must
/// separately authorize and bind every use. No training/adoption authority exists.
pub struct OrdinaryObservedMcpTraceArtifactV1 {
    payload: Arc<[u8]>,
    digest: Digest32,
    terminal: TerminalOutcome,
    call_count: usize,
}

impl OrdinaryObservedMcpTraceArtifactV1 {
    pub fn payload(&self) -> &[u8] {
        &self.payload
    }
    pub fn digest(&self) -> Digest32 {
        self.digest
    }
    pub fn source_terminal(&self) -> TerminalOutcome {
        self.terminal
    }
    pub fn call_count(&self) -> usize {
        self.call_count
    }
    pub fn authority(&self) -> AuthorityPosture {
        AuthorityPosture::DENY_ALL
    }
}

#[cfg(test)]
#[path = "ordinary_mcp_trace_tests.rs"]
mod tests;
