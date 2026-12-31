use super::*;

#[tokio::test]
async fn callback_history_uses_original_socket_stream_and_one_request() {
    let listener = TcpListener::bind("127.0.0.1:0").await.unwrap();
    let url = format!("ws://{}", listener.local_addr().unwrap());
    let mut second_start = start();
    let mut second_complete = complete();
    for event in [&mut second_start, &mut second_complete] {
        let item = match event {
            ServerNotification::ItemStarted(value) => &mut value.item,
            ServerNotification::ItemCompleted(value) => &mut value.item,
            _ => unreachable!(),
        };
        if let ThreadItem::McpToolCall { id, .. } = item {
            *id = "call:second".into();
        }
    }
    let events = vec![
        start(),
        complete(),
        second_start,
        second_complete,
        terminal(TurnStatus::Completed),
    ];
    let expected: Vec<_> = events
        .iter()
        .map(|event| serde_json::to_value(event).unwrap())
        .collect();
    let peer = tokio::spawn(async move {
        let mut socket = accept_async(listener.accept().await.unwrap().0)
            .await
            .unwrap();
        let initialize = read_json(&mut socket).await.unwrap();
        reply(
            &mut socket,
            &initialize,
            json!({"userAgent":"codex_cli_rs/1.2.3 (test)","codexHome":HOME}),
        )
        .await;
        assert_eq!(
            read_json(&mut socket).await.unwrap()["method"],
            "initialized"
        );
        let thread = read_json(&mut socket).await.unwrap();
        reply(
            &mut socket,
            &thread,
            serde_json::to_value(thread_response()).unwrap(),
        )
        .await;
        let request = read_json(&mut socket).await.unwrap();
        assert_eq!(request["method"], "turn/start");
        reply(
            &mut socket,
            &request,
            json!({"turn":{"id":"turn:test","items":[],"status":"inProgress","error":null}}),
        )
        .await;
        for event in events {
            socket
                .send(Message::Text(serde_json::to_string(&event).unwrap().into()))
                .await
                .unwrap();
        }
        assert!(
            read_json(&mut socket).await.is_none(),
            "history must not send another request"
        );
        request["params"].clone()
    });
    let mut client = RemoteAppServerClient::connect_with_bounded_events(
        RemoteAppServerConnectArgs {
            endpoint: RemoteAppServerEndpoint::WebSocket {
                websocket_url: url,
                auth_token: None,
            },
            client_name: "codex-app-server-client-test".into(),
            client_version: "0.0.0-test".into(),
            experimental_api: true,
            mcp_server_openai_form_elicitation: false,
            opt_out_notification_methods: Vec::new(),
            channel_capacity: 8,
        },
        32,
    )
    .await
    .unwrap();
    let thread = client
        .request_typed_observed_response(ClientRequest::ThreadStart {
            request_id: RequestId::Integer(1),
            params: ThreadStartParams::default(),
        })
        .await
        .unwrap();
    let p = params();
    let expected_request = serde_json::to_value(&p).unwrap();
    let mut history = OrdinaryMcpTraceCaptureV1::freeze(
        scope(),
        intent(&p, client.connection_id()),
        &thread,
        p,
        RequestId::Integer(2),
        OrdinaryMcpTraceRevocationV1::default(),
    )
    .unwrap()
    .with_callback_history()
    .unwrap();
    history.dispatch(&client).await.unwrap();
    let mut received = Vec::new();
    for _ in 0..expected.len() {
        let event = tokio::time::timeout(PEER_DEADLINE, client.next_observed_event())
            .await
            .unwrap()
            .unwrap();
        history.observe(&event).unwrap();
        let AppServerEvent::ServerNotification(notification) = event.event() else {
            panic!("unexpected event");
        };
        received.push(serde_json::to_value(notification).unwrap());
    }
    let captured = history.finish().unwrap();
    let second = StableId::new("call:second").unwrap();
    assert_eq!(
        captured
            .context_for_call(&second, McpPrefixPurposeV1::InspectCallbacks)
            .unwrap()
            .observed_completions_mask,
        1
    );
    assert_eq!(
        captured.context_for_call(&second, McpPrefixPurposeV1::TrainCausalPolicy),
        Err(McpPrefixErrorV1::MissingModelInputBinding)
    );
    assert_eq!(
        received, expected,
        "the caller keeps the complete original notification sequence"
    );
    client.shutdown().await.unwrap();
    assert_eq!(
        tokio::time::timeout(PEER_DEADLINE, peer)
            .await
            .unwrap()
            .unwrap(),
        expected_request
    );
}
