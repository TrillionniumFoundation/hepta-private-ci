use super::PublicEventDelivery;
use super::TerminalPublications;
use crate::CodexThread;
use crate::EventDelivery;
use crate::EventSender;
use crate::TerminalEventCompletion;
use crate::agent::AgentStatus;
use crate::session::SessionIo;
use crate::session::tests::make_session_and_context_with_rx;
use crate::state::ActiveTurn;
use crate::state::StartTransitionCompletion;
use crate::state::TaskTerminalizationKind;
use codex_protocol::SessionId;
use codex_protocol::protocol::Event;
use codex_protocol::protocol::EventMsg;
use codex_protocol::protocol::SessionConfiguredEvent;
use codex_protocol::protocol::Submission;
use codex_protocol::protocol::TurnAbortReason;
use codex_protocol::protocol::TurnAbortedEvent;
use codex_protocol::protocol::WarningEvent;
use futures::FutureExt;
use futures::poll;
use pretty_assertions::assert_eq;
use std::sync::Arc;

fn terminal(id: &str) -> Event {
    Event {
        id: id.to_owned(),
        msg: EventMsg::TurnAborted(TurnAbortedEvent {
            turn_id: Some(id.to_owned()),
            reason: TurnAbortReason::Interrupted,
            started_at: None,
            completed_at: None,
            duration_ms: None,
        }),
    }
}

async fn thread_fixture() -> (
    CodexThread,
    async_channel::Receiver<Submission>,
    tokio::sync::oneshot::Sender<()>,
) {
    let (session, _turn, rx_event) = make_session_and_context_with_rx().await;
    let snapshot = session.thread_config_snapshot().await;
    let source = snapshot.session_source.clone();
    let configured = SessionConfiguredEvent {
        session_id: SessionId::from(session.thread_id),
        thread_id: session.thread_id,
        cwd: snapshot.cwd().clone(),
        forked_from_id: snapshot.forked_from_thread_id,
        parent_thread_id: snapshot.parent_thread_id,
        thread_source: snapshot.thread_source,
        thread_name: None,
        model: snapshot.model,
        model_provider_id: snapshot.model_provider_id,
        service_tier: snapshot.service_tier,
        approval_policy: snapshot.approval_policy,
        approvals_reviewer: snapshot.approvals_reviewer,
        permission_profile: snapshot.permission_profile,
        active_permission_profile: snapshot.active_permission_profile,
        reasoning_effort: snapshot.reasoning_effort,
        initial_messages: None,
        network_proxy: None,
        rollout_path: None,
    };
    let (tx_sub, submissions) = async_channel::bounded(4);
    let (lifetime, stopped) = tokio::sync::oneshot::channel::<()>();
    let io = SessionIo {
        tx_sub,
        rx_event,
        terminal_publications: session.terminal_publications.clone(),
        event_delivery: Default::default(),
        agent_status: session.agent_status.subscribe(),
        session_loop_termination: async move {
            let _ = stopped.await;
        }
        .boxed()
        .shared(),
    };
    (
        CodexThread::new(session, io, configured, None, source),
        submissions,
        lifetime,
    )
}

#[tokio::test]
async fn later_real_publication_blocks_a_consumed_prefix_even_when_the_turn_id_is_reused() {
    for later_id in ["next-turn", "first-turn"] {
        let (thread, _submissions, _loop_lifetime) = thread_fixture().await;
        assert!(thread.terminal_observation_is_current(None));
        let sender = EventSender::new(
            thread.session.tx_event.clone(),
            thread.session.terminal_publications.clone(),
        );
        let first_owner = StartTransitionCompletion::new();
        sender
            .send_delivery(EventDelivery {
                event: terminal("first-turn"),
                terminalization: TerminalEventCompletion::owned(Arc::clone(&first_owner)),
            })
            .await
            .unwrap();
        assert!(!thread.terminal_observation_is_current(None));
        let first = thread.next_event_with_completion().await.unwrap();
        assert!(first.terminalization.observation().is_none());
        first_owner.complete();
        first.terminalization.wait().await;
        let observed = first.terminalization.observation().unwrap();
        assert!(thread.terminal_observation_is_current(Some(&observed)));

        let next_owner = StartTransitionCompletion::new();
        sender
            .send_delivery(EventDelivery {
                event: terminal(later_id),
                terminalization: TerminalEventCompletion::owned(Arc::clone(&next_owner)),
            })
            .await
            .unwrap();
        next_owner.complete();
        assert!(thread.session.active_turn.lock().await.is_none());
        assert!(!thread.session.has_pending_admission_fence());
        assert_eq!(thread.io.rx_event.len(), 1);
        // The later owner is already finished, but the listener has not taken
        // its event. Neither idleness nor the old completed marker is enough.
        assert!(!thread.terminal_observation_is_current(Some(&observed)));
        let next = thread.next_event_with_completion().await.unwrap();
        next.terminalization.wait().await;
        if later_id == "first-turn" {
            assert_eq!(
                serde_json::to_vec(&first.event).unwrap(),
                serde_json::to_vec(&next.event).unwrap(),
            );
        }
        let next_observed = next.terminalization.observation().unwrap();
        assert!(!thread.terminal_observation_is_current(Some(&observed)));
        assert!(thread.terminal_observation_is_current(Some(&next_observed)));
        assert!(thread.io.rx_event.is_empty());
    }
}

#[tokio::test]
async fn current_observation_refuses_busy_active_and_retained_admission_owners() {
    let (thread, _submissions, _loop_lifetime) = thread_fixture().await;
    assert!(thread.terminal_observation_is_current(None));
    {
        let _held = thread.session.active_turn.lock().await;
        assert!(!thread.terminal_observation_is_current(None));
    }
    thread
        .session
        .agent_status
        .send_replace(AgentStatus::PendingInit);
    *thread.session.active_turn.lock().await = Some(ActiveTurn::default());
    assert!(matches!(
        thread.agent_status().await,
        AgentStatus::PendingInit
    ));
    assert!(!thread.terminal_observation_is_current(None));
    assert!(thread.session.active_turn.lock().await.take().is_some());
    assert!(thread.terminal_observation_is_current(None));

    let start_owner = StartTransitionCompletion::new();
    thread
        .session
        .pending_start_transition_completions
        .lock()
        .unwrap()
        .push((
            Arc::new(()),
            Arc::clone(&start_owner),
            Arc::new(std::sync::Mutex::new(None)),
        ));
    assert!(!thread.terminal_observation_is_current(None));
    start_owner.complete();
    assert!(!thread.terminal_observation_is_current(None));
    assert_eq!(
        thread
            .session
            .pending_start_transition_completions
            .lock()
            .unwrap()
            .len(),
        1,
    );
    thread
        .session
        .pending_start_transition_completions
        .lock()
        .unwrap()
        .clear();
    assert!(thread.terminal_observation_is_current(None));

    for kind in [
        TaskTerminalizationKind::Finish,
        TaskTerminalizationKind::Abort,
        TaskTerminalizationKind::Suspend,
    ] {
        let owner = StartTransitionCompletion::new();
        thread
            .session
            .pending_task_terminalization_completions
            .lock()
            .unwrap()
            .push((
                Arc::new(()),
                Arc::clone(&owner),
                kind,
                None,
                None,
                None,
                "retained-owner".to_owned(),
                None,
            ));
        assert!(!thread.terminal_observation_is_current(None));
        owner.complete();
        assert!(!thread.terminal_observation_is_current(None));
        assert_eq!(
            thread
                .session
                .pending_task_terminalization_completions
                .lock()
                .unwrap()
                .len(),
            1,
        );
        thread
            .session
            .pending_task_terminalization_completions
            .lock()
            .unwrap()
            .clear();
        assert!(thread.terminal_observation_is_current(None));
    }
    thread.session.begin_shutdown();
    assert!(!thread.terminal_observation_is_current(None));
}

#[tokio::test]
async fn a_consumed_observation_retains_no_terminal_completion_owner() {
    let publications = TerminalPublications::default();
    let delivery = PublicEventDelivery::default();
    let (tx, rx) = async_channel::unbounded();
    let owner = StartTransitionCompletion::new();
    let weak_owner = Arc::downgrade(&owner);
    publications
        .deliver(&tx, terminal("released-owner"), Some(Arc::clone(&owner)))
        .await
        .unwrap();
    let received = delivery
        .next_with_completion(&rx, &publications)
        .await
        .unwrap();
    assert!(received.terminalization.observation().is_none());
    owner.complete();
    received.terminalization.wait().await;
    let observation = received.terminalization.observation().unwrap();
    drop(received);
    drop(owner);
    assert!(weak_owner.upgrade().is_none());
    assert!(publications.observation_is_current(Some(&observation)));
}

#[tokio::test]
async fn cancelled_bounded_publication_cannot_be_hidden_by_a_later_receipt() {
    let publications = TerminalPublications::default();
    let delivery = PublicEventDelivery::default();
    let (tx, rx) = async_channel::bounded(1);
    tx.send(Event {
        id: "capacity".to_owned(),
        msg: EventMsg::Warning(WarningEvent {
            message: "hold the real bounded event queue".to_owned(),
        }),
    })
    .await
    .unwrap();
    let abandoned_owner = StartTransitionCompletion::new();
    {
        let pending = publications.deliver(
            &tx,
            terminal("cancelled-publication"),
            Some(Arc::clone(&abandoned_owner)),
        );
        tokio::pin!(pending);
        assert!(poll!(pending.as_mut()).is_pending());
    }
    assert!(!publications.observation_is_current(None));
    assert_eq!(rx.recv().await.unwrap().id, "capacity");
    let later_owner = StartTransitionCompletion::new();
    publications
        .deliver(
            &tx,
            terminal("cancelled-publication"),
            Some(Arc::clone(&later_owner)),
        )
        .await
        .unwrap();
    later_owner.complete();
    let later = delivery
        .next_with_completion(&rx, &publications)
        .await
        .unwrap();
    later.terminalization.wait().await;
    let observed = later.terminalization.observation().unwrap();
    assert!(!publications.observation_is_current(Some(&observed)));
    assert!(!abandoned_owner.is_complete());
    assert!(rx.is_empty());
}

#[tokio::test]
async fn queued_rollback_invalidates_the_prefix_before_the_listener_consumes_it() {
    let publications = TerminalPublications::default();
    let delivery = PublicEventDelivery::default();
    let (tx, rx) = async_channel::unbounded();
    publications
        .deliver(&tx, terminal("before-rollback"), None)
        .await
        .unwrap();
    let before = delivery
        .next_with_completion(&rx, &publications)
        .await
        .unwrap();
    let observed = before.terminalization.observation().unwrap();
    assert!(publications.observation_is_current(Some(&observed)));
    let rollback: EventMsg = serde_json::from_value(serde_json::json!({
        "type": "thread_rolled_back",
        "num_turns": 1
    }))
    .unwrap();
    publications
        .deliver(
            &tx,
            Event {
                id: "rollback".to_owned(),
                msg: rollback,
            },
            None,
        )
        .await
        .unwrap();
    assert_eq!(rx.len(), 1);
    assert!(!publications.observation_is_current(Some(&observed)));
    assert!(
        delivery
            .next_with_completion(&rx, &publications)
            .await
            .unwrap()
            .terminalization
            .observation()
            .is_none()
    );
    publications
        .deliver(&tx, terminal("after-rollback"), None)
        .await
        .unwrap();
    let later = delivery
        .next_with_completion(&rx, &publications)
        .await
        .unwrap();
    let later_observed = later.terminalization.observation().unwrap();
    assert!(!publications.observation_is_current(Some(&later_observed)));
}

#[tokio::test]
async fn matching_wire_ids_cannot_transfer_an_observation_to_another_runtime() {
    let first = TerminalPublications::default();
    let second = TerminalPublications::default();
    let delivery = PublicEventDelivery::default();
    let (tx, rx) = async_channel::unbounded();
    first
        .deliver(&tx, terminal("same-wire-id"), None)
        .await
        .unwrap();
    let original = delivery.next_with_completion(&rx, &first).await.unwrap();
    let observed = original.terminalization.observation().unwrap();
    assert!(first.observation_is_current(Some(&observed)));
    assert!(!second.observation_is_current(Some(&observed)));
    second
        .deliver(&tx, terminal("same-wire-id"), None)
        .await
        .unwrap();
    let replacement = delivery.next_with_completion(&rx, &second).await.unwrap();
    assert_eq!(
        serde_json::to_vec(&original.event).unwrap(),
        serde_json::to_vec(&replacement.event).unwrap(),
    );
    let replacement_observed = replacement.terminalization.observation().unwrap();
    assert!(!second.observation_is_current(Some(&observed)));
    assert!(!first.observation_is_current(Some(&replacement_observed)));
    assert!(second.observation_is_current(Some(&replacement_observed)));
    assert!(TerminalEventCompletion::default().observation().is_none());
}
