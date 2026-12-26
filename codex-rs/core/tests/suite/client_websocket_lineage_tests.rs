use super::*;
use codex_core::test_support::with_root_turn;
use pretty_assertions::assert_eq;

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn responses_websocket_preserves_changed_root_and_parent_lineage_on_reconnect() {
    skip_if_no_network!();

    let mut first_output_item = ev_assistant_message("msg_1", "assistant output");
    first_output_item["item"]["internal_chat_message_metadata_passthrough"] =
        json!({"turn_id": "turn-123"});
    let server = start_websocket_server(vec![
        vec![vec![
            ev_response_created("resp-1"),
            first_output_item,
            ev_completed("resp-1"),
        ]],
        vec![vec![ev_response_created("resp-2"), ev_completed("resp-2")]],
    ])
    .await;

    let harness = websocket_harness(&server).await;
    let mut client_session = harness.client.new_session();
    let prompt_one = prompt_with_input(vec![message_item("hello")]);
    let mut prior_assistant_output = assistant_message_item("1", "assistant output");
    prior_assistant_output.set_turn_id_if_missing("turn-123");
    let prompt_two = prompt_with_input(vec![
        message_item("hello"),
        prior_assistant_output,
        message_item("second"),
    ]);
    let first_responses_metadata = with_root_turn(
        with_parent_turn(turn_metadata(&harness, Some("turn-123")), "parent-turn-123"),
        "root-turn-123",
    );
    let second_responses_metadata = with_root_turn(
        with_parent_turn(turn_metadata(&harness, Some("turn-456")), "parent-turn-456"),
        "root-turn-456",
    );
    stream_until_complete_with_metadata(
        &mut client_session,
        &harness,
        &prompt_one,
        /*service_tier*/ None,
        &first_responses_metadata,
    )
    .await;
    stream_until_complete_with_metadata(
        &mut client_session,
        &harness,
        &prompt_two,
        /*service_tier*/ None,
        &second_responses_metadata,
    )
    .await;

    let connections = server.connections();
    assert_eq!(connections.iter().map(Vec::len).collect::<Vec<_>>(), [1, 1]);
    let first = connections[0][0].body_json();
    let second = connections[1][0].body_json();
    assert_eq!(first["type"].as_str(), Some("response.create"));
    assert_eq!(second["type"].as_str(), Some("response.create"));
    assert!(second["previous_response_id"].is_null());
    assert_eq!(
        second["input"].as_array().expect("full second input").len(),
        3
    );
    let first_metadata: serde_json::Value = serde_json::from_str(
        first["client_metadata"]["x-codex-turn-metadata"]
            .as_str()
            .expect("first turn metadata"),
    )
    .expect("first metadata should be valid json");
    let second_metadata: serde_json::Value = serde_json::from_str(
        second["client_metadata"]["x-codex-turn-metadata"]
            .as_str()
            .expect("second turn metadata"),
    )
    .expect("second metadata should be valid json");

    assert_eq!(first_metadata["turn_id"].as_str(), Some("turn-123"));
    assert_eq!(second_metadata["turn_id"].as_str(), Some("turn-456"));
    assert_eq!(
        first_metadata["root_turn_id"].as_str(),
        Some("root-turn-123")
    );
    assert_eq!(
        second_metadata["root_turn_id"].as_str(),
        Some("root-turn-456")
    );
    core_test_support::responses::assert_parent_turn(&first, Some("parent-turn-123"))
        .expect("initial WebSocket parent-turn metadata");
    core_test_support::responses::assert_parent_turn(&second, Some("parent-turn-456"))
        .expect("reconnected WebSocket parent-turn metadata");
    assert_eq!(
        first["client_metadata"]["turn_id"].as_str(),
        first_metadata["turn_id"].as_str(),
    );
    assert_eq!(
        second["client_metadata"]["turn_id"].as_str(),
        second_metadata["turn_id"].as_str(),
    );
    assert_eq!(
        first["client_metadata"]["root_turn_id"].as_str(),
        Some("root-turn-123")
    );
    assert_eq!(
        second["client_metadata"]["root_turn_id"].as_str(),
        Some("root-turn-456")
    );

    server.shutdown().await;
}
