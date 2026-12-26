use super::*;
use crate::context::ContextualUserFragment;
use crate::context::SubagentNotification;
use crate::state::TaskKind;
use crate::tasks::SessionTask;
use crate::tasks::SessionTaskResult;
use codex_protocol::models::ContentItem;
use pretty_assertions::assert_eq;
use std::sync::Arc;
use tokio_util::sync::CancellationToken;

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn terminal_child_notification_waits_for_normal_finish_and_stays_single() {
    use crate::session::tests::make_session_and_context;
    use codex_protocol::protocol::AgentStatus;
    use std::time::Duration;
    use tokio::sync::Notify;
    use tokio::time::timeout;

    struct ImmediateFinish;
    impl SessionTask for ImmediateFinish {
        fn kind(&self) -> TaskKind {
            TaskKind::Regular
        }

        fn span_name(&self) -> &'static str {
            "session_task.child_notification_finish_probe"
        }

        async fn run(
            self: Arc<Self>,
            _session: Arc<Session>,
            _context: Arc<TurnContext>,
            _input: Vec<PendingTurnInput>,
            _cancellation_token: CancellationToken,
        ) -> SessionTaskResult {
            Ok(None)
        }
    }

    struct IdleGate {
        entered: Arc<Notify>,
        release: Arc<Notify>,
    }
    impl codex_extension_api::ThreadLifecycleContributor<crate::config::Config> for IdleGate {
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

    async fn count_notifications(session: &Session) -> usize {
        session.clone_history().await.raw_items().filter(|item| {
            let ResponseItem::Message { role, content, .. } = item else {
                return false;
            };
            role == "user" && content.iter().any(|part| {
                matches!(part, ContentItem::InputText { text } if SubagentNotification::matches_text(text))
            })
        }).count()
    }

    let (mut session, context) = make_session_and_context().await;
    let entered = Arc::new(Notify::new());
    let release = Arc::new(Notify::new());
    let mut extensions =
        codex_extension_api::ExtensionRegistryBuilder::<crate::config::Config>::new();
    extensions.thread_lifecycle_contributor(Arc::new(IdleGate {
        entered: Arc::clone(&entered),
        release: Arc::clone(&release),
    }));
    session.services.extensions = Arc::new(extensions.build());
    let session = Arc::new(session);
    session
        .spawn_task(Arc::new(context), Vec::new(), ImmediateFinish)
        .await
        .expect("start the original finish owner");
    timeout(Duration::from_secs(2), entered.notified())
        .await
        .expect("normal finish reached its idle callback");
    assert!(session.has_pending_task_terminalization());

    let send = session.inject_subagent_notification(ContextualUserFragment::into(
        SubagentNotification::new(
            "observed-child",
            AgentStatus::Completed(Some("child finished".into())),
        ),
    ));
    tokio::pin!(send);
    let returned_before_finish = timeout(Duration::from_millis(100), &mut send).await.is_ok();
    assert!(session.has_pending_task_terminalization());
    assert_eq!(count_notifications(&session).await, 0);
    release.notify_one();
    if !returned_before_finish {
        timeout(Duration::from_secs(2), send)
            .await
            .expect("deliver after genuine owner retirement");
    }
    assert!(
        !returned_before_finish,
        "child notification was discarded before the normal finish owner retired"
    );
    assert_eq!(count_notifications(&session).await, 1);

    session.begin_shutdown();
    session
        .inject_subagent_notification(ContextualUserFragment::into(
            SubagentNotification::new(
                "after-shutdown",
                AgentStatus::Completed(None),
            ),
        ))
        .await;
    assert_eq!(count_notifications(&session).await, 1);
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn terminal_child_notification_rejects_shutdown_while_owner_is_still_active() {
    use crate::session::tests::make_session_and_context;
    use codex_protocol::protocol::AgentStatus;
    use codex_protocol::protocol::TurnAbortReason;
    use std::time::Duration;
    use tokio::sync::Notify;
    use tokio::time::timeout;

    struct ActiveUntilCancelled {
        entered: Arc<Notify>,
    }

    impl SessionTask for ActiveUntilCancelled {
        fn kind(&self) -> TaskKind {
            TaskKind::Regular
        }

        fn span_name(&self) -> &'static str {
            "session_task.child_notification_active_shutdown_probe"
        }

        async fn run(
            self: Arc<Self>,
            _session: Arc<Session>,
            _context: Arc<TurnContext>,
            _input: Vec<PendingTurnInput>,
            cancellation_token: CancellationToken,
        ) -> SessionTaskResult {
            self.entered.notify_one();
            cancellation_token.cancelled().await;
            Ok(None)
        }
    }

    let (session, context) = make_session_and_context().await;
    let session = Arc::new(session);
    let entered = Arc::new(Notify::new());
    session
        .spawn_task(
            Arc::new(context),
            Vec::new(),
            ActiveUntilCancelled {
                entered: Arc::clone(&entered),
            },
        )
        .await
        .expect("start the real active owner");
    timeout(Duration::from_secs(2), entered.notified())
        .await
        .expect("the actual owner entered");
    assert!(
        session
            .input_queue
            .get_pending_input(&session.active_turn)
            .await
            .0
            .is_empty()
    );
    let history_before = session
        .clone_history()
        .await
        .raw_items()
        .cloned()
        .collect::<Vec<_>>();

    // Real shutdown seals admission before asynchronous prewarm/conversation
    // cleanup can retire the active task. Keep that task live for this window.
    session.begin_shutdown();
    {
        let active = session.active_turn.lock().await;
        assert!(
            active
                .as_ref()
                .is_some_and(|turn| turn.task.is_some() && turn.task_terminalization.is_none())
        );
    }
    timeout(
        Duration::from_secs(2),
        session.inject_subagent_notification(ContextualUserFragment::into(
            SubagentNotification::new(
                "after-seal-before-owner-retirement",
                AgentStatus::Completed(Some("child finished during shutdown".into())),
            ),
        )),
    )
    .await
    .expect("sealed notification is rejected without waiting for owner retirement");

    assert!(
        session
            .input_queue
            .get_pending_input(&session.active_turn)
            .await
            .0
            .is_empty(),
        "shutdown must reject child context before mutating the live task queue"
    );
    assert_eq!(
        session
            .clone_history()
            .await
            .raw_items()
            .cloned()
            .collect::<Vec<_>>(),
        history_before,
        "shutdown must not append the child context to idle history either"
    );
    {
        let active = session.active_turn.lock().await;
        assert!(
            active
                .as_ref()
                .is_some_and(|turn| turn.task.is_some() && turn.task_terminalization.is_none()),
            "notification rejection must not take ownership of task retirement"
        );
    }
    session.abort_all_tasks(TurnAbortReason::Interrupted).await;
}
