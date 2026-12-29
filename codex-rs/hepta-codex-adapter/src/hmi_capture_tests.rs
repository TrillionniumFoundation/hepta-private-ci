use super::*;

const CAPTURE_INPUT: &str = "用户 input ✓";
const CAPTURE_REQUEST: &str = "capture:one";

enum CaptureStep {
    Frame(&'static str, Value),
    NewTurn(&'static str),
    Close,
}

struct CaptureFixture {
    connection: HmiConnectionV1,
    peer: tokio::task::JoinHandle<()>,
    release: tokio::sync::oneshot::Sender<()>,
}

fn final_text(turn: &str, id: &str, text: &str) -> CaptureStep {
    CaptureStep::Frame(
        "item/completed",
        json!({"threadId":"thread:test","turnId":turn,"completedAtMs":3,
            "item":{"type":"agentMessage","id":id,"text":text}}),
    )
}

fn text_delta(turn: &str, id: &str, text: &str) -> CaptureStep {
    CaptureStep::Frame(
        "item/agentMessage/delta",
        json!({"threadId":"thread:test","turnId":turn,"itemId":id,"delta":text}),
    )
}

fn terminal_frame(turn: &str, status: &str) -> CaptureStep {
    CaptureStep::Frame(
        "turn/completed",
        json!({"threadId":"thread:test","turn":{"id":turn,"items":[],"status":status,
            "error":if status == "failed" {json!({"message":"observed fixture failure",
                "additionalDetails":null,"codexErrorInfo":null})} else {Value::Null}}}),
    )
}

async fn capture_fixture(actual_input: Option<&str>, steps: Vec<CaptureStep>) -> CaptureFixture {
    let actual_input = actual_input.map(str::to_string);
    let (listener, url) = listener().await;
    let (release, released) = tokio::sync::oneshot::channel();
    let peer = tokio::spawn(async move {
        let mut socket = accept_async(listener.accept().await.unwrap().0)
            .await
            .unwrap();
        initialize(&mut socket).await;
        let request = read(&mut socket).await;
        reply(&mut socket, &request, admission(&request, false)).await;
        let mut observed = request.clone();
        if let Some(text) = actual_input {
            observed["params"]["input"][0]["text"] = json!(text);
        }
        started(&mut socket, &observed).await;
        for step in steps {
            match step {
                CaptureStep::Frame(method, params) => {
                    notification(&mut socket, method, params).await;
                }
                CaptureStep::NewTurn(turn) => {
                    notification(
                        &mut socket,
                        "item/started",
                        json!({
                        "threadId":"thread:test","turnId":turn,"startedAtMs":2,
                        "item":{"type":"userMessage","id":"user:second",
                            "clientId":request["params"]["clientUserMessageId"],
                            "content":request["params"]["input"]}}),
                    )
                    .await;
                }
                CaptureStep::Close => {
                    let _ = socket.close(None).await;
                    return;
                }
            }
        }
        let _ = released.await;
        let _ = socket.close(None).await;
    });
    let connection = HmiConnectionV1::connect(args(&url), binding(), 64, TEST_CONNECTION_DEADLINE)
        .await
        .unwrap();
    connection
        .requests
        .submit_text(
            7,
            1,
            CAPTURE_REQUEST,
            CAPTURE_INPUT,
            ThreadQueueReconcileMode::AllowIfAbsent,
        )
        .await
        .unwrap();
    CaptureFixture {
        connection,
        peer,
        release,
    }
}

async fn observe_terminal(fixture: &mut CaptureFixture) -> HmiEventV1 {
    for _ in 0..64 {
        let event = observe_event(&mut fixture.connection.events, "capture sequence").await;
        if matches!(event.kind, HmiEventKindV1::Terminal { .. }) {
            return event;
        }
    }
    panic!("bounded capture fixture has no terminal event");
}

fn capture(
    fixture: &CaptureFixture,
    terminal: &HmiEventV1,
) -> Result<HmiObservedTextTurnV1, HmiError> {
    fixture.connection.requests.capture_observed_text_turn(
        &terminal.scope,
        CAPTURE_REQUEST,
        CAPTURE_INPUT,
    )
}

async fn close_fixture(fixture: CaptureFixture) {
    let _ = fixture.release.send(());
    fixture.connection.events.shutdown().await.unwrap();
    finish_peer(fixture.peer, "after capture observation").await;
}

fn completed_steps() -> Vec<CaptureStep> {
    vec![
        final_text("turn:test", "answer:test", "完整 answer"),
        terminal_frame("turn:test", "completed"),
    ]
}

#[tokio::test]
async fn actual_socket_capture_preserves_full_items_and_input_identity() {
    let mut fixture = capture_fixture(
        None,
        vec![
            text_delta("turn:test", "answer:a", "partial"),
            final_text("turn:test", "answer:a", "答案 α"),
            final_text("turn:test", "answer:b", "答案 β"),
            terminal_frame("turn:test", "completed"),
        ],
    )
    .await;
    let start = observe_event(&mut fixture.connection.events, "capture start").await;
    assert!(capture(&fixture, &start).is_err());
    let terminal = observe_terminal(&mut fixture).await;
    let first = capture(&fixture, &terminal).unwrap();
    let second = capture(&fixture, &terminal).unwrap();
    assert_eq!(first, second);
    assert_eq!(first.submitted_text(), CAPTURE_INPUT);
    assert_eq!(first.output_text(), "答案 α\n答案 β");
    assert_eq!(first.items().len(), 2);
    assert_eq!(first.items()[0].item_id(), "answer:a");
    assert_eq!(first.items()[0].text(), "答案 α");
    assert_eq!(first.scope(), &terminal.scope);
    assert_eq!(first.binding(), &binding());
    let (_, expected_digest) = text_input_and_digest(CAPTURE_INPUT).unwrap();
    assert_eq!(first.input_payload_sha256(), expected_digest);
    assert_eq!(first.origin_id(), second.origin_id());
    assert_eq!(first.content_digest(), second.content_digest());
    assert_eq!(first.observation_digest(), second.observation_digest());
    let raw = serde_json::to_value(&first).unwrap();
    assert_eq!(raw["schema"], "hepta.hmi.observed-text-turn.v1");
    assert_eq!(raw["submittedText"], CAPTURE_INPUT);
    assert_eq!(raw["originId"], first.origin_id().to_string());
    assert_eq!(raw["contentDigest"], first.content_digest().to_string());
    assert_eq!(
        raw["observationDigest"],
        first.observation_digest().to_string()
    );
    assert!(raw.get("propensity").is_none());
    assert!(raw.get("reward").is_none());
    assert_eq!(
        fixture.connection.requests.capture_observed_text_turn(
            &terminal.scope,
            CAPTURE_REQUEST,
            "different input"
        ),
        Err(HmiError::Identity)
    );
    assert_eq!(
        fixture.connection.requests.capture_observed_text_turn(
            &terminal.scope,
            "different-request",
            CAPTURE_INPUT
        ),
        Err(HmiError::Identity)
    );
    close_fixture(fixture).await;
}

#[tokio::test]
async fn completed_with_only_deltas_is_not_a_complete_text_observation() {
    let mut fixture = capture_fixture(
        None,
        vec![
            text_delta("turn:test", "answer:test", "unfinished"),
            terminal_frame("turn:test", "completed"),
        ],
    )
    .await;
    let terminal = observe_terminal(&mut fixture).await;
    assert_eq!(
        capture(&fixture, &terminal),
        Err(HmiError::Invalid("complete final text items required"))
    );
    close_fixture(fixture).await;
}

#[tokio::test]
async fn a_delta_after_final_needs_an_actual_replacement_final() {
    for replacement in [false, true] {
        let mut steps = vec![
            final_text("turn:test", "answer:test", "old"),
            text_delta("turn:test", "answer:test", " delta"),
        ];
        if replacement {
            steps.push(final_text("turn:test", "answer:test", "replacement"));
        }
        steps.push(terminal_frame("turn:test", "completed"));
        let mut fixture = capture_fixture(None, steps).await;
        let terminal = observe_terminal(&mut fixture).await;
        let result = capture(&fixture, &terminal);
        if replacement {
            assert_eq!(result.unwrap().output_text(), "replacement");
        } else {
            assert_eq!(
                result,
                Err(HmiError::Invalid("complete final text items required"))
            );
        }
        close_fixture(fixture).await;
    }
}

#[tokio::test]
async fn actual_user_message_must_match_the_admitted_input() {
    let mut fixture = capture_fixture(Some("server observed other input"), completed_steps()).await;
    let terminal = observe_terminal(&mut fixture).await;
    assert_eq!(capture(&fixture, &terminal), Err(HmiError::Identity));
    close_fixture(fixture).await;
}

#[tokio::test]
async fn one_request_observed_in_two_turns_cannot_mix_text() {
    let mut fixture = capture_fixture(
        None,
        vec![
            final_text("turn:test", "answer:first", "first turn"),
            CaptureStep::NewTurn("turn:other"),
            final_text("turn:other", "answer:second", "second turn"),
            terminal_frame("turn:other", "completed"),
        ],
    )
    .await;
    let terminal = observe_terminal(&mut fixture).await;
    assert_eq!(terminal.scope.turn_id.as_deref(), Some("turn:other"));
    assert_eq!(capture(&fixture, &terminal), Err(HmiError::Identity));
    close_fixture(fixture).await;
}

#[tokio::test]
async fn physical_failure_interruption_and_disconnect_do_not_supply_success() {
    for status in ["failed", "interrupted", "disconnect"] {
        let mut steps = vec![final_text("turn:test", "answer:test", "retained answer")];
        if status == "disconnect" {
            steps.push(CaptureStep::Close);
        } else {
            steps.push(terminal_frame("turn:test", status));
        }
        let mut fixture = capture_fixture(None, steps).await;
        let terminal = observe_terminal(&mut fixture).await;
        assert!(capture(&fixture, &terminal).is_err());
        let HmiEventKindV1::Terminal { outcome } = &terminal.kind else {
            panic!("terminal fixture");
        };
        assert_eq!(outcome.generated_text, "retained answer");
        assert_ne!(outcome.status, HmiTerminalStatusV1::Completed);
        close_fixture(fixture).await;
    }
}

#[tokio::test]
async fn current_output_and_owner_fences_prevent_new_capture() {
    for revoke_owner in [false, true] {
        let mut fixture = capture_fixture(None, completed_steps()).await;
        let terminal = observe_terminal(&mut fixture).await;
        let original = capture(&fixture, &terminal).unwrap();
        if revoke_owner {
            fixture.connection.requests.revoke().await.unwrap();
        } else {
            fixture.connection.requests.stop_output(7).unwrap();
        }
        assert_eq!(capture(&fixture, &terminal), Err(HmiError::Fenced));
        assert_eq!(original.output_text(), "完整 answer");
        close_fixture(fixture).await;
    }
}

#[tokio::test]
async fn caller_scope_and_public_event_text_cannot_replace_private_observation() {
    let mut fixture = capture_fixture(None, completed_steps()).await;
    let terminal = observe_terminal(&mut fixture).await;
    let original = capture(&fixture, &terminal).unwrap();
    for index in 0..5 {
        let mut forged = terminal.clone();
        match index {
            0 => forged.scope.connection_id += 1,
            1 => forged.scope.output_epoch += 1,
            2 => forged.scope.turn_id = None,
            3 => forged.scope.principal_id = "someone-else".into(),
            _ => forged.scope.organ_generation += 1,
        }
        assert_eq!(capture(&fixture, &forged), Err(HmiError::Fenced));
    }
    let mut public_copy = terminal.clone();
    public_copy.kind = HmiEventKindV1::Terminal {
        outcome: HmiTerminalV1 {
            status: HmiTerminalStatusV1::Completed,
            generated_text: "caller invented text".into(),
            error: None,
        },
    };
    assert_eq!(capture(&fixture, &public_copy).unwrap(), original);
    close_fixture(fixture).await;
}

#[tokio::test]
async fn a_new_submission_clears_the_previous_final_item_evidence() {
    let (listener, url) = listener().await;
    let (release, released) = tokio::sync::oneshot::channel();
    let peer = tokio::spawn(async move {
        let mut socket = accept_async(listener.accept().await.unwrap().0)
            .await
            .unwrap();
        initialize(&mut socket).await;
        for index in 0..2 {
            let request = read(&mut socket).await;
            reply(&mut socket, &request, admission(&request, false)).await;
            started(&mut socket, &request).await;
            if index == 0 {
                let CaptureStep::Frame(method, params) =
                    final_text("turn:test", "answer:test", "old completed answer")
                else {
                    unreachable!()
                };
                notification(&mut socket, method, params).await;
            } else {
                delta(&mut socket, "thread:test", "new incomplete answer").await;
            }
            completed(&mut socket, "completed").await;
        }
        let _ = released.await;
        let _ = socket.close(None).await;
    });
    let connection = HmiConnectionV1::connect(args(&url), binding(), 64, TEST_CONNECTION_DEADLINE)
        .await
        .unwrap();
    let mut fixture = CaptureFixture {
        connection,
        peer,
        release,
    };
    for index in 0..2 {
        let request = if index == 0 {
            "reset:first"
        } else {
            "reset:second"
        };
        fixture
            .connection
            .requests
            .submit_text(
                7,
                index + 1,
                request,
                CAPTURE_INPUT,
                ThreadQueueReconcileMode::AllowIfAbsent,
            )
            .await
            .unwrap();
        let terminal = observe_terminal(&mut fixture).await;
        let result = fixture.connection.requests.capture_observed_text_turn(
            &terminal.scope,
            request,
            CAPTURE_INPUT,
        );
        if index == 0 {
            assert_eq!(result.unwrap().output_text(), "old completed answer");
        } else {
            assert_eq!(
                result,
                Err(HmiError::Invalid("complete final text items required"))
            );
        }
    }
    close_fixture(fixture).await;
}

#[tokio::test]
async fn a_started_only_agent_message_prevents_complete_capture_until_final() {
    for finishes_second in [false, true] {
        let mut steps = vec![
            final_text("turn:test", "answer:first", "first complete answer"),
            CaptureStep::Frame(
                "item/started",
                json!({
                "threadId":"thread:test","turnId":"turn:test","startedAtMs":2,
                "item":{"type":"agentMessage","id":"answer:second","text":""}}),
            ),
        ];
        if finishes_second {
            steps.push(final_text(
                "turn:test",
                "answer:second",
                "second complete answer",
            ));
        }
        steps.push(terminal_frame("turn:test", "completed"));
        let mut fixture = capture_fixture(None, steps).await;
        let terminal = observe_terminal(&mut fixture).await;
        let result = capture(&fixture, &terminal);
        if finishes_second {
            let captured = result.unwrap();
            assert_eq!(captured.items().len(), 2);
            assert_eq!(
                captured.output_text(),
                "first complete answer\nsecond complete answer"
            );
        } else {
            assert_eq!(
                result,
                Err(HmiError::Invalid("complete final text items required"))
            );
        }
        close_fixture(fixture).await;
    }
}
