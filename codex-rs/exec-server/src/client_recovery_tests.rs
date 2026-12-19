use std::time::Duration;

use pretty_assertions::assert_eq;

use super::*;
use crate::protocol::ExecOutputStream;
use crate::protocol::ProcessOutputChunk;

fn registry_error(status: http::StatusCode, code: Option<&str>) -> ExecServerError {
    ExecServerError::EnvironmentRegistryHttp {
        status,
        code: code.map(str::to_string),
        message: "registry unavailable".to_string(),
    }
}

#[test]
fn registry_recovery_retry_delay_exponentially_backs_off_and_caps() {
    let cases = [
        (0, Duration::from_millis(500)),
        (1, Duration::from_secs(1)),
        (2, Duration::from_secs(2)),
        (3, Duration::from_secs(4)),
        (4, Duration::from_secs(5)),
        (20, Duration::from_secs(5)),
    ];

    for (attempt, base) in cases {
        let delay = registry_recovery_retry_delay("session-1", attempt);
        assert!(delay >= base, "delay {delay:?} for attempt {attempt}");
        assert!(
            delay <= base + base / 2,
            "delay {delay:?} for attempt {attempt}"
        );
    }
}

#[test]
fn recovery_retries_transient_registry_errors() {
    for status in [
        http::StatusCode::REQUEST_TIMEOUT,
        http::StatusCode::TOO_MANY_REQUESTS,
        http::StatusCode::INTERNAL_SERVER_ERROR,
        http::StatusCode::BAD_GATEWAY,
        http::StatusCode::SERVICE_UNAVAILABLE,
    ] {
        let error = registry_error(status, /*code*/ None);

        assert!(is_retryable_registry_error(&error));
        assert!(is_retryable_recovery_error(&error));
        assert!(is_retryable_recovery_error(
            &ExecServerError::ConnectionAttempt(Arc::new(error))
        ));
    }
}

#[test]
fn recovery_retries_registry_request_timeouts() {
    let error = ExecServerError::EnvironmentRegistryRequest(
        codex_http_client::RouteAwareRequestError::Timeout,
    );

    assert!(is_retryable_registry_error(&error));
    assert!(is_retryable_recovery_error(&error));
}

#[test]
fn recovery_retries_environment_offline_conflicts() {
    let error = registry_error(http::StatusCode::CONFLICT, Some("environment_offline"));

    assert!(is_retryable_registry_error(&error));
    assert!(is_retryable_recovery_error(&error));
}

#[test]
fn recovery_does_not_retry_other_registry_conflicts() {
    let error = registry_error(http::StatusCode::CONFLICT, Some("registration_conflict"));

    assert!(!is_retryable_registry_error(&error));
    assert!(!is_retryable_recovery_error(&error));
    assert!(!is_retryable_recovery_error(
        &ExecServerError::ConnectionAttempt(Arc::new(error))
    ));
}

#[test]
fn process_event_reorder_rejects_oversized_output() {
    let state = SessionState::new(/*recoverable*/ true);

    let error = state
        .publish_ordered_event(ExecProcessEvent::Output(ProcessOutputChunk {
            seq: 1,
            stream: ExecOutputStream::Stdout,
            chunk: vec![0; super::super::MAX_PENDING_PROCESS_EVENT_BYTES + 1].into(),
        }))
        .expect_err("oversized pending process output should be rejected");

    assert!(error.contains("bytes"));
}

#[test]
fn process_event_reorder_accepts_gap_closing_event_at_limits() {
    let state = SessionState::new(/*recoverable*/ true);
    let chunk_size =
        super::super::MAX_PENDING_PROCESS_EVENT_BYTES / super::super::MAX_PENDING_PROCESS_EVENTS;
    let last_seq = super::super::MAX_PENDING_PROCESS_EVENTS as u64 + 1;

    for seq in 2..=last_seq {
        assert!(
            !state
                .publish_ordered_event(ExecProcessEvent::Output(ProcessOutputChunk {
                    seq,
                    stream: ExecOutputStream::Stdout,
                    chunk: vec![0; chunk_size].into(),
                }))
                .expect("future output should fit within reorder limits")
        );
    }
    assert!(
        !state
            .publish_ordered_event(ExecProcessEvent::Output(ProcessOutputChunk {
                seq: 1,
                stream: ExecOutputStream::Stdout,
                chunk: b"x".to_vec().into(),
            }))
            .expect("gap-closing output should drain the reorder buffer")
    );

    let ordered_events = state
        .ordered_events
        .lock()
        .unwrap_or_else(std::sync::PoisonError::into_inner);
    assert_eq!(
        (
            ordered_events.last_published_seq,
            ordered_events.pending.len(),
            ordered_events.pending_bytes,
        ),
        (last_seq, 0, 0)
    );
}

#[test]
fn recovery_handles_dense_tail_output_and_newer_notification() {
    let state = SessionState::new(/*recoverable*/ true);
    let last_seq = super::super::MAX_PENDING_PROCESS_EVENTS as u64 + 2;
    let live_seq = last_seq + 1;
    assert!(
        !state
            .publish_ordered_event(ExecProcessEvent::Output(ProcessOutputChunk {
                seq: live_seq,
                stream: ExecOutputStream::Stdout,
                chunk: b"live".to_vec().into(),
            }))
            .expect("live output should remain bounded while recovery fills the gap")
    );
    let chunks = (2..=last_seq)
        .map(|seq| ProcessOutputChunk {
            seq,
            stream: ExecOutputStream::Stdout,
            chunk: b"x".to_vec().into(),
        })
        .collect();

    assert!(
        !state
            .recover_events(ReadResponse {
                chunks,
                next_seq: last_seq + 1,
                exited: true,
                exit_code: Some(17),
                closed: false,
                failure: None,
                indeterminate: None,
                sandbox_denied: false,
            })
            .expect("dense retained output should recover")
    );

    let ordered_events = state
        .ordered_events
        .lock()
        .unwrap_or_else(std::sync::PoisonError::into_inner);
    assert_eq!(
        (
            ordered_events.last_published_seq,
            ordered_events.pending.len(),
            ordered_events.pending_bytes,
        ),
        (live_seq, 0, 0)
    );
}

#[test]
fn recovery_rejects_output_at_closed_sequence() {
    let state = SessionState::new(/*recoverable*/ true);

    let error = state
        .recover_events(ReadResponse {
            chunks: vec![ProcessOutputChunk {
                seq: 1,
                stream: ExecOutputStream::Stdout,
                chunk: b"output".to_vec().into(),
            }],
            next_seq: 2,
            exited: false,
            exit_code: None,
            closed: true,
            failure: None,
            indeterminate: None,
            sandbox_denied: false,
        })
        .expect_err("output should not occupy the closed sequence");

    assert!(
        error
            .to_string()
            .contains("conflicts with recovered output")
    );
}

#[tokio::test]
async fn recovery_adds_sandbox_denial_to_pending_exit_event() {
    let state = SessionState::new(/*recoverable*/ true);
    assert!(
        !state
            .publish_ordered_event(ExecProcessEvent::Exited {
                seq: 2,
                exit_code: 1,
                sandbox_denied: None,
            })
            .expect("pending exit should fit within reorder limits")
    );

    state
        .recover_events(ReadResponse {
            chunks: vec![ProcessOutputChunk {
                seq: 1,
                stream: ExecOutputStream::Stderr,
                chunk: b"sandbox denied".to_vec().into(),
            }],
            next_seq: 3,
            exited: true,
            exit_code: Some(1),
            closed: false,
            failure: None,
            indeterminate: None,
            sandbox_denied: true,
        })
        .expect("recovery should publish the pending exit");

    let mut events = state.subscribe_events();
    assert!(matches!(
        events.recv().await,
        Ok(ExecProcessEvent::Output(_))
    ));
    assert_eq!(
        events.recv().await,
        Ok(ExecProcessEvent::Exited {
            seq: 2,
            exit_code: 1,
            sandbox_denied: Some(true),
        })
    );
}

fn indeterminate_snapshot(
    seq: u64,
    next_seq: u64,
    chunks: Vec<ProcessOutputChunk>,
) -> ReadResponse {
    ReadResponse {
        chunks,
        next_seq,
        exited: false,
        exit_code: None,
        closed: false,
        failure: None,
        indeterminate: Some(crate::protocol::ExecIndeterminateStatus {
            seq,
            reason: crate::protocol::ExecIndeterminateReason::ExitObservationLost,
        }),
        sandbox_denied: false,
    }
}

#[test]
fn disconnected_snapshot_does_not_invent_exit_or_eof() {
    let state = SessionState::new(/*recoverable*/ false);
    state.set_failure("transport lost".to_string());
    let response = state.failed_response().expect("failed snapshot");
    assert_eq!(response.failure.as_deref(), Some("transport lost"));
    assert!(!response.exited);
    assert_eq!(response.exit_code, None);
    assert!(!response.closed);
    assert_eq!(response.next_seq, 1);
    assert_eq!(response.validate_exit_observation(), Ok(()));
}

#[test]
fn disconnected_snapshot_preserves_a_previously_observed_exit() {
    let state = SessionState::new(/*recoverable*/ false);
    assert!(
        !state
            .publish_ordered_event(ExecProcessEvent::Exited {
                seq: 1,
                exit_code: -1,
                sandbox_denied: Some(true),
            })
            .expect("actual exit")
    );
    state.set_failure("transport lost before EOF".to_string());
    let response = state.failed_response().expect("failed snapshot");
    assert!(response.exited);
    assert_eq!(response.exit_code, Some(-1));
    assert!(!response.closed);
    assert!(response.sandbox_denied);
    assert_eq!(response.next_seq, 2);
}

#[tokio::test]
async fn indeterminate_recovery_orders_exact_event_between_output_chunks() {
    let state = SessionState::new(/*recoverable*/ true);
    let mut events = state.subscribe_events();
    let first = ProcessOutputChunk {
        seq: 1,
        stream: ExecOutputStream::Stdout,
        chunk: b"before".to_vec().into(),
    };
    let last = ProcessOutputChunk {
        seq: 3,
        stream: ExecOutputStream::Stderr,
        chunk: b"after".to_vec().into(),
    };
    assert!(
        !state
            .recover_events(indeterminate_snapshot(
                /*seq*/ 2,
                /*next_seq*/ 4,
                vec![first.clone(), last.clone()]
            ))
            .expect("exact replay")
    );
    for expected in [
        ExecProcessEvent::Output(first),
        ExecProcessEvent::Indeterminate {
            seq: 2,
            reason: crate::protocol::ExecIndeterminateReason::ExitObservationLost,
        },
        ExecProcessEvent::Output(last),
    ] {
        assert_eq!(
            tokio::time::timeout(Duration::from_secs(/*secs*/ 1), events.recv())
                .await
                .expect("event deadline")
                .expect("replayed event"),
            expected
        );
    }
    let observed = state.ordered_events.lock().expect("state");
    assert!(!observed.exit_published);
    assert!(!observed.closed_published);
    assert_eq!(observed.indeterminate.map(|status| status.seq), Some(2));
    assert_eq!(observed.last_published_seq, 3);
}

#[test]
fn indeterminate_recovery_cannot_hide_missing_output_or_forge_a_future_sequence() {
    for response in [
        indeterminate_snapshot(/*seq*/ 3, /*next_seq*/ 4, Vec::new()),
        indeterminate_snapshot(/*seq*/ 4, /*next_seq*/ 4, Vec::new()),
        indeterminate_snapshot(/*seq*/ 1, /*next_seq*/ 3, Vec::new()),
    ] {
        let state = SessionState::new(/*recoverable*/ true);
        assert!(state.recover_events(response).is_err());
        let observed = state.ordered_events.lock().expect("state");
        assert!(!observed.exit_published);
        assert!(!observed.closed_published);
    }
}

#[test]
fn indeterminate_and_observed_exit_cannot_both_be_published() {
    let reason = crate::protocol::ExecIndeterminateReason::ExitObservationLost;
    for first_unknown in [true, false] {
        let state = SessionState::new(/*recoverable*/ true);
        let first = if first_unknown {
            ExecProcessEvent::Indeterminate { seq: 1, reason }
        } else {
            ExecProcessEvent::Exited {
                seq: 1,
                exit_code: 0,
                sandbox_denied: Some(false),
            }
        };
        state
            .publish_ordered_event(first)
            .expect("first observation");
        let second = if first_unknown {
            ExecProcessEvent::Exited {
                seq: 2,
                exit_code: 0,
                sandbox_denied: Some(false),
            }
        } else {
            ExecProcessEvent::Indeterminate { seq: 2, reason }
        };
        assert!(state.publish_ordered_event(second).is_err());
    }
    let state = SessionState::new(/*recoverable*/ true);
    state
        .publish_ordered_event(ExecProcessEvent::Indeterminate { seq: 1, reason })
        .expect("unknown");
    assert!(
        state
            .publish_ordered_event(ExecProcessEvent::Closed { seq: 2 })
            .is_err()
    );
}

#[test]
fn retained_snapshot_checks_observation_conflicts_before_replayed_cursor_shortcut() {
    let known = SessionState::new(/*recoverable*/ true);
    known
        .publish_ordered_event(ExecProcessEvent::Exited {
            seq: 1,
            exit_code: -1,
            sandbox_denied: Some(false),
        })
        .expect("known exit");
    assert!(
        known
            .recover_events(indeterminate_snapshot(
                /*seq*/ 1,
                /*next_seq*/ 2,
                Vec::new()
            ))
            .is_err()
    );
    let response = known.synthesized_failure("transport lost".into());
    assert_eq!(response.exit_code, Some(-1));
    assert_eq!(response.indeterminate, None);
    assert_eq!(response.next_seq, 2);

    let unknown = SessionState::new(/*recoverable*/ true);
    unknown
        .recover_events(indeterminate_snapshot(
            /*seq*/ 1,
            /*next_seq*/ 2,
            Vec::new(),
        ))
        .expect("unknown");
    assert!(
        !unknown
            .recover_events(indeterminate_snapshot(
                /*seq*/ 1,
                /*next_seq*/ 2,
                Vec::new()
            ))
            .expect("exact replay")
    );
    let response = ReadResponse {
        chunks: Vec::new(),
        next_seq: 2,
        exited: true,
        exit_code: Some(0),
        closed: false,
        failure: None,
        indeterminate: None,
        sandbox_denied: false,
    };
    assert!(unknown.recover_events(response).is_err());
    let observed = unknown.ordered_events.lock().expect("state");
    assert_eq!(observed.last_published_seq, 1);
    assert_eq!(observed.exit_code, None);
    assert!(!observed.closed_published);
}

#[tokio::test]
async fn duplicate_pending_exit_keeps_the_same_code_and_enriches_denial_once() {
    let state = SessionState::new(/*recoverable*/ true);
    for sandbox_denied in [None, Some(true), Some(false), None] {
        assert!(
            !state
                .publish_ordered_event(ExecProcessEvent::Exited {
                    seq: 2,
                    exit_code: -1,
                    sandbox_denied,
                })
                .expect("same pending exit")
        );
    }
    assert!(
        state
            .publish_ordered_event(ExecProcessEvent::Indeterminate {
                seq: 2,
                reason: crate::protocol::ExecIndeterminateReason::ExitObservationLost,
            })
            .is_err()
    );
    let chunk = ProcessOutputChunk {
        seq: 1,
        stream: ExecOutputStream::Stdout,
        chunk: b"tail".to_vec().into(),
    };
    state
        .publish_ordered_event(ExecProcessEvent::Output(chunk.clone()))
        .expect("close gap");
    let mut events = state.subscribe_events();
    assert_eq!(
        events.recv().await.expect("output"),
        ExecProcessEvent::Output(chunk)
    );
    assert_eq!(
        events.recv().await.expect("exit"),
        ExecProcessEvent::Exited {
            seq: 2,
            exit_code: -1,
            sandbox_denied: Some(true),
        }
    );
    let observed = state.ordered_events.lock().expect("state");
    assert_eq!(observed.last_published_seq, 2);
    assert_eq!(observed.exit_code, Some(-1));
    assert!(observed.sandbox_denied);
    assert!(observed.pending.is_empty());
}

#[test]
fn indeterminate_notification_replay_cannot_change_identity_or_publish_sequence_zero() {
    let reason = crate::protocol::ExecIndeterminateReason::ExitObservationLost;
    let state = SessionState::new(/*recoverable*/ true);
    assert!(
        state
            .publish_ordered_event(ExecProcessEvent::Indeterminate { seq: 0, reason })
            .is_err()
    );
    state
        .publish_ordered_event(ExecProcessEvent::Indeterminate { seq: 1, reason })
        .expect("first unknown");
    assert!(
        !state
            .publish_ordered_event(ExecProcessEvent::Indeterminate { seq: 1, reason })
            .expect("exact duplicate")
    );
    assert!(
        state
            .publish_ordered_event(ExecProcessEvent::Indeterminate { seq: 2, reason })
            .is_err()
    );
    assert!(
        state
            .publish_ordered_event(ExecProcessEvent::Exited {
                seq: 1,
                exit_code: 0,
                sandbox_denied: None
            })
            .is_err()
    );
    let observed = state.ordered_events.lock().expect("state");
    assert_eq!(observed.last_published_seq, 1);
    assert!(!observed.exit_published);
    assert!(!observed.closed_published);
}

struct InitializationPeer {
    outgoing: tokio::sync::mpsc::Receiver<codex_exec_server_protocol::JSONRPCMessage>,
    incoming: tokio::sync::mpsc::Sender<crate::connection::JsonRpcConnectionEvent>,
    _connected: tokio::sync::watch::Sender<bool>,
}

fn initialization_connection() -> (crate::connection::JsonRpcConnection, InitializationPeer) {
    let (outgoing_tx, outgoing) = tokio::sync::mpsc::channel(16);
    let (incoming, incoming_rx) = tokio::sync::mpsc::channel(16);
    let (connected, disconnected_rx) = tokio::sync::watch::channel(false);
    (
        crate::connection::JsonRpcConnection {
            outgoing_tx,
            incoming_rx,
            disconnected_rx,
            task_handles: Vec::new(),
            transport: crate::connection::JsonRpcTransport::Plain,
        },
        InitializationPeer {
            outgoing,
            incoming,
            _connected: connected,
        },
    )
}

impl InitializationPeer {
    async fn next_message(&mut self) -> codex_exec_server_protocol::JSONRPCMessage {
        timeout(Duration::from_secs(1), self.outgoing.recv())
            .await
            .expect("outgoing message deadline")
            .expect("outgoing connection open")
    }

    async fn send_message(&self, message: codex_exec_server_protocol::JSONRPCMessage) {
        timeout(
            Duration::from_secs(1),
            self.incoming
                .send(crate::connection::JsonRpcConnectionEvent::message(message)),
        )
        .await
        .expect("incoming message deadline")
        .expect("incoming connection open");
    }

    async fn initialize_request(&mut self) -> codex_exec_server_protocol::JSONRPCRequest {
        let request = match self.next_message().await {
            codex_exec_server_protocol::JSONRPCMessage::Request(request)
                if request.method == crate::protocol::INITIALIZE_METHOD =>
            {
                request
            }
            other => panic!("expected initialize, got {other:?}"),
        };
        let params: crate::protocol::InitializeParams =
            serde_json::from_value(request.params.clone().expect("initialize parameters"))
                .expect("typed initialize parameters");
        assert!(params.process_exit_observation_v1);
        request
    }

    async fn reply_initialize(
        &self,
        request: codex_exec_server_protocol::JSONRPCRequest,
        confirmed: Option<bool>,
    ) {
        let mut result = serde_json::json!({
            "sessionId": "retained-session", "environmentInfo": null
        });
        if let Some(confirmed) = confirmed {
            result["processExitObservationV1"] = serde_json::json!(confirmed);
        }
        self.send_message(codex_exec_server_protocol::JSONRPCMessage::Response(
            codex_exec_server_protocol::JSONRPCResponse {
                id: request.id,
                result,
            },
        ))
        .await;
    }

    async fn initialized_notification(&mut self) {
        assert!(matches!(self.next_message().await,
            codex_exec_server_protocol::JSONRPCMessage::Notification(notification)
                if notification.method == crate::protocol::INITIALIZED_METHOD
        ));
    }

    fn assert_no_client_message(&mut self) {
        assert!(
            matches!(
                self.outgoing.try_recv(),
                Err(tokio::sync::mpsc::error::TryRecvError::Empty
                    | tokio::sync::mpsc::error::TryRecvError::Disconnected)
            ),
            "a rejected handshake cannot initialize or start a process"
        );
    }

    async fn unconfirmed_legacy_exit_and_reader_barrier(&mut self, process_id: &crate::ProcessId) {
        self.send_message(codex_exec_server_protocol::JSONRPCMessage::Notification(
            codex_exec_server_protocol::JSONRPCNotification {
                method: crate::protocol::EXEC_EXITED_METHOD.to_string(),
                params: Some(
                    serde_json::to_value(crate::protocol::ExecExitedNotification {
                        process_id: process_id.clone(),
                        seq: 1,
                        exit_code: -1,
                        sandbox_denied: None,
                    })
                    .expect("legacy exit notification"),
                ),
            },
        ))
        .await;
        self.send_message(codex_exec_server_protocol::JSONRPCMessage::Notification(
            codex_exec_server_protocol::JSONRPCNotification {
                method: crate::protocol::EXEC_CLOSED_METHOD.to_string(),
                params: Some(
                    serde_json::to_value(crate::protocol::ExecClosedNotification {
                        process_id: process_id.clone(),
                        seq: 2,
                    })
                    .expect("legacy closed notification"),
                ),
            },
        ))
        .await;
        // The reader handles events in order. Its response proves it consumed
        // both earlier notifications before the initialize acknowledgement.
        self.send_message(codex_exec_server_protocol::JSONRPCMessage::Request(
            codex_exec_server_protocol::JSONRPCRequest {
                id: codex_exec_server_protocol::RequestId::Integer(900),
                method: "test/readerBarrier".to_string(),
                params: None,
                trace: None,
            },
        ))
        .await;
        assert!(matches!(self.next_message().await,
            codex_exec_server_protocol::JSONRPCMessage::Error(error)
                if error.id == codex_exec_server_protocol::RequestId::Integer(900)
                    && error.error.code == -32601
        ));
    }
}

async fn acknowledged_initialization_client() -> (ExecServerClient, InitializationPeer) {
    let (connection, mut peer) = initialization_connection();
    let connect = ExecServerClient::connect(
        connection,
        crate::client_api::ExecServerClientConnectOptions::default(),
    );
    let (connected, ()) = tokio::join!(connect, async {
        let request = peer.initialize_request().await;
        peer.reply_initialize(request, Some(true)).await;
        peer.initialized_notification().await;
    });
    (connected.expect("confirmed client"), peer)
}

fn assert_unconfirmed_exit_has_not_changed_owner(
    client: &ExecServerClient,
    session: &super::super::Session,
) {
    let retained = client
        .inner
        .get_observation_route(&session.process_id)
        .expect("original owner remains registered");
    assert!(Arc::ptr_eq(&retained, &session.state));
    let observed = session
        .state
        .ordered_events
        .lock()
        .expect("ordered process state");
    assert_eq!(observed.last_published_seq, 0);
    assert!(!observed.exit_published);
    assert!(!observed.closed_published);
    assert_eq!(observed.exit_code, None);
    assert_eq!(observed.indeterminate, None);
    assert!(observed.failure.is_none());
}

#[tokio::test]
async fn missing_or_false_process_acknowledgement_never_returns_a_start_capable_client() {
    for confirmed in [None, Some(false)] {
        let (connection, mut peer) = initialization_connection();
        let connect = ExecServerClient::connect(
            connection,
            crate::client_api::ExecServerClientConnectOptions::default(),
        );
        let (result, ()) = tokio::join!(connect, async {
            let request = peer.initialize_request().await;
            peer.reply_initialize(request, confirmed).await;
        });
        assert!(matches!(result, Err(ExecServerError::Protocol(message))
            if message == "exec-server did not confirm processExitObservationV1"));
        peer.assert_no_client_message();
    }
}

#[tokio::test]
async fn rejected_resume_cannot_publish_early_legacy_exit_or_release_the_original_owner() {
    let (client, _original_peer) = acknowledged_initialization_client().await;
    let process_id = crate::ProcessId::from("retained-process");
    let session = client
        .register_session(&process_id)
        .await
        .expect("original process route");
    let (connection, mut peer) = initialization_connection();
    let (rpc_client, events_rx) = RpcClient::new(connection);
    let rpc_client = Arc::new(rpc_client);
    let confirmed = client.spawn_rpc_reader(&rpc_client, events_rx);
    let options = crate::client_api::ExecServerClientConnectOptions {
        resume_session_id: Some("retained-session".to_string()),
        ..Default::default()
    };
    let initialize = client.initialize_rpc(&rpc_client, options, &confirmed);
    let (result, ()) = tokio::join!(initialize, async {
        let request = peer.initialize_request().await;
        peer.unconfirmed_legacy_exit_and_reader_barrier(&process_id)
            .await;
        assert_unconfirmed_exit_has_not_changed_owner(&client, &session);
        peer.reply_initialize(request, None).await;
    });
    assert!(matches!(result, Err(ExecServerError::Protocol(message))
        if message == "exec-server did not confirm processExitObservationV1"));
    assert!(!confirmed.load(Ordering::Acquire));
    assert_unconfirmed_exit_has_not_changed_owner(&client, &session);
    peer.assert_no_client_message();
}

#[tokio::test]
async fn confirmed_resume_recovers_retained_history_after_draining_unconfirmed_notifications() {
    let (client, _original_peer) = acknowledged_initialization_client().await;
    let process_id = crate::ProcessId::from("retained-process");
    let session = client
        .register_session(&process_id)
        .await
        .expect("original process route");
    let mut events = session.subscribe_events();
    let (connection, mut peer) = initialization_connection();
    let (rpc_client, events_rx) = RpcClient::new(connection);
    let rpc_client = Arc::new(rpc_client);
    let confirmed = client.spawn_rpc_reader(&rpc_client, events_rx);
    let options = crate::client_api::ExecServerClientConnectOptions {
        resume_session_id: Some("retained-session".to_string()),
        ..Default::default()
    };
    let (result, ()) = tokio::join!(
        client.initialize_rpc(&rpc_client, options, &confirmed),
        async {
            let request = peer.initialize_request().await;
            peer.unconfirmed_legacy_exit_and_reader_barrier(&process_id)
                .await;
            assert_unconfirmed_exit_has_not_changed_owner(&client, &session);
            peer.reply_initialize(request, Some(true)).await;
            peer.initialized_notification().await;
        }
    );
    result.expect("matching acknowledgement");
    assert!(confirmed.load(Ordering::Acquire));
    let output = ProcessOutputChunk {
        seq: 1,
        stream: ExecOutputStream::Stdout,
        chunk: b"retained output".to_vec().into(),
    };
    let (recovered, ()) = tokio::join!(client.inner.recover_processes(&rpc_client), async {
        let request = match peer.next_message().await {
            codex_exec_server_protocol::JSONRPCMessage::Request(request)
                if request.method == EXEC_READ_METHOD =>
            {
                request
            }
            other => panic!("expected retained read, got {other:?}"),
        };
        let params: ReadParams =
            serde_json::from_value(request.params.expect("read parameters")).expect("typed read");
        assert_eq!(params.process_id, process_id);
        assert_eq!(params.after_seq, Some(0));
        peer.send_message(codex_exec_server_protocol::JSONRPCMessage::Response(
            codex_exec_server_protocol::JSONRPCResponse {
                id: request.id,
                result: serde_json::to_value(ReadResponse {
                    chunks: vec![output.clone()],
                    next_seq: 4,
                    exited: true,
                    exit_code: Some(0),
                    closed: true,
                    failure: None,
                    indeterminate: None,
                    sandbox_denied: false,
                })
                .expect("retained known-exit response"),
            },
        ))
        .await;
    });
    recovered.expect("retained history recovered");
    for expected in [
        ExecProcessEvent::Output(output),
        ExecProcessEvent::Exited {
            seq: 2,
            exit_code: 0,
            sandbox_denied: Some(false),
        },
        ExecProcessEvent::Closed { seq: 3 },
    ] {
        assert_eq!(
            timeout(Duration::from_secs(1), events.recv())
                .await
                .expect("event deadline")
                .expect("retained event"),
            expected
        );
    }
    assert!(
        client.inner.get_observation_route(&process_id).is_none(),
        "the real retained close releases the route"
    );
}

impl InitializationPeer {
    async fn process_request(
        &mut self,
        method: &str,
        process_id: &crate::ProcessId,
    ) -> codex_exec_server_protocol::JSONRPCRequest {
        let request = match self.next_message().await {
            codex_exec_server_protocol::JSONRPCMessage::Request(request)
                if request.method == method =>
            {
                request
            }
            other => panic!("expected {method}, got {other:?}"),
        };
        assert_eq!(
            request
                .params
                .as_ref()
                .and_then(|params| params.get("processId")),
            Some(&serde_json::json!(process_id))
        );
        request
    }

    async fn reply_value(
        &self,
        request: codex_exec_server_protocol::JSONRPCRequest,
        result: serde_json::Value,
    ) {
        self.send_message(codex_exec_server_protocol::JSONRPCMessage::Response(
            codex_exec_server_protocol::JSONRPCResponse {
                id: request.id,
                result,
            },
        ))
        .await;
    }
}

fn assert_same_route(
    client: &ExecServerClient,
    process_id: &crate::ProcessId,
    expected: &Arc<SessionState>,
) {
    let current = client
        .inner
        .get_observation_route(process_id)
        .expect("original route must remain registered");
    assert!(Arc::ptr_eq(&current, expected));
}

#[tokio::test]
async fn recovery_error_and_cleanup_ack_retain_owner_until_a_real_terminal_read() {
    for running in [true, false] {
        let (client, mut peer) = acknowledged_initialization_client().await;
        let process_id = crate::ProcessId::from("replay-gap-owner");
        let session = client.register_session(&process_id).await.expect("owner");
        let original = Arc::clone(&session.state);
        let mut events = session.subscribe_events();
        let rpc_client = client
            .rpc_client_without_recovery()
            .expect("same connection");
        let (recovered, ()) = tokio::join!(client.inner.recover_processes(&rpc_client), async {
            let read = peer.process_request(EXEC_READ_METHOD, &process_id).await;
            let params: ReadParams =
                serde_json::from_value(read.params.clone().expect("read params")).expect("read");
            assert_eq!(params.after_seq, Some(0));
            peer.reply_value(
                read,
                serde_json::to_value(ReadResponse {
                    chunks: Vec::new(),
                    next_seq: 4,
                    exited: false,
                    exit_code: None,
                    closed: false,
                    failure: None,
                    indeterminate: None,
                    sandbox_denied: false,
                })
                .expect("gap response"),
            )
            .await;
            let terminate = peer
                .process_request(EXEC_TERMINATE_METHOD, &process_id)
                .await;
            assert_same_route(&client, &process_id, &original);
            peer.reply_value(
                terminate,
                serde_json::to_value(TerminateResponse { running }).expect("cleanup ACK"),
            )
            .await;
        });
        recovered.expect("per-process failure does not discard the connection");
        assert_same_route(&client, &process_id, &original);
        let unknown = original.failed_response().expect("diagnostic remains");
        assert!(!unknown.exited);
        assert!(!unknown.closed);
        assert_eq!(unknown.exit_code, None);
        assert!(
            unknown.failure.as_deref().is_some_and(|message| {
                message.contains("process events are no longer retained")
            })
        );
        assert!(matches!(
            timeout(Duration::from_secs(1), events.recv())
                .await
                .expect("failure deadline")
                .expect("failure event"),
            ExecProcessEvent::Failed(_)
        ));

        // The old failure must not short-circuit this actual read RPC.
        let (read, ()) = tokio::join!(
            session.read(
                /*after_seq*/ Some(0),
                /*max_bytes*/ None,
                /*wait_ms*/ Some(0)
            ),
            async {
                let request = peer.process_request(EXEC_READ_METHOD, &process_id).await;
                assert_same_route(&client, &process_id, &original);
                peer.reply_value(
                    request,
                    serde_json::to_value(ReadResponse {
                        chunks: Vec::new(),
                        next_seq: 9,
                        exited: true,
                        exit_code: Some(17),
                        closed: true,
                        failure: None,
                        indeterminate: None,
                        sandbox_denied: true,
                    })
                    .expect("actual terminal response"),
                )
                .await;
            }
        );
        let read = read.expect("same-owner retained read");
        assert!(read.exited);
        assert!(read.closed);
        assert_eq!(read.exit_code, Some(17));
        assert_eq!(read.failure, unknown.failure);
        assert!(read.sandbox_denied);
        assert!(client.inner.get_observation_route(&process_id).is_none());
        let final_snapshot = original
            .failed_response()
            .expect("diagnostic is not cleared");
        assert_eq!(final_snapshot.exit_code, Some(17));
        assert!(final_snapshot.closed);
        assert_eq!(final_snapshot.failure, read.failure);
        assert_eq!(
            original.last_published_seq(),
            0,
            "observing terminal facts must not invent the missing output history"
        );
    }
}

#[tokio::test]
async fn failed_recovery_still_publishes_a_later_complete_real_history() {
    let state = SessionState::new(/*recoverable*/ true);
    let mut events = state.subscribe_events();
    state.set_failure("original replay failure".to_string());
    let output = ProcessOutputChunk {
        seq: 1,
        stream: ExecOutputStream::Stdout,
        chunk: b"real retained output".to_vec().into(),
    };
    assert!(
        state
            .recover_events(ReadResponse {
                chunks: vec![output.clone()],
                next_seq: 4,
                exited: true,
                exit_code: Some(-1),
                closed: true,
                failure: None,
                indeterminate: None,
                sandbox_denied: false,
            })
            .expect("later complete retained history")
    );
    for expected in [
        ExecProcessEvent::Failed("original replay failure".to_string()),
        ExecProcessEvent::Output(output),
        ExecProcessEvent::Exited {
            seq: 2,
            exit_code: -1,
            sandbox_denied: Some(false),
        },
        ExecProcessEvent::Closed { seq: 3 },
    ] {
        assert_eq!(
            timeout(Duration::from_secs(1), events.recv())
                .await
                .expect("event deadline")
                .expect("actual event"),
            expected
        );
    }
    let snapshot = state.failed_response().expect("original diagnostic");
    assert_eq!(snapshot.failure.as_deref(), Some("original replay failure"));
    assert_eq!(snapshot.exit_code, Some(-1));
    assert!(snapshot.closed);
    assert_eq!(state.last_published_seq(), 3);
}

#[tokio::test]
async fn notification_conflict_keeps_route_and_accepts_later_true_exit_and_close() {
    let (client, _peer) = acknowledged_initialization_client().await;
    let process_id = crate::ProcessId::from("notification-conflict-owner");
    let session = client.register_session(&process_id).await.expect("owner");
    let original = Arc::clone(&session.state);
    let mut events = session.subscribe_events();
    for chunk in [b"first".to_vec(), b"conflicting".to_vec()] {
        super::super::handle_server_notification(
            &client.inner,
            codex_exec_server_protocol::JSONRPCNotification {
                method: EXEC_OUTPUT_DELTA_METHOD.to_string(),
                params: Some(
                    serde_json::to_value(crate::protocol::ExecOutputDeltaNotification {
                        process_id: process_id.clone(),
                        seq: 2,
                        stream: ExecOutputStream::Stdout,
                        chunk: chunk.into(),
                    })
                    .expect("output notification"),
                ),
            },
        )
        .await
        .expect("notification dispatch");
    }
    assert_same_route(&client, &process_id, &original);
    let diagnostic = original.failed_response().expect("sequence conflict");
    assert!(!diagnostic.exited);
    assert!(!diagnostic.closed);
    for notification in [
        codex_exec_server_protocol::JSONRPCNotification {
            method: EXEC_EXITED_METHOD.to_string(),
            params: Some(
                serde_json::to_value(crate::protocol::ExecExitedNotification {
                    process_id: process_id.clone(),
                    seq: 1,
                    exit_code: 0,
                    sandbox_denied: Some(false),
                })
                .expect("actual exit"),
            ),
        },
        codex_exec_server_protocol::JSONRPCNotification {
            method: EXEC_CLOSED_METHOD.to_string(),
            params: Some(
                serde_json::to_value(crate::protocol::ExecClosedNotification {
                    process_id: process_id.clone(),
                    seq: 2,
                })
                .expect("actual close"),
            ),
        },
    ] {
        super::super::handle_server_notification(&client.inner, notification)
            .await
            .expect("actual lifecycle dispatch");
    }
    let observed = original.failed_response().expect("retained diagnostic");
    assert_eq!(observed.failure, diagnostic.failure);
    assert_eq!(observed.exit_code, Some(0));
    assert!(observed.closed);
    assert!(client.inner.get_observation_route(&process_id).is_none());
    for expected in [
        ExecProcessEvent::Failed(diagnostic.failure.expect("failure message")),
        ExecProcessEvent::Exited {
            seq: 1,
            exit_code: 0,
            sandbox_denied: Some(false),
        },
        ExecProcessEvent::Closed { seq: 2 },
    ] {
        assert_eq!(
            timeout(Duration::from_secs(1), events.recv())
                .await
                .expect("event deadline")
                .expect("retained event"),
            expected
        );
    }
}

#[tokio::test]
async fn connection_failure_and_unregister_do_not_drain_unknown_owners() {
    let (client, _peer) = acknowledged_initialization_client().await;
    let process_id = crate::ProcessId::from("connection-failure-owner");
    let session = client.register_session(&process_id).await.expect("owner");
    let original = Arc::clone(&session.state);
    super::super::fail_all_sessions(&client.inner, "transport failed".to_string());
    assert_same_route(&client, &process_id, &original);
    session.unregister().await;
    assert_same_route(&client, &process_id, &original);
    let response = original.failed_response().expect("failure response");
    assert_eq!(response.failure.as_deref(), Some("transport failed"));
    assert!(!response.exited);
    assert!(!response.closed);
    assert_eq!(response.exit_code, None);
    assert!(original.network_policy.cancelled.is_cancelled());
    assert!(original.network_policy.controller.load_full().is_none());
}

fn fresh_uninitialized_client(
    connection: crate::connection::JsonRpcConnection,
) -> (ExecServerClient, Arc<RpcClient>, Arc<AtomicBool>) {
    let (rpc_client, events_rx) = RpcClient::new(connection);
    let rpc_client = Arc::new(rpc_client);
    let (connection_changed, _changed) = tokio::sync::watch::channel(());
    let client = ExecServerClient {
        inner: Arc::new(super::super::Inner {
            connection: std::sync::Mutex::new(super::super::ConnectionState {
                status: super::super::ConnectionStatus::Connected(Arc::clone(&rpc_client)),
                active_process_starts: 0,
                environment_connection_state_tx: tokio::sync::watch::channel(
                    crate::environment::EnvironmentConnectionState::Connected,
                )
                .0,
            }),
            connection_changed,
            sessions: arc_swap::ArcSwap::from_pointee(std::collections::HashMap::new()),
            sessions_write_lock: std::sync::Mutex::new(()),
            http_body_streams: arc_swap::ArcSwap::from_pointee(std::collections::HashMap::new()),
            http_body_stream_failures: arc_swap::ArcSwap::from_pointee(
                std::collections::HashMap::new(),
            ),
            http_body_streams_write_lock: tokio::sync::Mutex::new(()),
            http_body_stream_byte_budget: Arc::new(tokio::sync::Semaphore::new(
                super::super::MAX_QUEUED_HTTP_BODY_BYTES,
            )),
            http_body_stream_next_id: std::sync::atomic::AtomicU64::new(1),
            rpc_inbound_request_slots: Arc::new(tokio::sync::Semaphore::new(
                super::super::MAX_IN_FLIGHT_SERVER_CALLS,
            )),
            session_id: std::sync::OnceLock::new(),
            environment_info: tokio::sync::OnceCell::new(),
            reconnect_strategy: None,
        }),
        recovery_policy: super::super::RecoveryPolicy::Wait,
    };
    let confirmed = client.spawn_rpc_reader(&rpc_client, events_rx);
    (client, rpc_client, confirmed)
}

#[tokio::test]
async fn fresh_explicit_resume_checks_requested_id_before_state_or_reader_confirmation() {
    let (connection, mut peer) = initialization_connection();
    let (client, rpc_client, confirmed) = fresh_uninitialized_client(connection);
    assert_eq!(client.session_id(), None);
    assert!(!confirmed.load(Ordering::Acquire));
    let process_id = crate::ProcessId::from("fresh-retained-process");
    let session = client
        .register_session(&process_id)
        .await
        .expect("original route");
    let options = crate::client_api::ExecServerClientConnectOptions {
        resume_session_id: Some("requested-original-session".to_string()),
        ..Default::default()
    };
    let (result, ()) = tokio::join!(
        client.initialize_rpc(&rpc_client, options, &confirmed),
        async {
            let request = peer.initialize_request().await;
            assert_eq!(
                request
                    .params
                    .as_ref()
                    .and_then(|params| params.get("resumeSessionId")),
                Some(&serde_json::json!("requested-original-session"))
            );
            peer.unconfirmed_legacy_exit_and_reader_barrier(&process_id)
                .await;
            assert_unconfirmed_exit_has_not_changed_owner(&client, &session);
            peer.reply_value(
                request,
                serde_json::json!({
                    "sessionId": "different-session",
                    "processExitObservationV1": true,
                    "environmentInfo": null
                }),
            )
            .await;
        }
    );
    assert!(matches!(result, Err(ExecServerError::Protocol(message))
        if message.contains("expected requested-original-session")));
    assert_eq!(client.session_id(), None);
    assert!(!confirmed.load(Ordering::Acquire));
    assert_unconfirmed_exit_has_not_changed_owner(&client, &session);
    peer.assert_no_client_message();

    // The public construction path must also refuse the wrong original session.
    let (connection, mut peer) = initialization_connection();
    let connect = ExecServerClient::connect(
        connection,
        crate::client_api::ExecServerClientConnectOptions {
            resume_session_id: Some("requested-original-session".to_string()),
            ..Default::default()
        },
    );
    let (result, ()) = tokio::join!(connect, async {
        let request = peer.initialize_request().await;
        peer.reply_value(
            request,
            serde_json::json!({
                "sessionId": "different-session",
                "processExitObservationV1": true,
                "environmentInfo": null
            }),
        )
        .await;
    });
    assert!(matches!(result, Err(ExecServerError::Protocol(message))
        if message.contains("expected requested-original-session")));
    peer.assert_no_client_message();
}

fn retained_start_params(process_id: crate::ProcessId) -> crate::protocol::ExecParams {
    crate::protocol::ExecParams {
        process_id,
        argv: vec!["true".to_string()],
        cwd: codex_utils_path_uri::PathUri::from_host_native_path(
            std::env::current_dir().expect("fixture cwd"),
        )
        .expect("fixture cwd URI"),
        env_policy: None,
        shell_snapshot: None,
        env: std::collections::HashMap::new(),
        tty: false,
        pipe_stdin: false,
        arg0: None,
        sandbox: None,
        enforce_managed_network: false,
        managed_network: None,
        network_proxy: None,
    }
}

#[tokio::test]
async fn process_start_error_does_not_claim_that_no_child_was_created() {
    let (client, mut peer) = acknowledged_initialization_client().await;
    let process_id = crate::ProcessId::from("start-error-owner");
    let (result, original) = tokio::join!(
        client.start_process(
            retained_start_params(process_id.clone()),
            /*network_policy_decider*/ None
        ),
        async {
            let request = peer
                .process_request(crate::protocol::EXEC_METHOD, &process_id)
                .await;
            let original = client
                .inner
                .get_session(&process_id)
                .expect("registered before RPC");
            peer.send_message(
                serde_json::from_value(serde_json::json!({
                    "id": request.id,
                    "error": {
                        "code": -32600,
                        "message": "process start was cancelled"
                    }
                }))
                .expect("actual error response"),
            )
            .await;
            original
        }
    );
    assert!(matches!(
        result,
        Err(ExecServerError::Server { code: -32600, .. })
    ));
    assert_same_route(&client, &process_id, &original);
    assert!(original.recoverable.load(Ordering::Acquire));
    let response = original.failed_response().expect("start failure");
    assert!(!response.exited);
    assert!(!response.closed);
    assert_eq!(response.exit_code, None);
    assert!(
        response
            .failure
            .as_deref()
            .is_some_and(|message| { message.contains("process start was cancelled") })
    );
    peer.assert_no_client_message();
}

#[tokio::test]
async fn cancelled_start_guard_and_cleanup_ack_do_not_unregister_unknown_owner() {
    let (client, mut peer) = acknowledged_initialization_client().await;
    let process_id = crate::ProcessId::from("cancelled-start-owner");
    let session = client
        .register_session(&process_id)
        .await
        .expect("original owner");
    let original = Arc::clone(&session.state);
    drop(super::super::PendingProcessStartSession {
        inner: Arc::clone(&client.inner),
        process_id: process_id.clone(),
        state: Arc::clone(&original),
        armed: true,
    });
    assert_same_route(&client, &process_id, &original);
    let ((), ()) = tokio::join!(
        super::super::cleanup_process_start(&client, &process_id, &original),
        async {
            let request = peer
                .process_request(EXEC_TERMINATE_METHOD, &process_id)
                .await;
            assert_same_route(&client, &process_id, &original);
            peer.reply_value(request, serde_json::json!({ "running": false }))
                .await;
        }
    );
    assert_same_route(&client, &process_id, &original);
    assert!(original.recoverable.load(Ordering::Acquire));
    assert!(original.network_policy.cancelled.is_cancelled());
    let snapshot = original.synthesized_failure("caller abandoned start".to_string());
    assert!(!snapshot.exited);
    assert!(!snapshot.closed);
    assert_eq!(snapshot.exit_code, None);
}

#[tokio::test]
async fn contradictory_terminal_read_cannot_release_a_failed_original_route() {
    let (client, mut peer) = acknowledged_initialization_client().await;
    let process_id = crate::ProcessId::from("terminal-conflict-owner");
    let session = client
        .register_session(&process_id)
        .await
        .expect("original owner");
    let original = Arc::clone(&session.state);
    original
        .publish_ordered_event(ExecProcessEvent::Exited {
            seq: 1,
            exit_code: 7,
            sandbox_denied: Some(false),
        })
        .expect("real original exit");
    original.set_failure("tail replay failed".to_string());
    for (reported_code, accepted) in [(8, false), (7, true)] {
        let (result, ()) = tokio::join!(
            session.read(
                /*after_seq*/ Some(1),
                /*max_bytes*/ None,
                /*wait_ms*/ Some(0)
            ),
            async {
                let request = peer.process_request(EXEC_READ_METHOD, &process_id).await;
                peer.reply_value(
                    request,
                    serde_json::to_value(ReadResponse {
                        chunks: Vec::new(),
                        next_seq: 3,
                        exited: true,
                        exit_code: Some(reported_code),
                        closed: true,
                        failure: None,
                        indeterminate: None,
                        sandbox_denied: false,
                    })
                    .expect("retained lifecycle response"),
                )
                .await;
            }
        );
        if accepted {
            let result = result.expect("matching original terminal evidence");
            assert_eq!(result.exit_code, Some(7));
            assert!(result.closed);
            assert_eq!(result.failure.as_deref(), Some("tail replay failed"));
            assert!(client.inner.get_observation_route(&process_id).is_none());
        } else {
            assert!(matches!(result, Err(ExecServerError::Protocol(_))));
            assert_same_route(&client, &process_id, &original);
            let snapshot = original.failed_response().expect("unchanged diagnostic");
            assert_eq!(snapshot.exit_code, Some(7));
            assert!(!snapshot.closed);
            assert_eq!(snapshot.failure.as_deref(), Some("tail replay failed"));
        }
    }
}

#[test]
fn replay_failure_does_not_erase_a_pending_unknown_observation() {
    let state = SessionState::new(/*recoverable*/ true);
    let reason = crate::protocol::ExecIndeterminateReason::ExitObservationLost;
    assert!(
        !state
            .publish_ordered_event(ExecProcessEvent::Indeterminate { seq: 2, reason })
            .expect("retained pending unknown")
    );
    state.set_failure("missing earlier output".to_string());
    let snapshot = state.failed_response().expect("diagnostic");
    assert_eq!(
        snapshot.indeterminate,
        Some(crate::protocol::ExecIndeterminateStatus { seq: 2, reason })
    );
    assert!(!snapshot.exited);
    assert!(!snapshot.closed);
    assert_eq!(snapshot.exit_code, None);
    assert!(
        state
            .publish_ordered_event(ExecProcessEvent::Exited {
                seq: 1,
                exit_code: 0,
                sandbox_denied: Some(false),
            })
            .is_err()
    );
    assert!(
        state
            .retain_read_observation(&ReadResponse {
                chunks: Vec::new(),
                next_seq: 4,
                exited: true,
                exit_code: Some(0),
                closed: true,
                failure: None,
                indeterminate: None,
                sandbox_denied: false,
            })
            .is_err()
    );
    assert!(!state.route_can_close());
    let retained = state.failed_response().expect("unchanged diagnostic");
    assert_eq!(retained.failure, snapshot.failure);
    assert_eq!(retained.indeterminate, snapshot.indeterminate);
    assert_eq!(retained.exit_code, None);
    assert!(!retained.closed);
}

#[tokio::test]
async fn recovery_replay_refusals_keep_real_terminal_facts_without_inventing_events() {
    let cases = [
        (
            "server-failure-terminal",
            -1,
            4,
            Some("retained output was lost"),
            Vec::new(),
        ),
        ("replay-gap-terminal", 17, 9, None, Vec::new()),
        (
            "close-output-conflict-terminal",
            23,
            4,
            None,
            vec![ProcessOutputChunk {
                seq: 3,
                stream: ExecOutputStream::Stdout,
                chunk: b"output occupying the close sequence".to_vec().into(),
            }],
        ),
    ];
    for (label, code, next_seq, server_failure, chunks) in cases {
        let (client, mut peer) = acknowledged_initialization_client().await;
        let process_id = crate::ProcessId::from(label);
        let session = client.register_session(&process_id).await.expect("owner");
        let original = Arc::clone(&session.state);
        let earlier_failure =
            (label == "replay-gap-terminal").then(|| "earlier transport diagnostic".to_string());
        if let Some(message) = earlier_failure.as_ref() {
            original.set_failure(message.clone());
        }
        let rpc_client = client
            .rpc_client_without_recovery()
            .expect("same original connection");
        let (recovered, ()) = tokio::join!(client.inner.recover_processes(&rpc_client), async {
            let read = peer.process_request(EXEC_READ_METHOD, &process_id).await;
            let params: ReadParams =
                serde_json::from_value(read.params.clone().expect("read params")).expect("read");
            assert_eq!(params.after_seq, Some(0));
            peer.reply_value(
                read,
                serde_json::to_value(ReadResponse {
                    chunks,
                    next_seq,
                    exited: true,
                    exit_code: Some(code),
                    closed: true,
                    failure: server_failure.map(str::to_string),
                    indeterminate: None,
                    sandbox_denied: true,
                })
                .expect("actual terminal read with unreplayable output"),
            )
            .await;
            let terminate = peer
                .process_request(EXEC_TERMINATE_METHOD, &process_id)
                .await;
            // The retained read is the terminal evidence. Cleanup has not
            // replied, and the original route is still the same Arc here.
            assert_same_route(&client, &process_id, &original);
            let before_ack = original.failed_response().expect("replay diagnostic");
            assert_eq!(before_ack.exit_code, Some(code));
            assert!(before_ack.exited);
            assert!(before_ack.closed);
            assert!(before_ack.sandbox_denied);
            assert_eq!(original.last_published_seq(), 0);
            peer.reply_value(
                terminate,
                serde_json::to_value(TerminateResponse { running: false }).expect("cleanup ACK"),
            )
            .await;
        });
        recovered.expect("per-process replay failure preserves the connection");
        assert!(client.inner.get_observation_route(&process_id).is_none());
        let retained = original.failed_response().expect("diagnostic retained");
        assert!(retained.exited);
        assert_eq!(retained.exit_code, Some(code));
        assert!(retained.closed);
        assert!(retained.sandbox_denied);
        assert_eq!(
            original.last_published_seq(),
            0,
            "a real terminal fact does not fill missing or conflicting output"
        );
        if let Some(earlier_failure) = earlier_failure {
            assert_eq!(retained.failure, Some(earlier_failure));
        } else {
            let expected = if server_failure.is_some() {
                "process failed while recovering"
            } else {
                "conflicts with recovered output"
            };
            assert!(
                retained
                    .failure
                    .as_deref()
                    .is_some_and(|message| message.contains(expected))
            );
        }
    }
}

#[tokio::test]
async fn recovery_terminal_conflict_keeps_owner_until_a_matching_failed_replay() {
    let (client, mut peer) = acknowledged_initialization_client().await;
    let process_id = crate::ProcessId::from("recovery-terminal-conflict-owner");
    let session = client
        .register_session(&process_id)
        .await
        .expect("original owner");
    let original = Arc::clone(&session.state);
    original
        .publish_ordered_event(ExecProcessEvent::Exited {
            seq: 1,
            exit_code: 7,
            sandbox_denied: Some(false),
        })
        .expect("real original exit");
    original.set_failure("original incomplete tail".to_string());
    let rpc_client = client
        .rpc_client_without_recovery()
        .expect("same original connection");
    for (reported_code, accepted) in [(8, false), (7, true)] {
        let (recovered, ()) = tokio::join!(client.inner.recover_processes(&rpc_client), async {
            let read = peer.process_request(EXEC_READ_METHOD, &process_id).await;
            peer.reply_value(
                read,
                serde_json::to_value(ReadResponse {
                    chunks: Vec::new(),
                    next_seq: 4,
                    exited: true,
                    exit_code: Some(reported_code),
                    closed: true,
                    failure: Some("retained tail unavailable".to_string()),
                    indeterminate: None,
                    sandbox_denied: false,
                })
                .expect("terminal read with original failure"),
            )
            .await;
            let terminate = peer
                .process_request(EXEC_TERMINATE_METHOD, &process_id)
                .await;
            assert_same_route(&client, &process_id, &original);
            let before_ack = original.failed_response().expect("original diagnostic");
            assert_eq!(before_ack.exit_code, Some(7));
            assert_eq!(before_ack.closed, accepted);
            assert_eq!(
                before_ack.failure.as_deref(),
                Some("original incomplete tail")
            );
            peer.reply_value(
                terminate,
                serde_json::to_value(TerminateResponse { running: false }).expect("cleanup ACK"),
            )
            .await;
        });
        recovered.expect("per-process failure preserves the connection");
        let retained = original
            .failed_response()
            .expect("retained original diagnostic");
        assert_eq!(retained.exit_code, Some(7));
        assert_eq!(retained.closed, accepted);
        assert_eq!(
            retained.failure.as_deref(),
            Some("original incomplete tail")
        );
        assert_eq!(original.last_published_seq(), 1);
        if accepted {
            assert!(client.inner.get_observation_route(&process_id).is_none());
        } else {
            assert_same_route(&client, &process_id, &original);
        }
    }
}

#[test]
fn conflicting_replay_retains_only_valid_terminal_facts() {
    for exit_code in [None, Some(23)] {
        let state = SessionState::new(/*recoverable*/ true);
        let error = state
            .recover_events(ReadResponse {
                chunks: vec![ProcessOutputChunk {
                    seq: 1,
                    stream: ExecOutputStream::Stdout,
                    chunk: b"output occupying the close sequence".to_vec().into(),
                }],
                next_seq: 2,
                exited: exit_code.is_some(),
                exit_code,
                closed: true,
                failure: None,
                indeterminate: None,
                sandbox_denied: true,
            })
            .expect_err("conflicting output cannot be replayed");
        assert!(
            error
                .to_string()
                .contains("conflicts with recovered output")
        );
        let snapshot = state.synthesized_failure("replay conflict".to_string());
        assert_eq!(snapshot.exit_code, exit_code);
        assert_eq!(snapshot.exited, exit_code.is_some());
        assert_eq!(snapshot.closed, exit_code.is_some());
        assert_eq!(snapshot.sandbox_denied, exit_code.is_some());
        assert_eq!(state.last_published_seq(), 0);
        let ordered = state
            .ordered_events
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner);
        assert!(ordered.pending.is_empty());
        assert!(!ordered.closed_published);
    }
}

#[tokio::test]
async fn unregistered_owner_routes_late_lifecycle_without_reenabling_policy() {
    let (client, _peer) = acknowledged_initialization_client().await;
    let process_id = crate::ProcessId::from("unregistered-observation-owner");
    let session = client.register_session(&process_id).await.expect("owner");
    let original = Arc::clone(&session.state);
    let mut events = session.subscribe_events();

    session.unregister().await;
    assert!(client.inner.get_session(&process_id).is_none());
    assert_same_route(&client, &process_id, &original);
    assert!(original.network_policy.cancelled.is_cancelled());
    assert!(original.network_policy.controller.load_full().is_none());
    assert!(matches!(
        client.register_session(&process_id).await,
        Err(ExecServerError::Protocol(_))
    ));
    let unknown = original.synthesized_failure("caller unregistered".to_string());
    assert!(!unknown.exited);
    assert!(!unknown.closed);
    assert_eq!(unknown.exit_code, None);

    let output = ProcessOutputChunk {
        seq: 1,
        stream: ExecOutputStream::Stdout,
        chunk: b"actual late output".to_vec().into(),
    };
    let notifications = [
        codex_exec_server_protocol::JSONRPCNotification {
            method: EXEC_OUTPUT_DELTA_METHOD.to_string(),
            params: Some(
                serde_json::to_value(crate::protocol::ExecOutputDeltaNotification {
                    process_id: process_id.clone(),
                    seq: output.seq,
                    stream: output.stream,
                    chunk: output.chunk.clone(),
                })
                .expect("actual output"),
            ),
        },
        codex_exec_server_protocol::JSONRPCNotification {
            method: EXEC_EXITED_METHOD.to_string(),
            params: Some(
                serde_json::to_value(crate::protocol::ExecExitedNotification {
                    process_id: process_id.clone(),
                    seq: 2,
                    exit_code: 7,
                    sandbox_denied: Some(false),
                })
                .expect("actual exit"),
            ),
        },
        codex_exec_server_protocol::JSONRPCNotification {
            method: EXEC_CLOSED_METHOD.to_string(),
            params: Some(
                serde_json::to_value(crate::protocol::ExecClosedNotification {
                    process_id: process_id.clone(),
                    seq: 3,
                })
                .expect("actual close"),
            ),
        },
    ];
    let expected_events = [
        ExecProcessEvent::Output(output),
        ExecProcessEvent::Exited {
            seq: 2,
            exit_code: 7,
            sandbox_denied: Some(false),
        },
        ExecProcessEvent::Closed { seq: 3 },
    ];
    for (notification, expected) in notifications.into_iter().zip(expected_events) {
        super::super::handle_server_notification(&client.inner, notification)
            .await
            .expect("actual lifecycle dispatch");
        assert!(client.inner.get_session(&process_id).is_none());
        assert_eq!(
            timeout(Duration::from_secs(1), events.recv())
                .await
                .expect("event deadline")
                .expect("retained event"),
            expected
        );
        if original.last_published_seq() < 3 {
            assert_same_route(&client, &process_id, &original);
        }
    }
    assert!(client.inner.get_observation_route(&process_id).is_none());
    let terminal = original.synthesized_failure("caller unregistered".to_string());
    assert_eq!(terminal.exit_code, Some(7));
    assert!(terminal.exited);
    assert!(terminal.closed);

    let replacement = client
        .register_session(&process_id)
        .await
        .expect("same ID can be registered after the actual close");
    drop(super::super::PendingProcessStartSession {
        inner: Arc::clone(&client.inner),
        process_id: process_id.clone(),
        state: Arc::clone(&original),
        armed: true,
    });
    let active = client
        .inner
        .get_session(&process_id)
        .expect("stale unregister must retain the replacement");
    assert!(Arc::ptr_eq(&active, &replacement.state));
    assert_same_route(&client, &process_id, &replacement.state);
    assert!(!replacement.state.network_policy.cancelled.is_cancelled());
}
