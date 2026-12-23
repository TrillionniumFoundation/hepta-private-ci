use super::*;
use pretty_assertions::assert_eq;

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn admission_recheck_preserves_interruption_and_dispatches_the_durable_head()
-> anyhow::Result<()> {
    let server = start_mock_server().await;
    let response =
        responses::mount_sse_once(&server, responses::sse_completed("rechecked-queue")).await;
    let test = test_codex()
        .with_config(|config| config.include_environment_context = false)
        .build_with_auto_env(&server)
        .await?;
    let thread_id = test.session_configured.thread_id;
    let store = loaded_thread_queue(&test)?;
    let staged = QueuedItemService::new(
        Arc::clone(&store),
        Weak::new(),
        Arc::new(NoopExtensionEventSink),
    );
    let queued = staged
        .enqueue(thread_id, user_input("durable rechecked input"))
        .await?;
    let events = Arc::new(RecordingEventSink::default());
    let service =
        QueuedItemService::new(store, Arc::downgrade(&test.thread_manager), events.clone());
    let session_store = ExtensionData::new("queue-recheck-test");
    let thread_store = ExtensionData::new(thread_id.to_string());
    tokio::time::timeout(Duration::from_secs(/*secs*/ 10), async {
        <QueuedItemService as ThreadLifecycleContributor<()>>::on_thread_admission_recheck(
            &service,
            ThreadIdleInput {
                cause: ThreadIdleCause::Interrupted,
                session_store: &session_store,
                thread_store: &thread_store,
            },
        )
        .await;
        assert_eq!(service.list(thread_id).await?, vec![queued]);
        assert!(response.requests().is_empty());
        let cursor = events.cursor();
        <QueuedItemService as ThreadLifecycleContributor<()>>::on_thread_admission_recheck(
            &service,
            ThreadIdleInput {
                cause: ThreadIdleCause::Completed,
                session_store: &session_store,
                thread_store: &thread_store,
            },
        )
        .await;
        events
            .wait_for_queue_empty(&service, thread_id, cursor)
            .await?;
        let completed = wait_for_event_match(test.codex.as_ref(), |event| match event {
            EventMsg::TurnComplete(completed) => Some(completed.clone()),
            _ => None,
        })
        .await;
        assert!(completed.error.is_none());
        assert_eq!(
            response.single_request().message_input_texts("user"),
            vec!["durable rechecked input"]
        );
        test.codex.shutdown_and_wait().await?;
        anyhow::Ok(())
    })
    .await??;
    Ok(())
}
