//! The legacy path is exercised through the original public JSON-RPC owner.
use super::*;
use pretty_assertions::assert_eq;

#[tokio::test]
async fn thread_items_list_legacy_rejects_other_thread_cursor() -> Result<()> {
    let server = create_mock_responses_server_repeating_assistant("Done").await;
    let home = TempDir::new()?;
    MockResponsesConfig::new(&server.uri()).write(home.path())?;
    let first = create_fake_rollout_with_text_elements(
        home.path(),
        "2025-01-05T12-00-00",
        "2025-01-05T12:00:00Z",
        "one",
        vec![],
        Some("mock_provider"),
        None,
    )?;
    let other = create_fake_rollout_with_text_elements(
        home.path(),
        "2025-01-06T12-00-00",
        "2025-01-06T12:00:00Z",
        "two",
        vec![],
        Some("mock_provider"),
        None,
    )?;
    let mut client = TestAppServer::builder()
        .with_codex_home(home.path())
        .without_auto_env()
        .build_initialized()
        .await?;
    let page = read_items_page(
        &mut client,
        codex_protocol::ThreadId::from_string(&first)?,
        None,
        None,
        Some(1),
        SortDirection::Asc,
    )
    .await?;
    let id = client
        .send_thread_items_list_request(ThreadItemsListParams {
            thread_id: other,
            turn_id: None,
            cursor: page.backwards_cursor,
            limit: Some(1),
            sort_direction: None,
        })
        .await?;
    let error = timeout(
        DEFAULT_READ_TIMEOUT,
        client.read_stream_until_error_message(RequestId::Integer(id)),
    )
    .await??;
    assert_eq!(
        error.error.message,
        "invalid cursor: legacy items cursor scope does not match"
    );
    Ok(())
}
