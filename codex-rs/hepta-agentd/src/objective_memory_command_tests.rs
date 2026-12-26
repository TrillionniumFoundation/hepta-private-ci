//! The exact file-command function called by the binary, with real signed
//! Objective publication, control socket and SQLite owners; no response stub.

#[path = "objective_memory_binary_tests.rs"]
mod binary;

use std::io::Write;

use pretty_assertions::assert_eq;

use crate::ObjectiveMemoryCandidatesV1;
use crate::ObjectiveMemoryReadResultV1;
use crate::ObjectiveMemorySubmissionV1;
use crate::ObjectiveMemorySubmitOutcomeV1;
use crate::run_objective_memory_command_v1;

use super::*;

async fn bounded_fixture(maximum_records: usize) -> CandidateFixture {
    attach_bounded_fixture(
        Fixture::with_profile(ServingProfile::Production).await,
        maximum_records,
    )
    .await
}

async fn attach_bounded_fixture(fixture: Fixture, maximum_records: usize) -> CandidateFixture {
    let owner = Arc::new(
        AgentdObjectiveInputOwnerV1::new(
            fixture.state.identity().agent_id.clone(),
            fixture.state.identity().spawn_generation,
            ObjectiveInputCapacityV1 {
                maximum_records,
                maximum_objective_bytes: 1_048_576,
            },
        )
        .expect("bounded real observation owner"),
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

async fn command(
    fixture: &Fixture,
    operation: serde_json::Value,
) -> Result<Vec<u8>, crate::AgentdError> {
    let identity = fixture.state.identity();
    let request = json!({
        "schema_version": 1,
        "control_socket": identity.control_socket,
        "expected_agent_id": identity.agent_id.as_str(),
        "spawn_generation": identity.spawn_generation,
        "operation": operation,
    });
    let mut file = tempfile::NamedTempFile::new_in(&identity.run_root).expect("private request");
    file.write_all(&serde_json::to_vec(&request).expect("request JSON"))
        .expect("request bytes");
    let output = run_objective_memory_command_v1(file.path()).await?;
    assert!(output.len() <= crate::MAX_COGNITIVE_CONTEXT_BYTES);
    assert_eq!(output.last(), Some(&b'\n'));
    Ok(output)
}

fn published(output: &[u8]) -> ObjectiveMemorySubmissionV1 {
    let result: ObjectiveMemorySubmitOutcomeV1 =
        serde_json::from_slice(output).expect("original typed outcome");
    let ObjectiveMemorySubmitOutcomeV1::Published { observation } = result else {
        panic!("expected actual publication");
    };
    observation
}

fn journal(fixture: &Fixture) -> Vec<u8> {
    std::fs::read(
        fixture
            .state
            .identity()
            .home_root
            .join("objective-run-start-v1/journal.bin"),
    )
    .expect("actual RunStart journal")
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn objective_memory_command_reads_and_preserves_bounded_publication_on_retry() {
    let test = bounded_fixture(/*maximum_records*/ 1).await;
    test.seed("lemon orchard command evidence").await;
    let signed = request(&test.fixture, /*sequence*/ 1, &["read"]);
    let operation = json!({"method":"submit", "request":signed,
        "memory":{"query":"lemon", "limit":4}});
    let cut = test.cut_digest().await;
    let first = published(
        &command(&test.fixture, operation.clone())
            .await
            .expect("actual file command"),
    );
    let ObjectiveMemoryReadResultV1::Candidates { observation } = &first.read else {
        panic!("actual candidates before canonical preparation");
    };
    assert_eq!(observation.candidates.len(), 1);
    assert_eq!(
        observation.candidates[0].content,
        "lemon orchard command evidence"
    );
    let held = test
        .owner
        .get(&id("run.capture.1"))
        .expect("owner read")
        .expect("signed publication");
    let read = command(
        &test.fixture,
        json!({"method":"read", "objective_id":"capture.1",
        "objective_revision":1, "publication_digest":first.publication.publication_digest,
        "query":"lemon", "limit":4}),
    )
    .await
    .expect("same file entry read route");
    let read: ObjectiveMemoryCandidatesV1 =
        serde_json::from_slice(&read).expect("typed read response");
    assert_eq!(read.input, observation.input);
    assert_eq!(read.candidates, observation.candidates);
    let original_journal = journal(&test.fixture);
    let retry = published(
        &command(&test.fixture, operation)
            .await
            .expect("explicit identical invocation"),
    );
    let mut expected = first.publication.clone();
    expected.idempotent = true;
    assert_eq!(retry.publication, expected);
    assert_eq!(journal(&test.fixture), original_journal);

    let next = published(
        &command(
            &test.fixture,
            json!({"method":"submit",
        "request":request(&test.fixture, /*sequence*/ 2, &["read"]),
        "memory":{"query":"lemon", "limit":4}}),
        )
        .await
        .expect("publication survives full observation cache"),
    );
    assert!(matches!(
        next.read,
        ObjectiveMemoryReadResultV1::Refused { .. }
    ));
    assert_eq!(next.publication.run_id, "run.capture.2");
    assert_eq!(
        test.owner
            .get(&id("run.capture.1"))
            .expect("original owner"),
        Some(held)
    );
    assert!(
        test.owner
            .get(&id("run.capture.2"))
            .expect("capacity refuses new observation")
            .is_none()
    );
    assert!(
        test.owner
            .capacity_refusals()
            .expect("real capacity counter")
            > 0
    );
    assert_eq!(test.cut_digest().await, cut);
    assert!(
        test.client
            .run_status("run.capture.1".to_string())
            .await
            .expect("real run owner")
            .is_none()
    );
    assert!(
        test.client
            .run_status("run.capture.2".to_string())
            .await
            .expect("real run owner")
            .is_none()
    );
    test.stop().await;
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn objective_memory_command_rejects_changed_signature_and_revoked_publication() {
    let test = bounded_fixture(/*maximum_records*/ 2).await;
    let signed = request(&test.fixture, /*sequence*/ 1, &["read"]);
    let first = published(
        &command(
            &test.fixture,
            json!({"method":"submit", "request":signed,
        "memory":{"query":"lemon", "limit":4}}),
        )
        .await
        .expect("actual signed publication"),
    );
    let before = journal(&test.fixture);
    let mut changed = request(&test.fixture, /*sequence*/ 2, &["read"]);
    changed.body.runtime_body_digest = digest("changed without signature").to_string();
    assert!(
        command(
            &test.fixture,
            json!({"method":"submit", "request":changed,
        "memory":{"query":"lemon", "limit":4}})
        )
        .await
        .is_err()
    );
    assert_eq!(journal(&test.fixture), before);
    test.fixture.trust(/*revoked*/ true);
    assert!(
        command(
            &test.fixture,
            json!({"method":"read", "objective_id":"capture.1",
        "objective_revision":1, "publication_digest":first.publication.publication_digest,
        "query":"lemon", "limit":4})
        )
        .await
        .is_err()
    );
    assert_eq!(journal(&test.fixture), before);
    test.stop().await;
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn objective_memory_command_missing_owner_refuses_read_but_keeps_publication() {
    let fixture = Fixture::with_profile(ServingProfile::Production).await;
    let identity = fixture.state.identity();
    let path = identity.home_root.join("objective-command-profile.json");
    std::fs::write(&path, profile_json()).expect("actual Objective profile");
    std::fs::set_permissions(&path, std::fs::Permissions::from_mode(0o600))
        .expect("private profile");
    let host = crate::objective_runtime::ObjectiveRuntimeHost::open(identity, &path)
        .expect("real Objective owner");
    assert!(fixture.state.objective_runtime.set(Arc::new(host)).is_ok());
    assert!(fixture.state.objective_input_owner.get().is_none());
    let cancellation = CancellationToken::new();
    let server = AgentdControlServer::bind(
        identity.control_socket.clone(),
        Arc::clone(&fixture.state),
        cancellation.clone(),
    )
    .await
    .expect("actual unconfigured control owner");
    let server = tokio::spawn(server.run());
    let observation = published(
        &command(
            &fixture,
            json!({"method":"submit",
        "request":request(&fixture, /*sequence*/ 1, &["read"]),
        "memory":{"query":"lemon", "limit":4}}),
        )
        .await
        .expect("original publication outcome"),
    );
    assert!(matches!(
        observation.read,
        ObjectiveMemoryReadResultV1::Refused { .. }
    ));
    let before = journal(&fixture);
    assert!(
        command(
            &fixture,
            json!({"method":"read", "objective_id":"capture.1",
        "objective_revision":1, "publication_digest":observation.publication.publication_digest,
        "query":"lemon", "limit":4})
        )
        .await
        .is_err()
    );
    assert_eq!(journal(&fixture), before);
    assert!(fixture.state.objective_input_owner.get().is_none());
    cancellation.cancel();
    server.await.expect("server task").expect("server closed");
}

#[tokio::test]
async fn objective_memory_command_rejects_oversized_file_before_control_io() {
    let mut file = tempfile::NamedTempFile::new().expect("request file");
    let oversized_len =
        usize::try_from(crate::MAX_CONTROL_FRAME_BYTES + 1).expect("control frame fits usize");
    file.write_all(&vec![b' '; oversized_len])
        .expect("oversized input");
    let error = run_objective_memory_command_v1(file.path())
        .await
        .expect_err("bounded file admission");
    assert!(
        matches!(error, crate::AgentdError::Invalid(message) if message.contains("bounded regular"))
    );
}
