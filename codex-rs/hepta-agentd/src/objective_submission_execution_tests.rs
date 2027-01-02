//! Cancellation after a real candidate observation retains the original signed publication.

use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;
use std::time::Duration;
use std::time::Instant;

use pretty_assertions::assert_eq;
use pretty_assertions::assert_ne;

use super::*;

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn objective_submission_cancel_after_observation_retains_publication_without_delivery() {
    let test = production_fixture().await;
    test.seed("lemon original submission execution evidence")
        .await;
    let request = request(&test.fixture, /*sequence*/ 1, &["read"]);
    let run_id = request.body.run_id.clone();
    let before_cut = test.cut_digest().await;
    let before_journal = journal_bytes(&test);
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
    let response = test
        .fixture
        .state
        .response_with_execution(
            /*request_id*/ 1,
            test.fixture.state.identity().spawn_generation,
            crate::AgentdMethod::ObjectiveSubmitWithCandidatesV1 {
                request: request.clone(),
                memory: query("lemon"),
            },
            &execution,
        )
        .await
        .expect("the signed publication survives its later cancelled candidate read");
    let crate::AgentdPayload::ObjectiveMemorySubmissionV1(submission) = response.payload else {
        panic!("the actual submission route must retain its publication receipt");
    };
    let ObjectiveMemoryReadResultV1::Refused { code, message } = &submission.read else {
        panic!("the original cancelled execution cannot deliver candidates");
    };
    assert_eq!(code, "request_rejected");
    assert!(message.contains("cancelled"), "{message}");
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
    assert_eq!(test.cut_digest().await, before_cut);

    let captured = test
        .owner
        .get(&id(&run_id))
        .expect("the actual Objective owner remains available")
        .expect("the signed publication was not withdrawn by read cancellation");
    let record = captured.record();
    assert_eq!(
        submission.publication.owner_agent_id,
        test.fixture.state.identity().agent_id.to_string()
    );
    assert_eq!(
        submission.publication.spawn_generation,
        test.fixture.state.identity().spawn_generation
    );
    assert_eq!(
        submission.publication.generation,
        record.snapshot.generation
    );
    assert_eq!(submission.publication.run_id, run_id);
    assert_eq!(
        submission.publication.objective_digest,
        record.snapshot.objective_digest.to_string()
    );
    assert_eq!(
        submission.publication.objective_protocol_digest,
        record.objective_function_v1_digest.to_string()
    );
    assert_eq!(
        submission.publication.signed_body_digest,
        digest(&serde_json::to_string(&request.body).expect("original signed body")).to_string()
    );
    assert_eq!(
        submission.publication.publication_digest,
        captured.record_digest().to_string()
    );
    assert_eq!(
        submission.publication.publication_sequence,
        captured.publication_sequence()
    );
    assert_eq!(
        submission.publication.publication_chain_digest,
        captured.chain_digest().to_string()
    );
    assert!(!submission.publication.idempotent);
    assert_eq!(submission.query_sha256, digest("lemon").to_string());
    assert_eq!(submission.requested_limit, 4);
    assert_eq!(
        submission.submission_digest,
        submission
            .recompute_digest()
            .expect("complete refusal and publication binding")
    );
    assert_ne!(journal_bytes(&test), before_journal);
    assert!(
        test.client
            .run_status(run_id)
            .await
            .expect("actual canonical run owner")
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
