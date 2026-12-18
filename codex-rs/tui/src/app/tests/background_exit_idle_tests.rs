use super::*;
use codex_app_server_protocol::ThreadStatus;
use pretty_assertions::assert_eq;

#[tokio::test]
async fn exit_accepts_server_confirmed_idle_thread_after_stale_interrupt() -> Result<()> {
    let (mut app, mut app_event_rx, mut op_rx) = make_test_app_with_channels().await;
    let mut app_server =
        crate::start_embedded_app_server_for_picker(app.chat_widget.config_ref()).await?;
    let mut tui = crate::tui::test_support::make_test_tui()?;
    let started = app_server
        .start_thread(app.chat_widget.config_ref())
        .await?;
    let thread_id = started.session.thread_id;
    let observed = app_server
        .thread_read(thread_id, /*include_turns*/ false)
        .await?;
    assert_eq!(observed.id, thread_id.to_string());
    assert_eq!(observed.status, ThreadStatus::Idle);

    // Model the stale active view that can survive a terminal server event.
    // The authoritative app-server is real and remains idle throughout.
    let stale_turn_id = "finished-before-exit";
    app.active_thread_id = Some(thread_id);
    app.chat_widget
        .handle_thread_session(started.session.clone());
    app.thread_event_channels.insert(
        thread_id,
        ThreadEventChannel::new_with_session(
            THREAD_EVENT_CHANNEL_CAPACITY,
            started.session,
            vec![test_turn(stale_turn_id, TurnStatus::InProgress, Vec::new())],
        ),
    );
    app.chat_widget.handle_server_notification(
        turn_started_notification(thread_id, stale_turn_id),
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
    assert!(app_event_rx.try_recv().is_err());
    assert_eq!(
        app_server
            .thread_read(thread_id, /*include_turns*/ false)
            .await?
            .status,
        ThreadStatus::Idle
    );
    Ok(())
}

#[tokio::test]
async fn exit_keeps_server_error_when_thread_is_unknown() -> Result<()> {
    let (mut app, mut app_event_rx, mut op_rx) = make_test_app_with_channels().await;
    let mut app_server =
        crate::start_embedded_app_server_for_picker(app.chat_widget.config_ref()).await?;
    let mut tui = crate::tui::test_support::make_test_tui()?;
    let thread_id = ThreadId::new();
    app.active_thread_id = Some(thread_id);
    app.chat_widget.handle_thread_session(test_thread_session(
        thread_id,
        test_path_buf("/tmp/project"),
    ));
    app.chat_widget.handle_server_notification(
        turn_started_notification(thread_id, "unknown-thread-turn"),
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
    assert_matches!(app_event_rx.try_recv(), Ok(AppEvent::InsertHistoryCell(_)));
    assert!(app_event_rx.try_recv().is_err());
    Ok(())
}
