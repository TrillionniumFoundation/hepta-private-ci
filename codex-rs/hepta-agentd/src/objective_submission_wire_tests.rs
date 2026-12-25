//! Complete actual control frames and unchanged development recovery.

use tokio::io::AsyncBufReadExt;
use tokio::io::AsyncWriteExt;
use tokio::io::BufReader;

use pretty_assertions::assert_eq;

use super::*;

async fn raw_submission(
    test: &CandidateFixture,
    request: AuthBusObjectiveIngress,
    memory: ObjectiveMemoryQueryV1,
) -> (crate::AgentdResponse, Vec<u8>) {
    let stream = codex_uds::UnixStream::connect(&test.fixture.state.identity().control_socket)
        .await
        .expect("real authenticated local socket");
    let (reader, mut writer) = tokio::io::split(stream);
    let request = crate::AgentdRequest {
        schema_version: crate::AGENTD_CONTROL_SCHEMA_VERSION,
        request_id: 91,
        spawn_generation: test.fixture.state.identity().spawn_generation,
        method: crate::AgentdMethod::ObjectiveSubmitWithCandidatesV1 { request, memory },
    };
    let mut bytes = serde_json::to_vec(&request).expect("actual wire request");
    bytes.push(b'\n');
    writer
        .write_all(&bytes)
        .await
        .expect("actual control write");
    let mut response = Vec::new();
    BufReader::new(reader)
        .read_until(b'\n', &mut response)
        .await
        .expect("actual reply");
    assert!(response.ends_with(b"\n"));
    (
        serde_json::from_slice(&response).expect("actual typed reply"),
        response,
    )
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn objective_submission_bounds_the_actual_envelope_without_losing_publication() {
    // Measure the real current reader's envelope, then provide real Memory
    // content that fits that old read but not the added publication envelope.
    let probe = production_fixture().await;
    probe.seed("lemon ").await;
    let measured = published(
        probe
            .client
            .submit_objective_with_candidates_v1(
                request(&probe.fixture, 1, &["read"]),
                query("lemon"),
            )
            .await
            .expect("actual size observation"),
    );
    let ObjectiveMemoryReadResultV1::Candidates { observation } = measured.read else {
        panic!("actual measured Memory read");
    };
    assert_eq!(observation.candidates.len(), 1);
    let current_bytes = serde_json::to_vec(&observation)
        .expect("actual observation")
        .len();
    let content_bytes = crate::MAX_COGNITIVE_CONTEXT_BYTES - current_bytes
        + observation.candidates[0].content.len()
        - 128;
    probe.stop().await;

    let test = production_fixture().await;
    test.seed(&format!("lemon {}", "x".repeat(content_bytes - 6)))
        .await;
    let (response, bytes) =
        raw_submission(&test, request(&test.fixture, 1, &["read"]), query("lemon")).await;
    assert!(bytes.len() <= crate::MAX_COGNITIVE_CONTEXT_BYTES);
    let crate::AgentdPayload::ObjectiveMemorySubmissionV1(result) = response.payload else {
        panic!("publication survives envelope bound");
    };
    assert!(
        matches!(&result.read, ObjectiveMemoryReadResultV1::Refused { code, .. }
        if code == "candidate_response_too_large")
    );
    assert_eq!(
        result.submission_digest,
        result.recompute_digest().expect("full receipt binding")
    );
    let actual = test
        .owner
        .get(&id("run.capture.1"))
        .expect("owner")
        .expect("published record");
    assert_eq!(
        actual.record_digest().to_string(),
        result.publication.publication_digest
    );
    let journal = journal_bytes(&test);
    let old_read = test
        .client
        .cognitive_candidates_for_objective_v1(
            "capture.1".to_string(),
            1,
            Some(result.publication.publication_digest),
            "lemon".to_string(),
            4,
        )
        .await
        .expect("same real observation fits the original B16 response");
    assert_eq!(old_read.candidates.len(), 1);
    assert!(
        serde_json::to_vec(&old_read)
            .expect("original bounded payload")
            .len()
            < crate::MAX_COGNITIVE_CONTEXT_BYTES
    );
    assert_eq!(journal_bytes(&test), journal);
    test.stop().await;
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn objective_submission_preserves_explicit_abstain_and_concurrent_query_bindings() {
    let test = production_fixture().await;
    test.seed("lemon orchard evidence").await;
    let request = request(&test.fixture, 1, &["read"]);
    let first = test
        .client
        .submit_objective_with_candidates_v1(request.clone(), query("lemon"));
    let second = test
        .client
        .submit_objective_with_candidates_v1(request.clone(), query("orchard"));
    let (first, second) = tokio::join!(first, second);
    let first = published(first.expect("first real concurrent query"));
    let second = published(second.expect("second real concurrent query"));
    assert_ne!(first.query_sha256, second.query_sha256);
    assert_ne!(first.submission_digest, second.submission_digest);
    assert_eq!(
        first.publication.publication_digest,
        second.publication.publication_digest
    );
    assert_eq!(
        first.publication.publication_sequence,
        second.publication.publication_sequence
    );
    assert_ne!(first.publication.idempotent, second.publication.idempotent);
    assert!(matches!(
        first.read,
        ObjectiveMemoryReadResultV1::Candidates { .. }
    ));
    assert!(matches!(
        second.read,
        ObjectiveMemoryReadResultV1::Candidates { .. }
    ));
    let before = test.cut_digest().await;
    let abstain = published(
        test.client
            .submit_objective_with_candidates_v1(
                super::request(&test.fixture, 2, &[]),
                query("lemon"),
            )
            .await
            .expect("actual empty legal-action admission"),
    );
    assert!(matches!(
        abstain.read,
        ObjectiveMemoryReadResultV1::ExplicitAbstain
    ));
    assert_eq!(test.cut_digest().await, before);
    assert!(
        test.client
            .run_status(abstain.publication.run_id)
            .await
            .expect("run owner")
            .is_none()
    );
    test.stop().await;
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn objective_submission_keeps_development_replay_explicit_and_idempotent() {
    let test = attach_fixture(Fixture::with_profile(ServingProfile::Development).await).await;
    let request = request(&test.fixture, 1, &["read"]);
    let first = published(
        test.client
            .submit_objective_with_candidates_v1(request.clone(), query("lemon"))
            .await
            .expect("authorized RunStart plus candidate observation"),
    );
    assert!(
        test.client
            .run_status(request.body.run_id.clone())
            .await
            .expect("run owner")
            .is_none()
    );
    let journal = journal_bytes(&test);
    let test = reopen(test, ServingProfile::Development).await;
    let host = test
        .fixture
        .state
        .objective_runtime
        .get()
        .expect("recovered journal owner");
    let generation = test
        .fixture
        .state
        .current_generation()
        .expect("Fleet generation");
    host.reconcile(&test.fixture.state, generation, now_ms().expect("clock"))
        .await
        .expect("unchanged explicit development compatibility recovery");
    let run = test
        .client
        .run_status(request.body.run_id.clone())
        .await
        .expect("run owner")
        .expect("original compatibility projection is allowed by this profile");
    host.reconcile(&test.fixture.state, generation, now_ms().expect("clock"))
        .await
        .expect("same original replay");
    assert_eq!(
        test.client
            .run_status(request.body.run_id.clone())
            .await
            .expect("run owner"),
        Some(run.clone())
    );
    let retry = published(
        test.client
            .submit_objective_with_candidates_v1(request, query("lemon"))
            .await
            .expect("explicit idempotent signed retry"),
    );
    assert!(retry.publication.idempotent);
    assert_eq!(
        retry.publication.publication_digest,
        first.publication.publication_digest
    );
    assert_eq!(journal_bytes(&test), journal);
    assert_eq!(
        test.client
            .run_status(retry.publication.run_id)
            .await
            .expect("run owner"),
        Some(run)
    );
    test.stop().await;
}
