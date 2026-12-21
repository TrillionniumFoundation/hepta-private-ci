use anyhow::Context;
use anyhow::Result;
use codex_agent_extension::AgentInvocation;
use codex_agent_extension::AgentRunner;
use codex_core::StartIfIdleSubmission;
use codex_core::TurnInputRequest;
use codex_core::config::Config;
use codex_extension_api::ExtensionFuture;
use codex_extension_api::ExtensionRegistryBuilder;
use codex_extension_api::TurnLifecycleContributor;
use codex_extension_api::TurnStartInput;
use codex_protocol::error::CodexErrorDetails;
use codex_protocol::protocol::EventMsg;
use codex_protocol::user_input::UserInput;
use core_test_support::responses;
use core_test_support::skip_if_no_network;
use core_test_support::test_codex::test_codex;
use core_test_support::wait_for_event;
use pretty_assertions::assert_eq;
use std::sync::Arc;
use std::time::Duration;
use tokio::sync::Notify;
use tokio::task::JoinSet;

struct BlockingStart {
    entered: Arc<Notify>,
    release: Arc<Notify>,
}

impl TurnLifecycleContributor for BlockingStart {
    fn on_turn_start<'a>(&'a self, input: TurnStartInput<'a>) -> ExtensionFuture<'a, ()> {
        Box::pin(async move {
            let _ = input;
            self.entered.notify_one();
            self.release.notified().await;
        })
    }
}

struct ReleaseOnDrop(Arc<Notify>);

impl Drop for ReleaseOnDrop {
    fn drop(&mut self) {
        self.0.notify_one();
    }
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn cancellation_after_delivery_closes_and_removes_only_the_child() -> Result<()> {
    skip_if_no_network!(Ok(()));

    let server = responses::start_mock_server().await;
    let response_mock = responses::mount_sse_once(
        &server,
        responses::sse(vec![
            responses::ev_response_created("cancelled-agent-response"),
            responses::ev_completed("cancelled-agent-response"),
        ]),
    )
    .await;
    let entered = Arc::new(Notify::new());
    let release = Arc::new(Notify::new());
    let _release_on_drop = ReleaseOnDrop(Arc::clone(&release));
    let mut extensions = ExtensionRegistryBuilder::<Config>::new();
    extensions.turn_lifecycle_contributor(Arc::new(BlockingStart {
        entered: Arc::clone(&entered),
        release: Arc::clone(&release),
    }));
    let test = test_codex()
        .with_extensions(Arc::new(extensions.build()))
        .build_with_auto_env(&server)
        .await?;
    let manager = Arc::clone(&test.thread_manager);
    let parent_id = test.session_configured.session_id.into();
    let parent = manager.get_thread(parent_id).await?;
    assert_eq!(manager.list_thread_ids().await, vec![parent_id]);

    let runner = AgentRunner::new(Arc::downgrade(&manager));
    let config = test.config.clone();
    let mut starts = JoinSet::new();
    starts.spawn(async move {
        runner
            .start(
                parent_id,
                AgentInvocation {
                    config,
                    prompt: "Inspect the current changes.".to_string(),
                    parent_trace: None,
                },
            )
            .await
    });
    tokio::time::timeout(Duration::from_secs(10), entered.notified())
        .await
        .context("the first turn did not reach its lifecycle callback")?;

    // on_turn_start runs after NewThread delivery and before the first start
    // reply. This ordinary fork need not belong to the agent-subtree graph.
    let child_ids = manager
        .list_thread_ids()
        .await
        .into_iter()
        .filter(|id| *id != parent_id)
        .collect::<Vec<_>>();
    assert_eq!(child_ids.len(), 1);
    let child_id = child_ids
        .into_iter()
        .next()
        .context("the delivered child is absent")?;
    let child = manager.get_thread(child_id).await?;
    assert_eq!(
        child.config_snapshot().await.forked_from_thread_id,
        Some(parent_id)
    );

    starts.abort_all();
    let joined = tokio::time::timeout(Duration::from_secs(10), starts.join_next())
        .await?
        .context("the pending start task is absent")?;
    assert!(matches!(joined, Err(error) if error.is_cancelled()));
    release.notify_one();

    // Neither observation initiates child shutdown. The dropped production
    // owner must perform it and then remove the exact registered runtime.
    tokio::time::timeout(Duration::from_secs(10), async {
        child.wait_until_terminated().await;
        loop {
            match manager.get_thread(child_id).await {
                Err(error)
                    if matches!(
                        error.details(),
                        CodexErrorDetails::ThreadNotFound(id) if *id == child_id
                    ) =>
                {
                    return Ok::<(), anyhow::Error>(());
                }
                Err(error) => return Err(error.into()),
                Ok(registered) => assert!(Arc::ptr_eq(&registered, &child)),
            }
            tokio::time::sleep(Duration::from_millis(10)).await;
        }
    })
    .await??;
    assert_eq!(manager.list_thread_ids().await, vec![parent_id]);
    assert!(Arc::ptr_eq(&manager.get_thread(parent_id).await?, &parent));
    let requests = response_mock.requests();
    assert!(requests.len() <= 1);
    if let Some(request) = requests.first() {
        assert!(
            request
                .message_input_texts("user")
                .iter()
                .any(|text| text == "Inspect the current changes.")
        );
    }
    parent.shutdown_and_wait().await?;
    Ok(())
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn successful_start_keeps_the_child_available_for_the_next_turn() -> Result<()> {
    skip_if_no_network!(Ok(()));

    let server = responses::start_mock_server().await;
    let first_response = responses::mount_sse_once(
        &server,
        responses::sse(vec![
            responses::ev_response_created("owned-agent-first"),
            responses::ev_completed("owned-agent-first"),
        ]),
    )
    .await;
    let test = test_codex().build_with_auto_env(&server).await?;
    let manager = Arc::clone(&test.thread_manager);
    let parent_id = test.session_configured.session_id.into();
    let parent = manager.get_thread(parent_id).await?;
    let runner = AgentRunner::new(Arc::downgrade(&manager));
    let run = runner
        .start(
            parent_id,
            AgentInvocation {
                config: test.config.clone(),
                prompt: "Complete the first agent turn.".to_string(),
                parent_trace: None,
            },
        )
        .await?;
    wait_for_event(&run.thread, |event| {
        matches!(event, EventMsg::TurnComplete(_))
    })
    .await;
    if let Some(completion) = run
        .thread
        .pending_normal_turn_finish_completion(&run.turn_id)
    {
        completion.await;
    }
    assert!(Arc::ptr_eq(
        &manager.get_thread(run.thread_id).await?,
        &run.thread
    ));
    assert!(
        first_response
            .single_request()
            .message_input_texts("user")
            .iter()
            .any(|text| text == "Complete the first agent turn.")
    );

    let second_response = responses::mount_sse_once(
        &server,
        responses::sse(vec![
            responses::ev_response_created("owned-agent-second"),
            responses::ev_completed("owned-agent-second"),
        ]),
    )
    .await;
    let submitted = run
        .thread
        .start_turn_if_idle(TurnInputRequest::user_input(vec![UserInput::Text {
            text: "Continue in the same agent thread.".to_string(),
            text_elements: Vec::new(),
        }]))
        .await?;
    let second_turn_id = match submitted {
        StartIfIdleSubmission::Started { turn_id } => turn_id,
        StartIfIdleSubmission::NotSubmitted { reason } => {
            anyhow::bail!("the handed-off child rejected its next turn: {reason:?}");
        }
    };
    wait_for_event(&run.thread, |event| {
        matches!(event, EventMsg::TurnComplete(_))
    })
    .await;
    if let Some(completion) = run
        .thread
        .pending_normal_turn_finish_completion(&second_turn_id)
    {
        completion.await;
    }
    assert!(Arc::ptr_eq(
        &manager.get_thread(run.thread_id).await?,
        &run.thread
    ));
    assert!(
        second_response
            .single_request()
            .message_input_texts("user")
            .iter()
            .any(|text| text == "Continue in the same agent thread.")
    );
    assert!(Arc::ptr_eq(&manager.get_thread(parent_id).await?, &parent));

    run.thread.shutdown_and_wait().await?;
    manager
        .remove_thread_if_matches(&run.thread_id, &run.thread)
        .await;
    parent.shutdown_and_wait().await?;
    Ok(())
}
