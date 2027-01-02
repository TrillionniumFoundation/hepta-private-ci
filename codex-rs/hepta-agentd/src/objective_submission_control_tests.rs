//! Real signed submissions, control sockets, journal replay and SQLite reads.
//! No invocation-provider or candidate result stub is installed in these tests.

#[path = "objective_submission_wire_tests.rs"]
mod wire;

#[path = "objective_submission_execution_tests.rs"]
mod execution;

use crate::ObjectiveMemoryQueryV1;
use crate::ObjectiveMemoryReadResultV1;
use crate::ObjectiveMemorySubmissionV1;
use crate::ObjectiveMemorySubmitOutcomeV1;
use codex_hepta_cognitive_store::DurableCognitiveStore;

use pretty_assertions::assert_eq;

use super::*;

async fn attach_fixture(fixture: Fixture) -> CandidateFixture {
    let owner = Arc::new(
        AgentdObjectiveInputOwnerV1::new(
            fixture.state.identity().agent_id.clone(),
            fixture.state.identity().spawn_generation,
            ObjectiveInputCapacityV1 {
                maximum_records: 8,
                maximum_objective_bytes: 1_048_576,
            },
        )
        .expect("real Objective observation owner"),
    );
    let (client, cancellation, server) = attach(&fixture, Arc::clone(&owner)).await;
    CandidateFixture {
        fixture,
        owner,
        client,
        cancellation,
        server,
        unprepared: false,
    }
}

async fn production_fixture() -> CandidateFixture {
    attach_fixture(Fixture::with_profile(ServingProfile::Production).await).await
}

fn query(text: &str) -> ObjectiveMemoryQueryV1 {
    ObjectiveMemoryQueryV1 {
        query: text.to_string(),
        limit: 4,
    }
}

fn published(result: ObjectiveMemorySubmitOutcomeV1) -> ObjectiveMemorySubmissionV1 {
    let ObjectiveMemorySubmitOutcomeV1::Published { observation } = result else {
        panic!("expected the real publication observation");
    };
    observation
}

fn journal_bytes(test: &CandidateFixture) -> Vec<u8> {
    std::fs::read(
        test.fixture
            .state
            .identity()
            .home_root
            .join("objective-run-start-v1/journal.bin"),
    )
    .expect("actual durable Objective journal")
}

async fn reopen(test: CandidateFixture, profile: ServingProfile) -> CandidateFixture {
    let CandidateFixture {
        fixture,
        owner,
        client,
        cancellation,
        server,
        ..
    } = test;
    cancellation.cancel();
    server
        .await
        .expect("old server task")
        .expect("old server shutdown");
    drop(client);
    drop(owner);
    let Fixture {
        _temp,
        state,
        config,
        cognitive,
        registry,
        key,
        trust_file,
        checkpoint_file,
    } = fixture;
    let identity = state.identity().clone();
    drop(state);
    let cognitive = Arc::try_unwrap(cognitive)
        .unwrap_or_else(|_| panic!("old CognitiveStore still has a live owner"));
    cognitive.close().await;
    let state = Arc::new(
        crate::AgentdState::new_with_intuition_profile(identity, registry.clone(), 16, profile)
            .expect("fresh Agentd owner on the same durable files"),
    );
    state.refresh_generation().expect("actual Fleet generation");
    let cognitive = Arc::new(
        DurableCognitiveStore::open(&state.identity().layout)
            .await
            .expect("reopened SQLite owner"),
    );
    state
        .attach_cognitive_store(Arc::clone(&cognitive))
        .expect("same actual owner");
    state
        .mark_runtime_prerequisites_ready()
        .expect("runtime ready");
    state.mark_app_server_ready().expect("control readiness");
    let ingress = crate::authbus_ingress::TextIngress::open(
        state.identity(),
        trust_file.clone(),
        checkpoint_file.clone(),
    )
    .await
    .expect("original signed ingress and replay witness");
    assert!(state.authbus.set(Arc::new(ingress)).is_ok());
    attach_fixture(Fixture {
        _temp,
        state,
        config,
        cognitive,
        registry,
        key,
        trust_file,
        checkpoint_file,
    })
    .await
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn objective_submission_calls_real_candidates_before_canonical_preparation() {
    let test = production_fixture().await;
    test.seed("lemon orchard evidence").await;
    let request = request(&test.fixture, 1, &["read"]);
    let before = test.cut_digest().await;
    let result = published(
        test.client
            .submit_objective_with_candidates_v1(request.clone(), query("lemon"))
            .await
            .expect("actual production control caller"),
    );
    let captured = test
        .owner
        .get(&id(&request.body.run_id))
        .expect("owner read")
        .expect("real signed capture");
    assert_eq!(
        result.publication.publication_digest,
        captured.record_digest().to_string()
    );
    assert_eq!(
        result.publication.publication_chain_digest,
        captured.chain_digest().to_string()
    );
    assert_eq!(
        result.publication.publication_sequence,
        captured.publication_sequence()
    );
    assert_eq!(
        result.publication.signed_body_digest,
        digest(&serde_json::to_string(&request.body).expect("original signed body")).to_string()
    );
    assert!(!result.publication.idempotent);
    let ObjectiveMemoryReadResultV1::Candidates { observation } = &result.read else {
        panic!("actual Memory candidates");
    };
    assert_eq!(observation.input.objective_id, "capture.1");
    assert_eq!(observation.input.objective_revision, 1);
    assert_eq!(observation.candidates.len(), 1);
    assert_eq!(observation.candidates[0].content, "lemon orchard evidence");
    assert_eq!(test.cut_digest().await, before);
    assert!(
        test.client
            .run_status(request.body.run_id.clone())
            .await
            .expect("real run owner")
            .is_none()
    );
    let journal = journal_bytes(&test);
    let error = test
        .client
        .objective_start(request)
        .await
        .expect_err("missing real downstream owner");
    assert!(
        error
            .to_string()
            .contains("production_product_host_required")
    );
    assert_eq!(journal_bytes(&test), journal);
    assert!(
        test.client
            .run_status(result.publication.run_id)
            .await
            .expect("real run owner")
            .is_none()
    );
    test.stop().await;
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn objective_submission_retains_publication_after_await_refusal_and_exact_retry() {
    for revoke_trust in [false, true] {
        let test = production_fixture().await;
        test.seed("lemon orchard evidence").await;
        let request = request(&test.fixture, 1, &["read"]);
        let hook: Box<dyn FnOnce() + Send> = if revoke_trust {
            test.fixture.trust(true);
            let bytes = std::fs::read(&test.fixture.trust_file).expect("real revoked trust");
            let path = test.fixture.trust_file.clone();
            test.fixture.trust(false);
            Box::new(move || std::fs::write(path, bytes).expect("revoke during actual read"))
        } else {
            let owner = Arc::clone(&test.owner);
            Box::new(move || {
                owner
                    .take(&id("run.capture.1"))
                    .expect("withdraw real publication")
                    .expect("captured input");
            })
        };
        *test
            .fixture
            .state
            .objective_candidates_after_observation
            .lock()
            .expect("hook") = Some(hook);
        let cut = test.cut_digest().await;
        let refused = published(
            test.client
                .submit_objective_with_candidates_v1(request.clone(), query("lemon"))
                .await
                .expect("publication survives the later read refusal"),
        );
        assert!(matches!(
            refused.read,
            ObjectiveMemoryReadResultV1::Refused { .. }
        ));
        assert!(!refused.publication.idempotent);
        assert!(
            test.fixture
                .state
                .objective_candidates_after_observation
                .lock()
                .expect("hook consumed")
                .is_none()
        );
        let journal = journal_bytes(&test);
        assert_eq!(test.cut_digest().await, cut);
        assert!(
            test.client
                .run_status(request.body.run_id.clone())
                .await
                .expect("run owner")
                .is_none()
        );
        test.fixture.trust(false);
        let retried = published(
            test.client
                .submit_objective_with_candidates_v1(request, query("lemon"))
                .await
                .expect("explicit original signed retry"),
        );
        assert!(retried.publication.idempotent);
        assert_eq!(
            retried.publication.publication_digest,
            refused.publication.publication_digest
        );
        assert_eq!(
            retried.publication.publication_sequence,
            refused.publication.publication_sequence
        );
        assert_eq!(
            retried.publication.publication_chain_digest,
            refused.publication.publication_chain_digest
        );
        assert!(matches!(
            retried.read,
            ObjectiveMemoryReadResultV1::Candidates { .. }
        ));
        assert_eq!(journal_bytes(&test), journal);
        assert_eq!(test.cut_digest().await, cut);
        test.stop().await;
    }
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn objective_submission_reopens_original_journal_without_duplicate_publication_or_run() {
    let test = production_fixture().await;
    test.seed("lemon orchard evidence").await;
    let request = request(&test.fixture, 1, &["read"]);
    let first = published(
        test.client
            .submit_objective_with_candidates_v1(request.clone(), query("lemon"))
            .await
            .expect("real first publication"),
    );
    let journal = journal_bytes(&test);
    let cut = test.cut_digest().await;
    let test = reopen(test, ServingProfile::Production).await;
    assert_eq!(journal_bytes(&test), journal);
    assert!(
        test.owner
            .get(&id(&request.body.run_id))
            .expect("new opaque owner")
            .is_none()
    );
    let host = test
        .fixture
        .state
        .objective_runtime
        .get()
        .expect("reopened original journal");
    let generation = test.fixture.state.current_generation().expect("generation");
    let error = host
        .reconcile(&test.fixture.state, generation, now_ms().expect("clock"))
        .await
        .expect_err("production recovery cannot bypass the missing owner");
    assert!(
        error
            .to_string()
            .contains("production_product_host_required")
    );
    assert_eq!(journal_bytes(&test), journal);
    assert!(
        test.client
            .run_status(request.body.run_id.clone())
            .await
            .expect("real run owner")
            .is_none()
    );
    let repeated = published(
        test.client
            .submit_objective_with_candidates_v1(request, query("lemon"))
            .await
            .expect("fresh signed ingress recaptures the actual durable publication"),
    );
    assert!(repeated.publication.idempotent);
    assert_eq!(
        repeated.publication.publication_digest,
        first.publication.publication_digest
    );
    assert_eq!(
        repeated.publication.publication_sequence,
        first.publication.publication_sequence
    );
    assert_eq!(
        repeated.publication.publication_chain_digest,
        first.publication.publication_chain_digest
    );
    assert!(matches!(
        repeated.read,
        ObjectiveMemoryReadResultV1::Candidates { .. }
    ));
    assert_eq!(journal_bytes(&test), journal);
    assert_eq!(test.cut_digest().await, cut);
    assert!(
        test.client
            .run_status(repeated.publication.run_id)
            .await
            .expect("run owner")
            .is_none()
    );
    test.stop().await;
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn objective_submission_query_rejection_precedes_publication_and_signature_stays_required() {
    let test = production_fixture().await;
    let journal = journal_bytes(&test);
    let request = request(&test.fixture, 1, &["read"]);
    for memory in [
        query(""),
        query(&"x".repeat(2049)),
        ObjectiveMemoryQueryV1 {
            query: "lemon".to_string(),
            limit: 0,
        },
    ] {
        let error = test
            .client
            .submit_objective_with_candidates_v1(request.clone(), memory)
            .await
            .expect_err("bounded query before original signed writer")
            .to_string();
        assert!(error.contains("1..2048 byte query"), "{error}");
        assert_eq!(journal_bytes(&test), journal);
    }
    let mut changed = request.clone();
    changed.body.runtime_body_digest = digest("unsigned body change").to_string();
    assert!(
        test.client
            .submit_objective_with_candidates_v1(changed, query("lemon"))
            .await
            .is_err()
    );
    assert_eq!(journal_bytes(&test), journal);
    assert!(
        test.owner
            .get(&id(&request.body.run_id))
            .expect("owner")
            .is_none()
    );
    test.fixture.trust(true);
    assert!(
        test.client
            .submit_objective_with_candidates_v1(request, query("lemon"))
            .await
            .is_err()
    );
    assert_eq!(journal_bytes(&test), journal);
    test.stop().await;
}
