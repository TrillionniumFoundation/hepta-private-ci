use std::sync::Arc;
use std::sync::atomic::Ordering;
use std::time::Duration;

use futures::FutureExt;
use pretty_assertions::assert_eq;

use crate::session::tests::make_session_and_context;
use crate::state::StartTransitionCompletion;
use crate::state::TaskTerminalizationKind;

#[tokio::test]
async fn cleanup_snapshot_waits_for_captured_owners_without_retiring_their_fences() {
    let (session, _) = make_session_and_context().await;
    let session = Arc::new(session);
    let start = StartTransitionCompletion::new();
    let finish = StartTransitionCompletion::new();
    session
        .pending_start_transition_completions
        .lock()
        .expect("start registry")
        .push((Arc::new(()), Arc::clone(&start), Default::default()));
    session
        .pending_task_terminalization_completions
        .lock()
        .expect("finish registry")
        .push((
            Arc::new(()),
            Arc::clone(&finish),
            TaskTerminalizationKind::Finish,
            None,
            None,
            None,
            "completed-turn".to_string(),
            None,
        ));
    let (generation, mut wait) = session
        .pending_cleanup_snapshot(futures::future::pending::<()>().boxed().shared())
        .expect("owned cleanup snapshot");
    assert_eq!(generation, 0);
    finish.complete();
    assert!(
        tokio::time::timeout(Duration::from_millis(20), wait.as_mut())
            .await
            .is_err()
    );
    assert!(session.has_pending_admission_fence());
    start.complete();
    assert!(
        tokio::time::timeout(Duration::from_secs(2), wait)
            .await
            .expect("exact owner completion")
    );
    // Observing completion is not permission to delete the exact owner's
    // registry entry or to bypass Core's atomic admission checks.
    assert!(session.has_pending_admission_fence());
}

#[tokio::test]
async fn cleanup_snapshot_rejects_a_changed_generation_and_shutdown() {
    for shutdown in [false, true] {
        let (session, _) = make_session_and_context().await;
        let session = Arc::new(session);
        let finish = StartTransitionCompletion::new();
        session
            .pending_task_terminalization_completions
            .lock()
            .expect("finish registry")
            .push((
                Arc::new(()),
                Arc::clone(&finish),
                TaskTerminalizationKind::Finish,
                None,
                None,
                None,
                "completed-turn".to_string(),
                None,
            ));
        let (_, wait) = session
            .pending_cleanup_snapshot(futures::future::pending::<()>().boxed().shared())
            .expect("owned cleanup snapshot");
        if shutdown {
            session.begin_shutdown();
        } else {
            session.turn_epoch.fetch_add(1, Ordering::AcqRel);
        }
        finish.complete();
        assert!(!wait.await);
        assert!(session.has_pending_admission_fence());
    }
}

#[tokio::test]
async fn session_termination_cancels_only_the_wake_up_not_the_owner_fence() {
    let (session, _) = make_session_and_context().await;
    let session = Arc::new(session);
    let finish = StartTransitionCompletion::new();
    session
        .pending_task_terminalization_completions
        .lock()
        .expect("finish registry")
        .push((
            Arc::new(()),
            Arc::clone(&finish),
            TaskTerminalizationKind::Finish,
            None,
            None,
            None,
            "completed-turn".to_string(),
            None,
        ));
    let (stop, stopped) = tokio::sync::oneshot::channel::<()>();
    let (_, wait) = session
        .pending_cleanup_snapshot(
            async move {
                let _ = stopped.await;
            }
            .boxed()
            .shared(),
        )
        .expect("owned cleanup snapshot");
    stop.send(()).expect("signal stopped session");
    assert!(!wait.await);
    assert!(!finish.is_complete());
    assert!(session.has_pending_admission_fence());
}

#[tokio::test]
async fn interruption_waits_for_only_its_published_terminalizer_generation() {
    let (session, _) = make_session_and_context().await;
    let completion = StartTransitionCompletion::new();
    session
        .pending_task_terminalization_completions
        .lock()
        .expect("terminalizer registry")
        .push((
            Arc::new(()),
            Arc::clone(&completion),
            TaskTerminalizationKind::Abort,
            None,
            None,
            None,
            "interrupted-turn".to_string(),
            Some(7),
        ));

    let wait = session.wait_for_interrupted_recovery_fence("interrupted-turn", /*epoch*/ 7);
    tokio::pin!(wait);
    assert_eq!(wait.as_mut().now_or_never(), None);
    assert_eq!(
        session
            .wait_for_interrupted_recovery_fence("interrupted-turn", /*epoch*/ 8)
            .now_or_never(),
        Some(Some(()))
    );
    assert_eq!(
        session
            .wait_for_interrupted_recovery_fence("another-turn", /*epoch*/ 7)
            .now_or_never(),
        Some(Some(()))
    );
    completion.complete();
    assert_eq!(wait.await, Some(()));
    assert!(session.has_pending_task_terminalization());
}

#[tokio::test]
async fn interrupted_epoch_and_consumed_terminal_event_observe_the_same_owner() {
    let (session, _) = make_session_and_context().await;
    let completion = StartTransitionCompletion::new();
    let identity = Arc::new(());
    session
        .pending_task_terminalization_completions
        .lock()
        .expect("terminalizer registry")
        .push((
            Arc::clone(&identity),
            Arc::clone(&completion),
            TaskTerminalizationKind::Abort,
            None,
            None,
            None,
            "shared-interrupted-turn".to_string(),
            None,
        ));
    session.note_interrupted_recovery_fence(&identity, /*epoch*/ 7);
    let (tx, rx) = async_channel::unbounded();
    let sender = crate::EventSender::new(tx, session.terminal_publications.clone());
    sender
        .send_delivery(crate::EventDelivery {
            event: codex_protocol::protocol::Event {
                id: "shared-interrupted-turn".to_string(),
                msg: codex_protocol::protocol::EventMsg::TurnAborted(
                    codex_protocol::protocol::TurnAbortedEvent {
                        turn_id: Some("shared-interrupted-turn".to_string()),
                        reason: codex_protocol::protocol::TurnAbortReason::Interrupted,
                        started_at: None,
                        completed_at: None,
                        duration_ms: None,
                    },
                ),
            },
            terminalization: crate::TerminalEventCompletion::owned(Arc::clone(&completion)),
        })
        .await
        .expect("actual terminal event is enqueued");
    let delivery = crate::session::terminal_events::PublicEventDelivery::default()
        .next_with_completion(&rx, &session.terminal_publications)
        .await
        .expect("actual terminal event is consumed with its owner");
    let wait =
        session.wait_for_interrupted_recovery_fence("shared-interrupted-turn", /*epoch*/ 7);
    tokio::pin!(wait);
    assert_eq!(wait.as_mut().now_or_never(), None);
    assert!(delivery.terminalization.observation().is_none());
    completion.complete();
    assert_eq!(wait.await, Some(()));
    delivery.terminalization.wait().await;
    let observation = delivery
        .terminalization
        .observation()
        .expect("the exact completed publication has an observation");
    assert!(
        session
            .terminal_publications
            .observation_is_current(Some(&observation))
    );
    assert!(session.has_pending_task_terminalization());
}
