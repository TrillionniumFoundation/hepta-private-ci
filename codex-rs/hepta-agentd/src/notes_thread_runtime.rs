//! Original transport and pending-call resolution. The Core/App Server owner
//! retains the conversation and dynamic-tool callback; this task adds no log.
use codex_app_server_client::AppServerEvent;
use codex_app_server_protocol::DynamicToolCallOutputContentItem;
use codex_app_server_protocol::DynamicToolCallParams;
use codex_app_server_protocol::DynamicToolCallResponse;
use codex_app_server_protocol::ServerRequest;
use tokio_util::sync::CancellationToken;

use super::*;
use super::items::OriginalHumanInput;
use crate::notes_literal_adapter::recorded::RecordedNotesLookup;
use crate::notes_literal_adapter::recorded::RecordedNotesUnknownReason;

fn recorded_unknown(
    route: &AgentdTextSessionConfig,
    params: &DynamicToolCallParams,
    reason: impl serde::Serialize,
    operation_id: Option<String>,
) -> serde_json::Value {
    json!({"status":"unknown", "source_domain":"original_protected_sender_reference",
        "reason":reason,"operation_id":operation_id,"original_reference":null,
        "callback":{"thread_id":route.thread_id,"app_server_session_id":route.app_server_session_id,
            "turn_id":params.turn_id,"call_id":params.call_id},
        "instruction":"No exact original result was verified. Do not repeat the effect or infer a new original identity."})
}

#[path = "notes_thread_connection.rs"]
mod connection;
use connection::OriginalConnection;

impl AgentdNotesThreadToolRuntime {
    pub(crate) async fn run(
        mut self,
        state: Arc<crate::AgentdState>,
        cancellation: CancellationToken,
    ) -> Result<(), AgentdError> {
        let session = self.session.take().ok_or_else(|| {
            invalid("original Notes thread mode requires its held Session lifetime")
        })?;
        session.check_alive()?;
        tokio::select! {
            biased;
            _ = cancellation.cancelled() => Ok(()),
            _ = session.readable() => Err(invalid("original Notes Session lifetime ended")),
            result = self.run_bound(state, cancellation.clone()) => result,
        }
    }

    async fn run_bound(
        mut self,
        state: Arc<crate::AgentdState>,
        cancellation: CancellationToken,
    ) -> Result<(), AgentdError> {
        tokio::select! {
            _ = cancellation.cancelled() => return Ok(()),
            ready = tokio::time::timeout(Duration::from_secs(10), state.wait_original_app_server_ready()) => {
                ready.map_err(|_| invalid("original App Server readiness deadline elapsed"))??;
            }
        }
        let seed = self.seed.as_ref().ok_or_else(|| {
            invalid("original Notes model mode requires its sealed Start receipt")
        })?;
        let mut connection = tokio::time::timeout(
            Duration::from_secs(10),
            OriginalConnection::connect(self.route.clone(), seed),
        )
        .await
        .map_err(|_| invalid("original Notes thread connection deadline elapsed"))??;
        loop {
            let event = tokio::select! {
                _ = cancellation.cancelled() => return connection.client.shutdown().await.map_err(AgentdError::from),
                pending = async {
                    match self.paired_turns.as_mut() {
                        Some(receiver) => receiver.recv().await,
                        None => std::future::pending().await,
                    }
                } => {
                    let Some(pending) = pending else {
                        self.paired_turns = None;
                        continue;
                    };
                    let request = pending.request.clone();
                    pending.verify_on_owner(&cancellation,
                        connection.verify_paired_turn(&state, &self.adapter, request),
                    ).await;
                    continue;
                }
                pending = async {
                    match self.paired_preparation.as_mut() {
                        Some(lane) => lane.receiver.recv().await,
                        None => std::future::pending().await,
                    }
                } => {
                    let Some(pending) = pending else {
                        self.paired_preparation = None;
                        continue;
                    };
                    let request = pending.request.clone();
                    let preparing = Arc::clone(&pending.preparing);
                    let journal = &self.paired_preparation.as_ref()
                        .ok_or_else(|| invalid("original paired preparation owner absent"))?.journal;
                    pending.complete_on_owner(&cancellation, async {
                        if let Some(retained) = journal.retained(&request).await? {
                            return Ok(crate::PairedPreparationResponse::RetainedReadOnly(retained));
                        }
                        let verified = connection.verify_paired_turn(
                            &state, &self.adapter, request.original.clone(),
                        ).await?;
                        self.adapter.check_paired_preparation_lifetime(&verified)?;
                        let result = journal.prepare_verified(&request, &verified, &preparing).await?;
                        self.adapter.check_paired_preparation_lifetime(&verified)?;
                        Ok(result)
                    }).await;
                    continue;
                }
                pending = async {
                    match self.paired_training.as_mut() {
                        Some(lane) => lane.receiver.recv().await,
                        None => std::future::pending().await,
                    }
                } => {
                    let Some(pending) = pending else {
                        self.paired_training = None;
                        continue;
                    };
                    let request = pending.request.clone();
                    let preparing = Arc::clone(&pending.preparing);
                    let lane = self.paired_training.as_ref()
                        .ok_or_else(|| invalid("original paired training owner absent"))?;
                    pending.complete_on_owner(&cancellation, async {
                        if lane.journal.retained(&request).await?.is_some() {
                            return Ok(crate::PairedTrainingReadResult::RetainedReadOnly {
                                original_delivery: request.original.delivery_id,
                            });
                        }
                        // The Core completion hint may precede the relay's Ack.
                        // Wait under this same pending owner's absolute deadline,
                        // after the journal read has released its storage locks.
                        crate::authbus_ingress::attached(&state)?
                            .wait_for_original_ack(request.original.delivery_id).await?;
                        let verified = connection.verify_paired_turn(
                            &state, &self.adapter, request.original.clone(),
                        ).await?;
                        self.adapter.check_paired_preparation_lifetime(&verified)?;
                        let result = lane.read_verified(&request, &verified, &preparing).await?;
                        self.adapter.check_paired_preparation_lifetime(&verified)?;
                        Ok(result)
                    }).await;
                    continue;
                }
                event = connection.client.next_observed_event() => event.ok_or_else(|| invalid("original Notes thread disconnected; retained operations cannot resend"))?,
            };
            if event.connection_id() != connection.client.connection_id() {
                return Err(invalid("original Notes callback connection changed"));
            }
            if let AppServerEvent::ServerNotification(notification) = event.event()
                && let codex_app_server_protocol::ServerNotification::ItemCompleted(completed) =
                    notification.as_ref()
                && let Some(trigger) = self.paired_training_trigger.as_mut()
            {
                trigger.observe_completed(
                    &completed.thread_id,
                    &completed.turn_id,
                    &completed.item,
                )?;
            }
            let (request_id, params) = match event.event() {
                AppServerEvent::ServerRequest(request) => {
                    let ServerRequest::DynamicToolCall { request_id, params } = request.as_ref()
                    else {
                        continue;
                    };
                    if !matches!(params.tool.as_str(), READ_TOOL | REPLACE_TOOL | STATUS_TOOL) {
                        continue;
                    }
                    (request_id.clone(), params.clone())
                }
                AppServerEvent::Disconnected { .. } | AppServerEvent::Lagged { .. } => {
                    return Err(invalid(
                        "original Notes tool stream gap; reconcile original identities",
                    ));
                }
                _ => continue,
            };
            let mut operation_id = None;
            let mut original_reference = None;
            let mut human_observation = None;
            let result = async {
                let call = connection.verify(&params).await?;
                let human = connection.verify_human_turn(&state, &self.adapter, call.turn_id(), OriginalHumanInput::First).await?;
                human_observation = Some(json!({"authbus_client_id":human.delivery_id(), "principal_id":human.owner().principal_id,
                    "session_id":human.owner().session_id,"permission_revision":human.owner().permission_revision,
                    "expires_at_ms":human.owner().expires_at_ms}));
                if call.tool() == STATUS_TOOL {
                    let navigation: StatusArguments =
                        serde_json::from_value(call.arguments().clone())?;
                    let end = tokio::time::Instant::now() + Duration::from_secs(5);
                    let original = match navigation {
                        StatusArguments::Exact(navigation) => {
                            let item = match tokio::time::timeout_at(end, connection.original_item(&navigation.turn_id, &navigation.call_id)).await {
                                Ok(Ok(item)) => item,
                                _ => match tokio::time::timeout_at(end, self.adapter.recorded_thread_operation(&self.route, &navigation.turn_id, &navigation.call_id, end)).await.map_err(|_| invalid("original Notes shared navigation deadline elapsed"))?? {
                                    RecordedNotesLookup::Found(recorded) => {
                                        if !crate::notes_literal_adapter::recorded::lookup_budget_available(end) { return Ok(recorded_unknown(&self.route, &params, status::StatusUnknownReason::DeadlineElapsed, None)); }
                                        original_reference = Some(self.recorded_provenance(&recorded));
                                        operation_id = Some(recorded.run_id().into());
                                        return self.observe_recorded(&recorded).await;
                                    }
                                    RecordedNotesLookup::Unknown { reason, operation_id } => return Ok(recorded_unknown(&self.route, &params, reason, operation_id)),
                                },
                            };
                            let original = VerifiedNotesThreadOperation::from_original_item(
                                &self.route, &navigation.turn_id, &navigation.call_id, &item,
                            )?;
                            let first = tokio::time::timeout_at(end, connection.first_original_replace(&navigation.turn_id)).await.map_err(|_| invalid("original Notes navigation deadline elapsed"))??;
                            if first.original_item().call_id() != original.original_item().call_id() {
                                return Err(invalid("status must name the original turn's first Notes write"));
                            }
                            original
                        }
                        StatusArguments::Selected(status::SelectedStatusArguments {selector:status::StatusSelector {kind: status::StatusSelectorKind::LatestOriginalReplace}}) => {
                            let core = status::discover_latest_original_replace(&self.route, &mut connection, end).await?;
                            let recorded = self.adapter.latest_recorded_thread_operation(&self.route, end).await?;
                            if !crate::notes_literal_adapter::recorded::lookup_budget_available(end) {
                                return Ok(recorded_unknown(&self.route, &params, status::StatusUnknownReason::DeadlineElapsed, None));
                            }
                            if let RecordedNotesLookup::Found(recorded) = &recorded {
                                if let status::StatusDiscovery::Unknown(reason) = &core
                                    && !matches!(reason, status::StatusUnknownReason::OriginalReplaceNotObserved)
                                {
                                    let unknown = recorded_unknown(&self.route, &params, reason, None);
                                    let observed = self.observe_recorded(recorded).await?;
                                    return Ok(status::preserve_incomplete_navigation(unknown, observed));
                                }
                                let use_recorded = match &core {
                                    status::StatusDiscovery::Unknown(_) => true,
                                    status::StatusDiscovery::Found(core) => {
                                        let item = core.original_item();
                                        let turn = item.turn_intent_id(&self.route)?;
                                        let run = self.adapter.run_id(&turn)?;
                                        if run == recorded.run_id() {
                                            if item.call_id() != recorded.reference().call_id { return Err(invalid("Core first-write and recorded source call differ")); }
                                            false
                                        } else {
                                            // A newer unsent Core attempt remains unknown. An
                                            // older retained Core item must not hide a newer
                                            // protected effect whose Core append was lost.
                                            tokio::time::timeout_at(end, self.adapter.retained_thread_request_sha256(&turn, &item.intent_id(&self.route)?)).await.map_err(|_| invalid("original Notes shared navigation deadline elapsed"))??.is_some()
                                        }
                                    }
                                };
                                if use_recorded {
                                    if !crate::notes_literal_adapter::recorded::lookup_budget_available(end) { return Ok(recorded_unknown(&self.route, &params, status::StatusUnknownReason::DeadlineElapsed, None)); }
                                    original_reference = Some(self.recorded_provenance(recorded));
                                    operation_id = Some(recorded.run_id().into());
                                    let mut value = self.observe_recorded(recorded).await?;
                                    value["selection_scope"] = json!("latest_retained_original_operation");
                                    return Ok(value);
                                }
                            }
                            if let RecordedNotesLookup::Unknown { reason, operation_id: recorded_id } = recorded {
                                let core_matches_legacy = match &core {
                                    status::StatusDiscovery::Found(core) => recorded_id.as_deref() == Some(self.adapter.run_id(&core.original_item().turn_intent_id(&self.route)?)?.as_str()),
                                    _ => false,
                                };
                                if reason != RecordedNotesUnknownReason::OriginalRequestNotObserved && !core_matches_legacy {
                                    return Ok(recorded_unknown(&self.route, &params, reason, recorded_id));
                                }
                            }
                            match core {
                                status::StatusDiscovery::Found(original) => original,
                                status::StatusDiscovery::Unknown(reason) => return Ok(json!({
                                    "status":"unknown", "reason":reason, "thread_id":self.route.thread_id,
                                    "original_reference":null, "operation_id":null,
                                    "callback":{"thread_id":self.route.thread_id,"app_server_session_id":self.route.app_server_session_id,
                                        "turn_id":params.turn_id,"call_id":params.call_id},
                                    "instruction":"No exact original Notes result was verified in this bounded window. Do not repeat the effect. Use an exact original turn/call reference or original-owner recovery."
                                })),
                            }
                        }
                    };
                    if !crate::notes_literal_adapter::recorded::lookup_budget_available(end) { return Ok(recorded_unknown(&self.route, &params, status::StatusUnknownReason::DeadlineElapsed, None)); }
                    original_reference = Some(self.provenance(original.original_item()));
                    operation_id = Some(self.adapter.run_id(&original.original_item().turn_intent_id(&self.route)?)?);
                    return self.observe_retained(&original).await;
                }
                if call.tool() == REPLACE_TOOL {
                    let first = connection.first_original_replace(call.turn_id()).await?;
                    let original_operation_id = self.adapter.run_id(&first.original_item().turn_intent_id(&self.route)?)?;
                    original_reference = Some(self.provenance(first.original_item()));
                    operation_id = Some(original_operation_id.clone());
                    if first.original_item().call_id() != call.call_id() {
                        // Core's original ordered items are the turn fence. A
                        // later call can only inspect the designated original
                        // operation; it cannot prepare or sign another one.
                        let mut value = self.observe_retained(&first).await.unwrap_or_else(|_| json!({"state":"Unknown","operation_id":original_operation_id,"receipt_utf8":null}));
                        value["write_admission"] = json!("refused_later_replace_in_original_turn");
                        value["original_turn_id"] = json!(first.original_item().turn_id());
                        value["original_call_id"] = json!(first.original_item().call_id());
                        return Ok(value);
                    }
                }
                self.execute(&call, &human).await
            }
            .await;
            let (value, success) = match result {
                Ok(mut value) => {
                    value["human_input"] = json!(human_observation);
                    let success = value["write_admission"]
                        != "refused_later_replace_in_original_turn"
                        && value["status"] != "unknown"
                        && (params.tool == READ_TOOL
                            || (value["state"] == "Committed"
                                && value["receipt_utf8"].is_string()))
                        && crate::notes_action_observer::original_notes_tool_succeeded(
                            &params.tool,
                            &value,
                        );
                    (value, success)
                }
                Err(error) => {
                    // Original operator diagnostics retain the refusal cause;
                    // renderer/model output remains a bounded observation.
                    eprintln!("original Notes tool refused or uncertain: {error}");
                    (
                        json!({"status":"unavailable_or_unknown", "operation_id":operation_id,
                            "original_reference":original_reference,
                            "callback":{"thread_id":self.route.thread_id,"app_server_session_id":self.route.app_server_session_id,
                                "turn_id":params.turn_id,"call_id":params.call_id},
                            "instruction":"Reconcile the original reference and retained operation. The status callback is not the original write. Do not repeat this as a new effect."}),
                        false,
                    )
                }
            };
            let response = DynamicToolCallResponse {
                content_items: vec![DynamicToolCallOutputContentItem::InputText {
                    text: serde_json::to_string(&value)?,
                }],
                success,
            };
            // Resolve exactly the callback received on this physical original
            // connection. Core owns the result item and model continuation.
            tokio::time::timeout(
                Duration::from_secs(5),
                connection
                    .client
                    .request_handle()
                    .resolve_server_request(request_id, serde_json::to_value(response)?),
            )
            .await
            .map_err(|_| invalid("original tool result acknowledgement unknown"))??;
        }
    }
}
