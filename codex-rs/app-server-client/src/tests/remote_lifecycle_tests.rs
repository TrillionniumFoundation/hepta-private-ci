use super::*;
use codex_app_server_protocol::JSONRPCNotification;
use pretty_assertions::assert_eq;
use std::io::ErrorKind;

#[tokio::test]
async fn malformed_lifecycle_notification_terminates_stream_and_fences_pending_requests() {
    for method in [
        "turn/started",
        "item/started",
        "item/completed",
        "turn/completed",
    ] {
        let websocket_url = start_test_remote_server(move |mut websocket| async move {
            expect_remote_initialize(&mut websocket).await;
            let JSONRPCMessage::Request(_) = read_websocket_message(&mut websocket).await else {
                panic!("expected a pending request before the protocol failure");
            };
            write_websocket_message(
                &mut websocket,
                JSONRPCMessage::Notification(JSONRPCNotification {
                    method: method.to_string(),
                    params: Some(serde_json::json!({"private":"payload-must-not-leak"})),
                }),
            )
            .await;
            // A later valid terminal must never make this same stream healthy.
            let later =
                serde_json::to_value(turn_completed_notification()).expect("valid terminal");
            let _ = websocket
                .send(Message::Text(later.to_string().into()))
                .await;
        })
        .await;
        let mut client = RemoteAppServerClient::connect_with_bounded_events(
            test_remote_connect_args(websocket_url),
            /*event_channel_capacity*/ 8,
        )
        .await
        .expect("initialized client");
        let handle = client.request_handle();
        let pending = tokio::spawn(async move {
            handle
                .request(ClientRequest::ThreadStart {
                    request_id: RequestId::Integer(77),
                    params: ThreadStartParams::default(),
                })
                .await
        });
        let event = timeout(Duration::from_secs(2), client.next_event())
            .await
            .expect("bounded terminal wait")
            .expect("protocol failure is observable");
        let AppServerEvent::Disconnected { message } = event else {
            panic!("expected protocol disconnection")
        };
        assert_eq!(
            message,
            format!("malformed critical App Server lifecycle notification: {method}")
        );
        assert!(!message.contains("payload-must-not-leak"));
        let error = timeout(Duration::from_secs(2), pending)
            .await
            .expect("pending request must settle")
            .expect("request task")
            .expect_err("invalid stream cannot resolve success");
        assert_eq!(error.kind(), ErrorKind::InvalidData);
        assert!(
            timeout(Duration::from_secs(2), client.next_event())
                .await
                .expect("stream closes")
                .is_none()
        );
        assert!(
            client
                .request(ClientRequest::ThreadStart {
                    request_id: RequestId::Integer(78),
                    params: ThreadStartParams::default()
                })
                .await
                .is_err()
        );
        client.shutdown().await.expect("fenced client shutdown");
    }
}

#[tokio::test]
async fn unknown_notification_method_keeps_forward_compatibility() {
    let (done_tx, done_rx) = tokio::sync::oneshot::channel();
    let websocket_url = start_test_remote_server(move |mut websocket| async move {
        expect_remote_initialize(&mut websocket).await;
        write_websocket_message(
            &mut websocket,
            JSONRPCMessage::Notification(JSONRPCNotification {
                method: "future/unknownNotification".into(),
                params: Some(serde_json::json!({"future":"value"})),
            }),
        )
        .await;
        write_websocket_message(
            &mut websocket,
            JSONRPCMessage::Notification(
                serde_json::from_value(
                    serde_json::to_value(turn_completed_notification())
                        .expect("terminal serialize"),
                )
                .expect("notification envelope"),
            ),
        )
        .await;
        let _ = done_rx.await;
    })
    .await;
    let mut client = RemoteAppServerClient::connect_with_bounded_events(
        test_remote_connect_args(websocket_url),
        /*event_channel_capacity*/ 8,
    )
    .await
    .expect("client connects");
    let event = timeout(Duration::from_secs(2), client.next_event())
        .await
        .expect("valid terminal wait")
        .expect("event present");
    assert!(
        matches!(event, AppServerEvent::ServerNotification(notification) if matches!(notification.as_ref(), ServerNotification::TurnCompleted(_)))
    );
    done_tx.send(()).expect("release server");
    client.shutdown().await.expect("shutdown");
}

#[tokio::test]
async fn malformed_lifecycle_during_initialize_cannot_create_an_observed_connection() {
    let websocket_url = start_test_remote_server(move |mut websocket| async move {
        let JSONRPCMessage::Request(request) = read_websocket_message(&mut websocket).await else {
            panic!("expected initialize")
        };
        assert_eq!(request.method, "initialize");
        write_websocket_message(
            &mut websocket,
            JSONRPCMessage::Notification(JSONRPCNotification {
                method: "item/completed".into(),
                params: Some(serde_json::json!({"private":"payload-must-not-leak"})),
            }),
        )
        .await;
    })
    .await;
    let result = RemoteAppServerClient::connect_with_bounded_events(
        test_remote_connect_args(websocket_url),
        /*event_channel_capacity*/ 8,
    )
    .await;
    let error = match result {
        Ok(_) => panic!("malformed initialization cannot create a connection"),
        Err(error) => error,
    };
    assert_eq!(error.kind(), ErrorKind::InvalidData);
    assert_eq!(
        error.to_string(),
        "malformed critical App Server lifecycle notification: item/completed"
    );
}
