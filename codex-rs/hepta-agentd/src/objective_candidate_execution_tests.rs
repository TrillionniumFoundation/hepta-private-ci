//! The real Objective candidate route retains the original caller's cancellation.

use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;
use std::time::Duration;
use std::time::Instant;

use pretty_assertions::assert_eq;

use super::*;

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn objective_candidates_cancel_after_sqlite_observation_before_delivery() {
    let test = CandidateFixture::new(/*unprepared*/ true).await;
    test.seed("lemon original execution evidence").await;
    let published = test
        .publish(request(&test.fixture, /*sequence*/ 1, &["read"]))
        .await;
    let before = test.cut_digest().await;
    let cancellation = CancellationToken::new();
    let cancelled_at_observation = cancellation.clone();
    *test
        .fixture
        .state
        .objective_candidates_after_observation
        .lock()
        .expect("original observation boundary") = Some(Box::new(move || {
        cancelled_at_observation.cancel();
    }));
    let deliveries = Arc::new(AtomicUsize::new(/*v*/ 0));
    let delivered = Arc::clone(&deliveries);
    *test
        .fixture
        .state
        .objective_candidates_after_delivery
        .lock()
        .expect("original delivery boundary") = Some(Box::new(move || {
        delivered.fetch_add(/*val*/ 1, Ordering::SeqCst);
    }));
    let execution = crate::NeuralCognitiveExecutionV1::with_deadline(
        Instant::now() + Duration::from_secs(/*secs*/ 2),
        cancellation.clone(),
    );
    let error = test
        .fixture
        .state
        .response_with_execution(
            /*request_id*/ 1,
            test.fixture.state.identity().spawn_generation,
            crate::AgentdMethod::CognitiveCandidatesForObjectiveV1 {
                objective_id: "capture.1".to_string(),
                objective_revision: 1,
                publication_digest: Some(published.record_digest().to_string()),
                query: "lemon".to_string(),
                limit: 4,
            },
            &execution,
        )
        .await
        .expect_err("the original cancelled read must not reach delivery")
        .to_string();
    assert!(error.contains("cancelled"), "{error}");
    assert!(cancellation.is_cancelled());
    assert!(
        test.fixture
            .state
            .objective_candidates_after_observation
            .lock()
            .expect("observation hook consumed")
            .is_none()
    );
    assert_eq!(deliveries.load(Ordering::SeqCst), 0);
    assert_eq!(test.cut_digest().await, before);
    assert_eq!(
        test.owner
            .get(&id("run.capture.1"))
            .expect("original signed publication"),
        Some(published)
    );
    assert!(
        test.client
            .run_status("run.capture.1".to_string())
            .await
            .expect("actual run owner")
            .is_none()
    );
    test.stop().await;
}
