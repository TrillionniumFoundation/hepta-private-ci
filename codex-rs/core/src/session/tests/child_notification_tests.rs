use super::*;
use pretty_assertions::assert_eq;

async fn parent_in_normal_finish_for_child_notification() -> (Arc<Session>, Arc<Notify>, PathBuf) {
    struct FinishGate {
        entered: Arc<Notify>,
        release: Arc<Notify>,
    }

    impl codex_extension_api::ThreadLifecycleContributor<crate::config::Config> for FinishGate {
        fn on_thread_idle<'a>(
            &'a self,
            _input: codex_extension_api::ThreadIdleInput<'a>,
        ) -> codex_extension_api::ExtensionFuture<'a, ()> {
            Box::pin(async move {
                self.entered.notify_one();
                self.release.notified().await;
            })
        }
    }

    let (mut session, context, rx) = make_session_and_context_with_rx().await;
    let entered = Arc::new(Notify::new());
    let release = Arc::new(Notify::new());
    let mut builder = codex_extension_api::ExtensionRegistryBuilder::<crate::config::Config>::new();
    builder.thread_lifecycle_contributor(Arc::new(FinishGate {
        entered: Arc::clone(&entered),
        release: Arc::clone(&release),
    }));
    let parent = Arc::get_mut(&mut session).expect("one parent session");
    let rollout = attach_thread_persistence(parent).await;
    parent.services.extensions = Arc::new(builder.build());
    session
        .spawn_task(context, Vec::new(), CompletingTask)
        .await
        .expect("parent starts");
    timeout(StdDuration::from_secs(2), entered.notified())
        .await
        .expect("parent reaches its normal finish owner");
    let _event = recv_terminal_event(&rx, TerminalEventKind::TurnComplete).await;
    assert!(session.has_pending_task_terminalization());
    (session, release, rollout)
}

fn completed_child_notice(child: &str) -> crate::context::SubagentNotification {
    crate::context::SubagentNotification::new(
        child,
        codex_protocol::protocol::AgentStatus::Completed(Some(format!("result from {child}"))),
    )
}

pub(super) async fn assert_transition_declines_child_notification(session: &Session, child: &str) {
    use futures::FutureExt as _;
    timeout(
        StdDuration::from_secs(2),
        session.inject_subagent_notification(
            completed_child_notice(child),
            futures::future::pending::<()>().boxed().shared(),
        ),
    )
    .await
    .expect("notification must not wait on a start, abort, or suspension");
    assert_eq!(recorded_child_notices(session, child).await, 0);
}

async fn recorded_child_notices(session: &Session, child: &str) -> usize {
    raw_history_items(&session.clone_history().await).iter().filter(|item| {
        matches!(item, ResponseItem::Message { content, .. } if content.iter().any(|part| {
            matches!(part, ContentItem::InputText { text } if text.contains("<subagent_notification>") && text.contains(child))
        }))
    }).count()
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn concurrent_child_notifications_wait_for_the_real_finish_and_each_arrive_once() {
    use futures::FutureExt as _;
    let (session, release, rollout) = parent_in_normal_finish_for_child_notification().await;
    let stopped = futures::future::pending::<()>().boxed().shared();
    let first = session
        .inject_subagent_notification(completed_child_notice("first-child"), stopped.clone());
    let second = session
        .inject_subagent_notification(completed_child_notice("second-child"), stopped.clone());
    tokio::pin!(first, second);
    assert!(first.as_mut().now_or_never().is_none());
    assert!(second.as_mut().now_or_never().is_none());
    {
        let mut cancelled = Box::pin(
            session
                .inject_subagent_notification(completed_child_notice("cancelled-child"), stopped),
        );
        assert!(cancelled.as_mut().now_or_never().is_none());
    }
    assert_eq!(recorded_child_notices(&session, "first-child").await, 0);
    assert_eq!(recorded_child_notices(&session, "second-child").await, 0);
    release.notify_one();
    timeout(StdDuration::from_secs(2), async {
        tokio::join!(first, second);
    })
    .await
    .expect("both normal notifications settle");
    assert_eq!(recorded_child_notices(&session, "first-child").await, 1);
    assert_eq!(recorded_child_notices(&session, "second-child").await, 1);
    assert_eq!(recorded_child_notices(&session, "cancelled-child").await, 0);

    session
        .flush_rollout()
        .await
        .expect("flush the parent rollout");
    let history = RolloutRecorder::get_rollout_history(&rollout)
        .await
        .expect("read the parent's persisted history");
    let (resumed, _) = make_session_and_context().await;
    resumed
        .record_initial_history(history)
        .await
        .expect("resume parent");
    assert_eq!(recorded_child_notices(&resumed, "first-child").await, 1);
    assert_eq!(recorded_child_notices(&resumed, "second-child").await, 1);
    assert_eq!(recorded_child_notices(&resumed, "cancelled-child").await, 0);
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn child_notification_reaches_an_already_running_later_parent_turn() {
    use futures::FutureExt as _;
    let (session, release, _rollout) = parent_in_normal_finish_for_child_notification().await;
    let item = completed_child_notice("later-parent-turn");
    let expected =
        crate::context::ContextualUserFragment::into(completed_child_notice("later-parent-turn"));
    let notice = session
        .inject_subagent_notification(item, futures::future::pending::<()>().boxed().shared());
    tokio::pin!(notice);
    assert!(notice.as_mut().now_or_never().is_none());
    let finished = session
        .pending_admission_fence_completion()
        .expect("existing finish");
    release.notify_one();
    timeout(StdDuration::from_secs(2), finished)
        .await
        .expect("first turn settled");

    let context = session
        .new_default_turn_with_sub_id("later-parent-turn".to_string())
        .await;
    session
        .spawn_task(
            context,
            Vec::new(),
            NeverEndingTask {
                kind: TaskKind::Regular,
                listen_to_cancellation_token: true,
            },
        )
        .await
        .expect("next parent turn starts");
    notice.await;
    let state = {
        let active = session.active_turn.lock().await;
        Arc::clone(&active.as_ref().expect("active later turn").turn_state)
    };
    let mut pending = session
        .input_queue
        .take_pending_input_for_turn_state(state.as_ref())
        .await;
    assert_eq!(
        pending.pop(),
        Some(TurnInput::ResponseItem(expected.into()))
    );
    assert!(pending.is_empty());
    assert_eq!(
        recorded_child_notices(&session, "later-parent-turn").await,
        0
    );
    release.notify_one();
    session.abort_all_tasks(TurnAbortReason::Replaced).await;
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn shutdown_discards_a_child_notification_waiting_on_a_normal_finish() {
    use futures::FutureExt as _;
    let (session, release, _rollout) = parent_in_normal_finish_for_child_notification().await;
    let notice = session.inject_subagent_notification(
        completed_child_notice("shutdown-child"),
        futures::future::pending::<()>().boxed().shared(),
    );
    tokio::pin!(notice);
    assert!(notice.as_mut().now_or_never().is_none());
    session.begin_shutdown();
    release.notify_one();
    timeout(StdDuration::from_secs(2), notice)
        .await
        .expect("shutdown declines the pending notification");
    assert_eq!(recorded_child_notices(&session, "shutdown-child").await, 0);
}
