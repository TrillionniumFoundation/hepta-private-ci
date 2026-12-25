use super::*;
use codex_utils_absolute_path::test_support::PathExt;

#[tokio::test]
async fn exit_interrupts_before_requesting_shutdown() -> Result<()> {
    let (mut app, mut app_event_rx, mut op_rx) = make_test_app_with_channels().await;
    prepare_running_local_daemon(&mut app)?;
    app.chat_widget
        .set_feature_enabled(Feature::Goals, /*enabled*/ true);
    let (mut app_server, mut tui) =
        prepare_background_exit_test(&app, &mut app_event_rx, &mut op_rx).await?;
    // This fixture starts a real shell. The widget's display-only default cwd
    // need not exist, so give the thread an owned working directory.
    let working_dir = tempfile::tempdir()?;
    let mut thread_config = app.chat_widget.config_ref().clone();
    thread_config.cwd = working_dir.path().abs();
    let started = app_server.start_thread(&thread_config).await?;
    let thread_id = started.session.thread_id;
    app.active_thread_id = Some(thread_id);
    app.chat_widget
        .handle_thread_session(started.session.clone());
    let goal = app_server
        .thread_goal_set(
            thread_id,
            Some("test goal".to_string()),
            Some(codex_app_server_protocol::ThreadGoalStatus::Paused),
            /*token_budget*/ None,
        )
        .await?
        .goal;
    app.chat_widget.handle_server_notification(
        ServerNotification::ThreadGoalUpdated(
            codex_app_server_protocol::ThreadGoalUpdatedNotification {
                thread_id: thread_id.to_string(),
                turn_id: None,
                goal: codex_app_server_protocol::ThreadGoal {
                    status: codex_app_server_protocol::ThreadGoalStatus::Active,
                    ..goal
                },
            },
        ),
        /*replay_kind*/ None,
    );
    let command = if cfg!(windows) {
        "Set-Content -LiteralPath exit-ready -Value ready; Start-Sleep -Seconds 30"
    } else {
        "printf 'ready\\n' > exit-ready; sleep 30"
    };
    app_server
        .thread_shell_command(thread_id, command.to_string())
        .await?;
    let ready_deadline = time::Instant::now() + Duration::from_secs(/*secs*/ 5);
    let turn_id = loop {
        let event = time::timeout_at(ready_deadline, app_server.next_event())
            .await
            .expect("app-server should emit a turn/start event")
            .expect("app-server event stream should remain open");
        if let codex_app_server_client::AppServerEvent::ServerNotification(notification) = event
            && let ServerNotification::TurnStarted(notification) = notification.as_ref()
            && notification.thread_id == thread_id.to_string()
        {
            break notification.turn.id.clone();
        }
    };
    // TurnStarted precedes process launch. Observe the child itself before
    // testing interruption, using the same deadline as the turn-start wait.
    let ready_path = working_dir.path().join("exit-ready");
    time::timeout_at(ready_deadline, async {
        while !ready_path.is_file() {
            tokio::select! {
                event = app_server.next_event() => {
                    let event = event.expect("app-server event stream should remain open");
                    if let codex_app_server_client::AppServerEvent::ServerNotification(notification) = event
                        && let ServerNotification::TurnCompleted(completed) = notification.as_ref()
                        && completed.thread_id == thread_id.to_string()
                    {
                        panic!("shell turn completed before the child became ready: {completed:?}");
                    }
                }
                () = time::sleep(Duration::from_millis(/*millis*/ 10)) => {}
            }
        }
    })
    .await
    .expect("the actual shell child should become ready before interruption");
    app.thread_event_channels.insert(
        thread_id,
        ThreadEventChannel::new_with_session(
            THREAD_EVENT_CHANNEL_CAPACITY,
            started.session,
            vec![test_turn(&turn_id, TurnStatus::InProgress, Vec::new())],
        ),
    );
    app.chat_widget.handle_server_notification(
        turn_started_notification(thread_id, &turn_id),
        /*replay_kind*/ None,
    );
    while app_event_rx.try_recv().is_ok() {}
    while op_rx.try_recv().is_ok() {}
    let control = app
        .handle_event(
            &mut tui,
            &mut app_server,
            AppEvent::RunningTaskExit {
                action: RunningTaskExitAction::Exit,
                thread_id,
            },
        )
        .await?;

    assert_matches!(control, AppRunControl::Continue);
    assert!(op_rx.try_recv().is_err());
    assert_matches!(
        app_event_rx.try_recv(),
        Ok(AppEvent::Exit(ExitMode::ShutdownFirst))
    );
    Ok(())
}
