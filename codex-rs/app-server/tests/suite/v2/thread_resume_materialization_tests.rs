use pretty_assertions::assert_eq;

use super::*;

#[tokio::test]
async fn thread_resume_materializes_the_same_live_thread_without_starting_a_turn() -> Result<()> {
    assert_resume_materializes_the_same_live_thread(ThreadHistoryMode::Legacy).await
}

#[tokio::test]
async fn thread_resume_materializes_the_same_paginated_live_thread_without_starting_a_turn()
-> Result<()> {
    assert_resume_materializes_the_same_live_thread(ThreadHistoryMode::Paginated).await
}

async fn assert_resume_materializes_the_same_live_thread(
    history_mode: ThreadHistoryMode,
) -> Result<()> {
    let server = create_mock_responses_server_repeating_assistant("Done").await;
    let codex_home = TempDir::new()?;
    mock_responses_config(&server.uri()).write(codex_home.path())?;

    let mut mcp = TestAppServer::builder()
        .with_codex_home(codex_home.path())
        .build_initialized()
        .await?;

    // Start a thread.
    let start_id = mcp
        .send_thread_start_request_with_auto_env(ThreadStartParams {
            model: Some("gpt-5.4".to_string()),
            history_mode: Some(history_mode),
            ..Default::default()
        })
        .await?;
    let ThreadStartResponse { thread, .. } =
        timeout(DEFAULT_READ_TIMEOUT, mcp.read_response(start_id)).await??;

    let thread_path = thread
        .path
        .as_deref()
        .and_then(|path| LegacyAppPathString::from_path(path).to_inferred_path_uri())
        .ok_or_else(|| anyhow::anyhow!("live thread has no absolute rollout path"))?;
    // Read through a separate actual server so target-native Windows paths are
    // never interpreted as host paths by a remote qualification harness.
    let mut observer = TestAppServer::builder()
        .with_codex_home(codex_home.path())
        .build_initialized()
        .await?;
    let read_id = observer
        .send_thread_read_request(ThreadReadParams {
            thread_id: thread.id.clone(),
            include_turns: true,
        })
        .await?;
    let read_err: JSONRPCError = timeout(
        DEFAULT_READ_TIMEOUT,
        observer.read_stream_until_error_message(RequestId::Integer(read_id)),
    )
    .await??;
    assert_eq!(
        read_err.error.message,
        format!("thread not loaded: {}", thread.id)
    );

    // Repeated attaches must materialize through the live writer and retain the
    // original Core session; they must not cold-resume or synthesize a user turn.
    for exclude_turns in [true, false, true] {
        let resume_id = mcp
            .send_thread_resume_request(ThreadResumeParams {
                thread_id: thread.id.clone(),
                exclude_turns,
                ..Default::default()
            })
            .await?;
        let ThreadResumeResponse {
            thread: resumed, ..
        } = timeout(DEFAULT_READ_TIMEOUT, mcp.read_response(resume_id)).await??;
        // Materialization may expose the Windows verbatim spelling of the same
        // rollout path. Compare native spellings without changing path identity.
        assert_eq!(
            (
                &resumed.id,
                &resumed.session_id,
                resumed
                    .path
                    .as_deref()
                    .and_then(|path| LegacyAppPathString::from_path(path).to_inferred_path_uri()),
                &resumed.turns
            ),
            (
                &thread.id,
                &thread.session_id,
                thread
                    .path
                    .as_deref()
                    .and_then(|path| LegacyAppPathString::from_path(path).to_inferred_path_uri()),
                &thread.turns
            ),
        );
        assert!(resumed.turns.is_empty());
        assert_eq!(resumed.history_mode, history_mode);
        let page: ThreadTurnsListResponse = mcp
            .request(|request_id| ClientRequest::ThreadTurnsList {
                request_id,
                params: ThreadTurnsListParams {
                    thread_id: thread.id.clone(),
                    cursor: None,
                    limit: Some(5),
                    sort_direction: Some(SortDirection::Desc),
                    items_view: Some(TurnItemsView::NotLoaded),
                },
            })
            .await?;
        assert_eq!(
            page,
            ThreadTurnsListResponse {
                data: Vec::new(),
                next_cursor: None,
                backwards_cursor: None,
            }
        );
    }
    let read_id = observer
        .send_thread_read_request(ThreadReadParams {
            thread_id: thread.id.clone(),
            include_turns: true,
        })
        .await?;
    let stored: ThreadReadResponse =
        timeout(DEFAULT_READ_TIMEOUT, observer.read_response(read_id)).await??;
    assert_eq!(stored.thread.id, thread.id);
    assert_eq!(
        stored
            .thread
            .path
            .as_deref()
            .and_then(|path| LegacyAppPathString::from_path(path).to_inferred_path_uri())
            .as_ref(),
        Some(&thread_path)
    );
    assert!(stored.thread.turns.is_empty());
    let observed_loaded: ThreadLoadedListResponse = timeout(
        DEFAULT_READ_TIMEOUT,
        observer.request(|request_id| ClientRequest::ThreadLoadedList {
            request_id,
            params: ThreadLoadedListParams::default(),
        }),
    )
    .await??;
    assert!(observed_loaded.data.is_empty());
    let loaded: ThreadLoadedListResponse = mcp
        .request(|request_id| ClientRequest::ThreadLoadedList {
            request_id,
            params: ThreadLoadedListParams::default(),
        })
        .await?;
    assert_eq!(loaded.data, vec![thread.id]);
    wait_for_responses_request_count(&server, /*expected_count*/ 0).await?;

    Ok(())
}
