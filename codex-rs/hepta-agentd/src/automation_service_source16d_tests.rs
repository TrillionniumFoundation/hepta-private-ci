//! Original source FixedInterval cancellation scenario, using the shared owner fixture.

use super::*;

#[tokio::test]
async fn cancellation_preserves_in_flight_queue_ack_before_scheduler_exit() {
    let fixture = fixture().await;
    fixture
        .registry
        .compare_and_transition(&fixture.identity.agent_id, 1, AgentLifecycle::Running)
        .expect("running");
    fixture.state.refresh_generation().expect("generation");
    let cognitive =
        codex_hepta_cognitive_store::DurableCognitiveStore::open(&fixture.identity.layout)
            .await
            .expect("real cognitive owner");
    fixture
        .state
        .attach_cognitive_store(Arc::new(cognitive))
        .expect("owner attachment");
    fixture
        .state
        .mark_runtime_prerequisites_ready()
        .expect("owner prerequisites");
    fixture.state.mark_app_server_ready().expect("ready");
    fixture.store.create_task(&draft()).await.expect("task");
    let queue = Arc::new(DelayedQueue {
        entered: Notify::new(),
        release: Notify::new(),
        completed: AtomicUsize::new(0),
    });
    let scheduler = AutomationScheduler::new(
        fixture.store.clone(),
        Arc::clone(&queue),
        1,
        Duration::from_secs(30),
        Duration::from_secs(2),
    )
    .expect("real scheduler");
    let stop = CancellationToken::new();
    let mut task = tokio::spawn(run_scheduler_loop(
        scheduler,
        Arc::clone(&fixture.state),
        stop.clone(),
        Duration::from_millis(1),
    ));
    timeout(Duration::from_secs(2), queue.entered.notified())
        .await
        .expect("queue admission");
    stop.cancel();
    assert!(timeout(Duration::from_millis(30), &mut task).await.is_err());
    queue.release.notify_one();
    timeout(Duration::from_secs(2), task)
        .await
        .expect("bounded drain")
        .expect("task join")
        .expect("scheduler exit");
    assert_eq!(queue.completed.load(Ordering::SeqCst), 1);
    let status = fixture.store.timer_status().await.expect("owner outcome");
    assert_eq!(status.uncertain_dispatches, 0);
    assert_eq!(status.leased_occurrences, 0);
    fixture.store.close().await;
}
