//! Real signed Objective, SQLite and control-client use of the delivery adapter.

use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;

use pretty_assertions::assert_eq;

use super::*;

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn objective_candidate_delivery_uses_measured_read_without_prepared_context() {
    let test = CandidateFixture::new(/*unprepared*/ true).await;
    test.seed("lemon orchard delivery evidence").await;
    let published = test
        .publish(request(&test.fixture, /*sequence*/ 1, &["read"]))
        .await;
    let before = test.cut_digest().await;
    let reached = Arc::new(AtomicUsize::new(/*v*/ 0));
    let observed = Arc::clone(&reached);
    *test
        .fixture
        .state
        .objective_candidates_after_delivery
        .lock()
        .expect("delivery boundary") = Some(Box::new(move || {
        observed.fetch_add(/*val*/ 1, Ordering::SeqCst);
    }));
    let found = test
        .client
        .cognitive_candidates_for_objective_v1(
            "capture.1".to_string(),
            /*objective_revision*/ 1,
            Some(published.record_digest().to_string()),
            "lemon".to_string(),
            /*limit*/ 4,
        )
        .await
        .expect("real owner read and NDU delivery");
    assert_eq!(reached.load(Ordering::SeqCst), 1);
    assert_eq!(found.candidates.len(), 1);
    assert_eq!(
        found.candidates[0].content,
        "lemon orchard delivery evidence"
    );
    assert_eq!(
        found.input.publication_digest,
        published.record_digest().to_string()
    );
    assert_eq!(
        found.candidate_receipt_digest,
        found.recompute_candidate_receipt().expect("bound bytes")
    );
    assert_eq!(test.cut_digest().await, before);
    assert!(
        test.client
            .run_status("run.capture.1".to_string())
            .await
            .expect("real run owner")
            .is_none()
    );
    assert!(
        test.fixture
            .state
            .cognitive_retrieval_context
            .get()
            .is_none()
    );
    test.stop().await;
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn objective_candidate_delivery_empty_read_preserves_publication_and_abstains() {
    let test = CandidateFixture::new(/*unprepared*/ true).await;
    let published = test
        .publish(request(&test.fixture, /*sequence*/ 1, &["read"]))
        .await;
    let before = test.cut_digest().await;
    let reached = Arc::new(AtomicUsize::new(/*v*/ 0));
    let observed = Arc::clone(&reached);
    *test
        .fixture
        .state
        .objective_candidates_after_delivery
        .lock()
        .expect("delivery boundary") = Some(Box::new(move || {
        observed.fetch_add(/*val*/ 1, Ordering::SeqCst);
    }));
    let found = test
        .client
        .cognitive_candidates_for_objective_v1(
            "capture.1".to_string(),
            /*objective_revision*/ 1,
            Some(published.record_digest().to_string()),
            "no records exist for this query".to_string(),
            /*limit*/ 4,
        )
        .await
        .expect("empty actual owner observation");
    assert_eq!(reached.load(Ordering::SeqCst), 1);
    assert!(found.candidates.is_empty());
    assert_eq!(found.observed_candidates, 0);
    assert_eq!(
        found.input.publication_digest,
        published.record_digest().to_string()
    );
    assert_eq!(
        test.owner
            .get(&id("run.capture.1"))
            .expect("actual publication"),
        Some(published)
    );
    assert_eq!(test.cut_digest().await, before);
    assert!(
        test.client
            .run_status("run.capture.1".to_string())
            .await
            .expect("real run owner")
            .is_none()
    );
    test.stop().await;
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn objective_candidate_delivery_rechecks_real_publication_after_planning() {
    let test = CandidateFixture::new(/*unprepared*/ true).await;
    test.seed("lemon delivery revocation evidence").await;
    let published = test
        .publish(request(&test.fixture, /*sequence*/ 1, &["read"]))
        .await;
    let before = test.cut_digest().await;
    let owner = Arc::clone(&test.owner);
    *test
        .fixture
        .state
        .objective_candidates_after_delivery
        .lock()
        .expect("delivery boundary") = Some(Box::new(move || {
        owner
            .take(&id("run.capture.1"))
            .expect("withdraw actual publication")
            .expect("held publication");
    }));
    let error = test
        .client
        .cognitive_candidates_for_objective_v1(
            "capture.1".to_string(),
            /*objective_revision*/ 1,
            Some(published.record_digest().to_string()),
            "lemon".to_string(),
            /*limit*/ 4,
        )
        .await
        .expect_err("post-plan real owner change must refuse delivery")
        .to_string();
    assert!(
        error.contains("publication was withdrawn or changed"),
        "{error}"
    );
    assert_eq!(test.cut_digest().await, before);
    assert!(
        test.client
            .run_status("run.capture.1".to_string())
            .await
            .expect("real run owner")
            .is_none()
    );
    test.stop().await;
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn objective_candidate_delivery_orders_the_complete_sqlite_cut_before_output_limit() {
    let test = CandidateFixture::new(/*unprepared*/ true).await;
    for index in 0..7 {
        test.seed_with_key(
            &format!("forward-candidate-order-{index}"),
            &format!("lemon ordered evidence record {index}"),
        )
        .await;
    }
    let published = test
        .publish(request(&test.fixture, /*sequence*/ 1, &["read"]))
        .await;
    let before = test.cut_digest().await;
    let access = CognitiveAccess::agent_private(test.fixture.state.identity().agent_id.clone());
    let now = i64::try_from(now_ms().expect("clock") / 1000).expect("seconds");
    let observation = test
        .fixture
        .cognitive
        .observe_memory_retrieval(
            &access,
            &codex_hepta_memory::RetrievalRequest::new("lemon", now),
        )
        .await
        .expect("complete real SQLite observation");
    let mut expected = observation.candidates().to_vec();
    expected.sort_by(|left, right| {
        right
            .reciprocal_rank_score
            .cmp(&left.reciprocal_rank_score)
            .then_with(|| {
                left.revalidation
                    .memory
                    .memory_id
                    .cmp(&right.revalidation.memory.memory_id)
            })
            .then_with(|| {
                left.revalidation
                    .memory
                    .revision
                    .cmp(&right.revalidation.memory.revision)
            })
    });
    assert_eq!(expected.len(), 7);
    let expected = expected
        .into_iter()
        .take(codex_hepta_memory::MAX_RETRIEVAL_RESULTS)
        .map(|candidate| {
            let binding = candidate.revalidation;
            (
                binding.memory.memory_id.as_str().to_string(),
                binding.memory.revision,
                binding.content_sha256.as_str().to_string(),
            )
        })
        .collect::<Vec<_>>();
    let found = test
        .client
        .cognitive_candidates_for_objective_v1(
            "capture.1".to_string(),
            /*objective_revision*/ 1,
            Some(published.record_digest().to_string()),
            "lemon".to_string(),
            /*limit*/ 4,
        )
        .await
        .expect("real candidate route before response truncation");
    let actual = found
        .candidates
        .iter()
        .map(|candidate| {
            (
                candidate.memory_id.clone(),
                candidate.revision,
                candidate.content_sha256.clone(),
            )
        })
        .collect::<Vec<_>>();
    assert_eq!(actual, expected);
    assert_eq!(found.observed_candidates, 7);
    assert_eq!(found.omitted_observed_candidates, 3);
    assert_eq!(
        found.candidate_receipt_digest,
        found
            .recompute_candidate_receipt()
            .expect("original receipt binding")
    );
    assert_eq!(test.cut_digest().await, before);
    test.stop().await;
}
