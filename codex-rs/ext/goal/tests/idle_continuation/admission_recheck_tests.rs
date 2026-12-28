use super::*;
use pretty_assertions::assert_eq;

async fn seed_active_goal_without_notification(
    goal: &LiveGoal,
    test: &TestCodex,
) -> anyhow::Result<()> {
    let state = test.codex.state_db().context("state runtime unavailable")?;
    // Persist the real goal without sending the independent external-set wake.
    // Each test below exercises only the explicitly invoked lifecycle entry.
    let _outcome = goal
        .service
        .set_thread_goal(
            state.as_ref(),
            GoalSetRequest {
                thread_id: test.session_configured.thread_id,
                objective: GoalObjectiveUpdate::Set("preserve queued input priority"),
                status: Some(ThreadGoalStatus::Active),
                token_budget: GoalTokenBudgetUpdate::Set(Some(1_000)),
                max_goal_token_budget: None,
            },
        )
        .await?;
    Ok(())
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn interrupted_idle_and_recheck_do_not_reserve_continuation_capacity() -> anyhow::Result<()> {
    let server = start_mock_server().await;
    let response =
        responses::mount_sse_once(&server, responses::sse_completed("interrupted-hint")).await;
    let gate = Arc::new(FirstIdleGate::new());
    let mut extensions = ExtensionRegistryBuilder::new();
    extensions.thread_lifecycle_contributor(gate.clone());
    let test = test_codex()
        .with_extensions(Arc::new(extensions.build()))
        .with_config(configure_goal_state)
        .build_with_auto_env(&server)
        .await?;

    tokio::time::timeout(Duration::from_secs(/*secs*/ 10), async {
        let initial = hold_initial_turn(&test, gate.as_ref()).await?;
        let finish = test
            .codex
            .pending_admission_fence_completion()
            .context("the initial owner must remain fenced")?;
        let goal = LiveGoal::install(&test).await?;
        seed_active_goal_without_notification(&goal, &test).await?;
        for contributor in goal.registry.thread_lifecycle_contributors() {
            contributor
                .on_thread_idle(ThreadIdleInput {
                    cause: ThreadIdleCause::Interrupted,
                    session_store: &goal.session_store,
                    thread_store: &goal.thread_store,
                })
                .await;
            contributor
                .on_thread_admission_recheck(ThreadIdleInput {
                    cause: ThreadIdleCause::Interrupted,
                    session_store: &goal.session_store,
                    thread_store: &goal.thread_store,
                })
                .await;
        }
        // Neither Interrupted entry may consume one of the 31 real automatic
        // permits while the same cleanup owner is held.
        let (automatic_tx, automatic_rx) = oneshot::channel();
        for _ in 0..30 {
            test.codex.defer_idle_work(
                IdleWorkPriority::AutomaticContinuation,
                test.codex
                    .pending_admission_fence_completion()
                    .context("the initial owner remains held")?,
                async {},
            )?;
        }
        test.codex.defer_idle_work(
            IdleWorkPriority::AutomaticContinuation,
            test.codex
                .pending_admission_fence_completion()
                .context("the initial owner remains held")?,
            async move {
                let _ = automatic_tx.send(());
            },
        )?;
        test.codex.defer_idle_work(
            IdleWorkPriority::QueuedInput,
            test.codex
                .pending_admission_fence_completion()
                .context("the initial owner remains held")?,
            async {},
        )?;
        assert!(
            test.codex
                .defer_idle_work(
                    IdleWorkPriority::AutomaticContinuation,
                    test.codex
                        .pending_admission_fence_completion()
                        .context("the initial owner remains held")?,
                    async {},
                )
                .is_err()
        );
        assert_eq!(response.requests().len(), 1);
        gate.release.notify_one();
        finish.await;
        automatic_rx.await?;
        let published = wait_for_event_match(test.codex.as_ref(), |event| match event {
            EventMsg::TurnComplete(completed) => Some(completed.turn_id.clone()),
            _ => None,
        })
        .await;
        assert_eq!(published, initial);
        assert_eq!(response.requests().len(), 1);
        test.codex.shutdown_and_wait().await?;
        anyhow::Ok(())
    })
    .await??;
    Ok(())
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn admission_recheck_keeps_queued_priority_after_the_owner_is_released() -> anyhow::Result<()>
{
    use core_test_support::streaming_sse::StreamingSseChunk;
    use core_test_support::streaming_sse::start_streaming_sse_server;

    let (release_response, blocked_response) = oneshot::channel();
    let (server, _completions) = start_streaming_sse_server(vec![
        vec![StreamingSseChunk {
            gate: None,
            body: responses::sse_completed("initial-fenced"),
        }],
        vec![
            StreamingSseChunk {
                gate: None,
                body: responses::sse(vec![responses::ev_response_created("queued-first")]),
            },
            StreamingSseChunk {
                gate: Some(blocked_response),
                body: responses::sse(vec![responses::ev_completed("queued-first")]),
            },
        ],
    ])
    .await;
    let gate = Arc::new(FirstIdleGate::new());
    let mut extensions = ExtensionRegistryBuilder::new();
    extensions.thread_lifecycle_contributor(gate.clone());
    let test = test_codex()
        .with_extensions(Arc::new(extensions.build()))
        .with_config(configure_goal_state)
        .build_with_streaming_server(&server)
        .await?;

    tokio::time::timeout(Duration::from_secs(/*secs*/ 10), async {
        hold_initial_turn(&test, gate.as_ref()).await?;
        let finish = test
            .codex
            .pending_admission_fence_completion()
            .context("the initial owner must remain fenced")?;
        let goal = LiveGoal::install(&test).await?;
        seed_active_goal_without_notification(&goal, &test).await?;
        let queued_thread = Arc::clone(&test.codex);
        let (entered_tx, entered_rx) = oneshot::channel();
        let (release_queue, queue_release) = oneshot::channel();
        let (submitted_tx, submitted_rx) = oneshot::channel();
        test.codex.defer_idle_work(
            IdleWorkPriority::QueuedInput,
            test.codex
                .pending_admission_fence_completion()
                .context("the initial owner remains held")?,
            async move {
                let _ = entered_tx.send(());
                if queue_release.await.is_ok() {
                    let result = queued_thread
                        .start_turn_if_idle(user_request("queued user must start first"))
                        .await;
                    let _ = submitted_tx.send(result);
                }
            },
        )?;
        gate.release.notify_one();
        finish.await;
        entered_rx.await?;
        assert!(test.codex.pending_admission_fence_completion().is_none());
        assert!(test.codex.pending_turn_cleanup().is_none());

        // Queue is registered but held after the original owner has released.
        // A direct continuation here would steal the sole idle admission.
        for contributor in goal.registry.thread_lifecycle_contributors() {
            contributor
                .on_thread_admission_recheck(ThreadIdleInput {
                    cause: ThreadIdleCause::Completed,
                    session_store: &goal.session_store,
                    thread_store: &goal.thread_store,
                })
                .await;
        }
        let (automatic_tx, automatic_rx) = oneshot::channel();
        test.codex.defer_idle_work(
            IdleWorkPriority::AutomaticContinuation,
            Box::pin(async {}),
            async move {
                let _ = automatic_tx.send(());
            },
        )?;
        release_queue
            .send(())
            .expect("queued callback remains live");
        let submission = submitted_rx.await??;
        assert!(matches!(submission, StartIfIdleSubmission::Started { .. }));
        automatic_rx.await?;
        server.wait_for_request_count(/*count*/ 2).await;
        assert_eq!(server.requests().await.len(), 2);
        anyhow::Ok(())
    })
    .await??;
    release_response
        .send(())
        .expect("the queued response remains live");
    test.codex.shutdown_and_wait().await?;
    server.shutdown().await;
    Ok(())
}
