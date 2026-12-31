//! Explicit observation of an existing external client's ordinary user turn.
//! The model-only Native worker is never repurposed as a tool executor.
use std::collections::BTreeSet;
use std::sync::Arc;
use std::time::{Duration, Instant};

use codex_app_server_client::{AppServerEvent, RemoteAppServerClient,
    RemoteAppServerObservedEvent, RemoteAppServerObservedResponse};
use codex_app_server_protocol::{RequestId, ServerNotification, ThreadStartResponse,
    TurnStartParams, TurnStatus, UserInput};
use codex_hepta_evidence::HeptaEvidenceStore;
use codex_hepta_types::Digest32;

#[path = "external_mcp_types.rs"]
mod types;
pub use types::{ExternalMcpCaptureAttemptV1, ExternalMcpCaptureErrorV1,
    ExternalMcpCaptureProfileV1, ExternalMcpPublicToolV1, ExternalObservedMcpTurnV1};
#[path = "external_mcp_public.rs"]
mod public;
pub(crate) use public::bounded as bounded_external_mcp;
#[path = "external_mcp_effect.rs"]
mod effect;

impl ExternalMcpCaptureProfileV1 {
    /// Own the event receiver from the actual send through terminal. No public
    /// push/DTO API can select a subset of tool events. Existing client/config
    /// permissions still decide effects; this adapter neither grants nor answers
    /// approval/authentication requests. Such an event is returned to its owner.
    pub async fn capture(
        &self, client: &mut RemoteAppServerClient,
        thread: &RemoteAppServerObservedResponse<ThreadStartResponse>,
        request_id: RequestId, params: TurnStartParams, evidence: &HeptaEvidenceStore,
    ) -> Result<ExternalObservedMcpTurnV1, ExternalMcpCaptureErrorV1> {
        let began = Instant::now();
        let mut attempt = ExternalMcpCaptureAttemptV1::default();
        let mut turn_id = None;
        let mut pending_event = None;
        let result = tokio::time::timeout(self.timeout, self.capture_inner(
            client, thread, request_id, params, evidence, &mut attempt, &mut turn_id, &mut pending_event,
        )).await.unwrap_or(Err("external capture acceptance deadline; execution may continue"));
        attempt.elapsed_micros = u64::try_from(began.elapsed().as_micros()).unwrap_or(u64::MAX);
        match result {
            Ok(mut observation) => { observation.attempt = attempt; Ok(observation) }
            Err(reason) => Err(ExternalMcpCaptureErrorV1 { reason, attempt, turn_id, pending_event }),
        }
    }

    #[expect(clippy::too_many_arguments, reason = "the actual request, owners and failure work stay in one bounded capture")]
    async fn capture_inner(&self, client: &mut RemoteAppServerClient,
        thread: &RemoteAppServerObservedResponse<ThreadStartResponse>,
        request_id: RequestId, params: TurnStartParams, evidence: &HeptaEvidenceStore,
        attempt: &mut ExternalMcpCaptureAttemptV1, accepted_turn: &mut Option<String>,
        pending_event: &mut Option<RemoteAppServerObservedEvent>,
    ) -> Result<ExternalObservedMcpTurnV1, &'static str> {
        if self.namespace.is_zero() || !(1..=64).contains(&self.public_tools.len())
            || !(2..=4096).contains(&self.maximum_events)
            || !(256..=64 * 1024).contains(&self.maximum_payload_bytes)
            || self.timeout.is_zero() || self.timeout > Duration::from_secs(/*secs*/ 600)
            || self.public_tools.iter().any(|tool| [&tool.server, &tool.tool, &tool.governed_tool_name]
                .into_iter().any(|name| name.is_empty() || name.len() > 256 || name.bytes().any(|b| b.is_ascii_control())))
            || self.public_tools.iter().map(|tool| (&tool.server, &tool.tool)).collect::<BTreeSet<_>>().len() != self.public_tools.len()
            || self.public_tools.iter().map(|tool| &tool.governed_tool_name).collect::<BTreeSet<_>>().len() != self.public_tools.len()
        { return Err("external public capture profile"); }
        let metadata = thread.response();
        if thread.method() != "thread/start" || thread.connection_id() != client.connection_id()
            || thread.server_version() != client.server_version() || thread.codex_home() != client.codex_home()
            || params.thread_id != metadata.thread.id || !metadata.thread.turns.is_empty()
            || metadata.model.is_empty() || metadata.model_provider.is_empty()
            || params.model.as_ref().is_some_and(|model| model != &metadata.model)
            || params.collaboration_mode.is_some() || params.additional_context.is_some()
            || params.responsesapi_client_metadata.is_some() || params.output_schema.is_some()
            || params.input.is_empty() || params.input.iter().any(|input|
                !matches!(input, UserInput::Text { text_elements, .. } if text_elements.is_empty()))
        { return Err("external original text request or observed thread binding"); }
        let occurrence = params.client_user_message_id.as_ref()
            .filter(|id| !id.is_empty() && id.len() <= 128 && !id.bytes().any(|b| b.is_ascii_control()))
            .ok_or("external source requires its original client user-message identity")?.clone();
        let version = client.server_version().filter(|s| !s.is_empty() && s.len() <= 256)
            .ok_or("external actual server version")?.to_string();
        let home = client.codex_home().filter(|s| !s.is_empty())
            .ok_or("external actual source home")?.to_string();
        attempt.turn_start_attempts += 1;
        let exchange = client.start_turn_observed_v1(request_id, params).await
            .map_err(|_| "external original turn/start did not yield a successful observed exchange")?;
        let response = exchange.response();
        let turn = &response.response().turn;
        *accepted_turn = Some(turn.id.clone());
        attempt.request_bytes = exchange.params_payload().len() as u64;
        if response.method() != "turn/start" || response.connection_id() != thread.connection_id()
            || response.server_version() != thread.server_version() || response.codex_home() != thread.codex_home()
            || turn.id.is_empty() || turn.id.len() > 128 || turn.status != TurnStatus::InProgress
        { return Err("external actual turn/start response binding"); }
        let mut lifecycle = public::PublicLifecycle::new(self.maximum_payload_bytes);
        let mut started = false;
        loop {
            if attempt.events_read >= self.maximum_events as u64 { return Err("external complete event sequence capacity"); }
            let observed = client.next_observed_event().await.ok_or("external source disconnected before terminal")?;
            attempt.events_read += 1;
            if observed.connection_id() != response.connection_id()
                || observed.server_version() != response.server_version() || observed.codex_home() != response.codex_home()
            { return Err("external original event connection binding"); }
            let notification = match observed.event() {
                AppServerEvent::ServerNotification(notification) => notification.as_ref(),
                AppServerEvent::ServerRequest(_) => {
                    *pending_event = Some(observed);
                    return Err("external client interaction required; capture refused without answering it");
                }
                AppServerEvent::Lagged { .. } | AppServerEvent::Disconnected { .. } => return Err("external source lost events"),
            };
            match notification {
                ServerNotification::TurnStarted(value) if value.thread_id == metadata.thread.id && value.turn.id == turn.id => {
                    if started { return Err("external duplicate turn start"); }
                    started = true;
                }
                ServerNotification::TurnCompleted(value) if value.thread_id == metadata.thread.id && value.turn.id == turn.id => {
                    if !started || value.turn.status != TurnStatus::Completed || value.turn.error.is_some() {
                        return Err("external source did not complete successfully");
                    }
                    break;
                }
                _ => {}
            }
            let selected = lifecycle.observe(notification, self, &metadata.thread.id, &turn.id);
            attempt.public_bytes = lifecycle.bytes() as u64;
            attempt.mcp_events = lifecycle.events;
            if selected? && !started { return Err("external MCP event precedes actual turn start"); }
        }
        let (call, projection) = lifecycle.finish()?;
        attempt.public_bytes = projection.len() as u64;
        attempt.receipt_reads += 1;
        let (sequence, mode, receipt) = effect::read_receipt(evidence, &home,
            &metadata.thread.id, &turn.id, &call, self.maximum_payload_bytes).await?;
        let context = public::bounded(&(self.owner.as_str(), self.namespace.to_string(), &occurrence,
            response.connection_id(), &version, &home, &metadata.thread.id, &turn.id,
            &metadata.model, &metadata.model_provider), self.maximum_payload_bytes)?;
        let digest = Digest32::of_parts(&[b"hepta.external.actual-public-mcp-turn.v1\0",
            &context, exchange.params_payload(), &projection, &receipt]);
        Ok(ExternalObservedMcpTurnV1 {
            owner: self.owner.clone(), namespace: self.namespace, request_id: occurrence,
            thread_id: metadata.thread.id.clone(), turn_id: turn.id.clone(), server_version: version,
            model: metadata.model.clone(), provider: metadata.model_provider.clone(),
            server: call.binding.server, tool: call.binding.tool,
            request: Arc::from(exchange.params_payload()), projection: Arc::from(projection),
            receipt: Arc::from(receipt), receipt_sequence: sequence, governance_mode: mode,
            digest, attempt: ExternalMcpCaptureAttemptV1::default(),
        })
    }
}
