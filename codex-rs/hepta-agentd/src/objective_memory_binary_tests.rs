//! Spawn the actual workspace binary against the real signed control/SQLite
//! fixture. No subprocess result, publication or candidate response is mocked.

use std::ffi::OsStr;
use std::process::Output;
use std::process::Stdio;

use codex_hepta_cognitive_store::DurableCognitiveStore;
use codex_utils_cargo_bin::cargo_bin;
use pretty_assertions::assert_eq;
use tokio::io::AsyncRead;
use tokio::io::AsyncReadExt;

use super::*;

async fn bounded_read(stream: impl AsyncRead + Unpin, limit: usize) -> std::io::Result<Vec<u8>> {
    let mut bytes = Vec::new();
    stream
        .take(u64::try_from(limit).expect("bounded pipe fits u64") + 1)
        .read_to_end(&mut bytes)
        .await?;
    if bytes.len() > limit {
        return Err(std::io::Error::other("binary output exceeds its bound"));
    }
    Ok(bytes)
}

async fn binary(arguments: &[&OsStr]) -> Output {
    let child_home = tempfile::tempdir().expect("private arg0 home");
    let mut command = tokio::process::Command::new(
        cargo_bin("codex-hepta-agentd").expect("actual Agentd support binary must be built"),
    );
    command
        .arg("objective-memory")
        .args(arguments)
        .env("CODEX_HOME", child_home.path())
        .stdin(Stdio::null())
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .kill_on_drop(true);
    // Only the child environment changes: one-shot dispatch must precede
    // daemon-only identity loading. The fixture owns the real control socket.
    for name in [
        "HEPTA_AGENT_ID",
        "HEPTA_AGENT_GENERATION",
        "HEPTA_AGENT_HOME",
        "HEPTA_AGENT_RUN_ROOT",
        codex_hepta_paths::HEPTA_FLEET_ROOT_ENV,
    ] {
        command.env_remove(name);
    }
    let mut child = command.spawn().expect("actual Agentd child");
    let stdout = child.stdout.take().expect("stdout pipe");
    let stderr = child.stderr.take().expect("stderr pipe");
    let (stdout, stderr) = match tokio::try_join!(
        bounded_read(stdout, crate::MAX_COGNITIVE_CONTEXT_BYTES),
        bounded_read(
            stderr,
            usize::try_from(crate::MAX_CONTROL_FRAME_BYTES).expect("diagnostic bound fits usize"),
        )
    ) {
        Ok(output) => output,
        Err(error) => {
            let killed = child.kill().await;
            let reaped = child.wait().await;
            panic!("bounded child pipes: {error}; kill={killed:?}; wait={reaped:?}");
        }
    };
    Output {
        status: child.wait().await.expect("actual child exit"),
        stdout,
        stderr,
    }
}

fn request_file(fixture: &Fixture, operation: serde_json::Value) -> tempfile::NamedTempFile {
    let identity = fixture.state.identity();
    let request = json!({
        "schema_version":1, "control_socket":identity.control_socket,
        "expected_agent_id":identity.agent_id.as_str(),
        "spawn_generation":identity.spawn_generation, "operation":operation,
    });
    let mut file = tempfile::Builder::new()
        .prefix("objective memory ")
        .suffix(".json")
        .tempfile_in(&identity.run_root)
        .expect("private request path containing spaces");
    file.write_all(&serde_json::to_vec(&request).expect("actual request JSON"))
        .expect("actual request file");
    file
}

async fn invoke(fixture: &Fixture, operation: serde_json::Value) -> Output {
    let file = request_file(fixture, operation);
    binary(&[file.path().as_os_str()]).await
}

fn successful(output: Output) -> Vec<u8> {
    assert!(
        output.status.success(),
        "actual binary failed: {:?}: {}",
        output.status.code(),
        String::from_utf8_lossy(&output.stderr),
    );
    assert!(output.stdout.len() <= crate::MAX_COGNITIVE_CONTEXT_BYTES);
    assert_eq!(output.stdout.last(), Some(&b'\n'));
    assert_eq!(
        output.stdout.iter().filter(|byte| **byte == b'\n').count(),
        1
    );
    let value: serde_json::Value =
        serde_json::from_slice(&output.stdout).expect("one complete JSON value plus LF");
    assert!(value.is_object());
    output.stdout
}

fn refused(output: Output) -> String {
    assert!(!output.status.success());
    assert!(
        output.stdout.is_empty(),
        "failure cannot emit a success observation"
    );
    String::from_utf8(output.stderr).expect("original binary diagnostic")
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn objective_memory_binary_dispatches_signed_submit_and_read() {
    let test = bounded_fixture(/*maximum_records*/ 2).await;
    test.seed("lemon orchard binary evidence").await;
    let cut = test.cut_digest().await;
    let signed = request(&test.fixture, /*sequence*/ 1, &["read"]);
    let first = published(&successful(
        invoke(
            &test.fixture,
            json!({"method":"submit", "request":signed,
            "memory":{"query":"lemon", "limit":4}}),
        )
        .await,
    ));
    let captured = test
        .owner
        .get(&id("run.capture.1"))
        .expect("actual owner read")
        .expect("signed publication");
    assert_eq!(
        first.publication.publication_digest,
        captured.record_digest().to_string()
    );
    assert_eq!(
        first.publication.publication_chain_digest,
        captured.chain_digest().to_string()
    );
    assert_eq!(
        first.publication.publication_sequence,
        captured.publication_sequence()
    );
    let ObjectiveMemoryReadResultV1::Candidates { observation } = &first.read else {
        panic!("real candidates without future Context preparation");
    };
    assert_eq!(observation.candidates.len(), 1);
    assert_eq!(
        observation.candidates[0].content,
        "lemon orchard binary evidence"
    );
    let before = journal(&test.fixture);
    let read = successful(
        invoke(
            &test.fixture,
            json!({"method":"read",
        "objective_id":"capture.1", "objective_revision":1,
        "publication_digest":first.publication.publication_digest,
        "query":"lemon", "limit":4}),
        )
        .await,
    );
    let read: ObjectiveMemoryCandidatesV1 = serde_json::from_slice(&read).expect("typed read");
    assert_eq!(read.input, observation.input);
    assert_eq!(read.candidates, observation.candidates);
    assert_eq!(journal(&test.fixture), before);
    assert_eq!(test.cut_digest().await, cut);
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
async fn objective_memory_binary_rejects_arguments_before_publication() {
    let test = bounded_fixture(/*maximum_records*/ 2).await;
    let before = journal(&test.fixture);
    let cut = test.cut_digest().await;
    let operation = json!({"method":"submit",
        "request":request(&test.fixture, /*sequence*/ 1, &["read"]),
        "memory":{"query":"lemon", "limit":4}});
    let file = request_file(&test.fixture, operation);
    assert!(refused(binary(&[]).await).contains("usage: codex-hepta-agentd objective-memory"));
    assert!(
        refused(binary(&[file.path().as_os_str(), OsStr::new("extra")]).await)
            .contains("accepts one request file")
    );
    let mut oversized = tempfile::NamedTempFile::new_in(&test.fixture.state.identity().run_root)
        .expect("private oversized request");
    let length = usize::try_from(crate::MAX_CONTROL_FRAME_BYTES + 1)
        .expect("fixed control bound fits usize");
    oversized
        .write_all(&vec![b' '; length])
        .expect("over-bound bytes");
    assert!(refused(binary(&[oversized.path().as_os_str()]).await).contains("bounded regular"));
    assert_eq!(journal(&test.fixture), before);
    assert_eq!(test.cut_digest().await, cut);
    assert!(
        test.owner
            .get(&id("run.capture.1"))
            .expect("unchanged publication owner")
            .is_none()
    );
    assert!(
        test.client
            .run_status("run.capture.1".to_string())
            .await
            .expect("unchanged run owner")
            .is_none()
    );
    test.stop().await;
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn objective_memory_binary_preserves_publication_refusal_and_restart() {
    let test = bounded_fixture(/*maximum_records*/ 1).await;
    test.seed("lemon orchard restart evidence").await;
    let cut = test.cut_digest().await;
    published(&successful(
        invoke(
            &test.fixture,
            json!({"method":"submit",
        "request":request(&test.fixture, /*sequence*/ 1, &["read"]),
        "memory":{"query":"lemon", "limit":4}}),
        )
        .await,
    ));
    let before_invalid = journal(&test.fixture);
    let signed = request(&test.fixture, /*sequence*/ 2, &["read"]);
    let mut forged = signed.clone();
    forged.body.runtime_body_digest = digest("changed without signing").to_string();
    refused(
        invoke(
            &test.fixture,
            json!({"method":"submit", "request":forged,
        "memory":{"query":"lemon", "limit":4}}),
        )
        .await,
    );
    assert_eq!(journal(&test.fixture), before_invalid);
    let operation = json!({"method":"submit", "request":signed,
        "memory":{"query":"lemon", "limit":4}});
    let first = published(&successful(invoke(&test.fixture, operation.clone()).await));
    assert!(matches!(
        first.read,
        ObjectiveMemoryReadResultV1::Refused { .. }
    ));
    assert_eq!(first.publication.run_id, "run.capture.2");
    assert!(
        test.owner
            .get(&id("run.capture.2"))
            .expect("full owner")
            .is_none()
    );
    let before = journal(&test.fixture);

    // Close the actual single SQLite owner before reopening the durable files;
    // an extra owner is a test failure, not a reason to clone or skip close.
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
        crate::AgentdState::new_with_intuition_profile(
            identity,
            registry.clone(),
            /*event_capacity*/ 16,
            ServingProfile::Production,
        )
        .expect("fresh Agentd owner on the same durable files"),
    );
    state.refresh_generation().expect("real Fleet generation");
    let cognitive = Arc::new(
        DurableCognitiveStore::open(&state.identity().layout)
            .await
            .expect("reopened SQLite owner"),
    );
    state
        .attach_cognitive_store(Arc::clone(&cognitive))
        .expect("same owner");
    state
        .mark_runtime_prerequisites_ready()
        .expect("runtime ready");
    state.mark_app_server_ready().expect("control ready");
    let ingress = crate::authbus_ingress::TextIngress::open(
        state.identity(),
        trust_file.clone(),
        checkpoint_file.clone(),
    )
    .await
    .expect("original signed ingress and replay witness");
    assert!(state.authbus.set(Arc::new(ingress)).is_ok());
    let test = attach_bounded_fixture(
        Fixture {
            _temp,
            state,
            config,
            cognitive,
            registry,
            key,
            trust_file,
            checkpoint_file,
        },
        /*maximum_records*/ 8,
    )
    .await;
    assert_eq!(journal(&test.fixture), before);
    assert!(
        test.owner
            .get(&id("run.capture.2"))
            .expect("fresh observation owner")
            .is_none()
    );
    let host = test
        .fixture
        .state
        .objective_runtime
        .get()
        .expect("reopened journal");
    let generation = test.fixture.state.current_generation().expect("generation");
    let error = host
        .reconcile(&test.fixture.state, generation, now_ms().expect("clock"))
        .await
        .expect_err("production replay cannot bypass missing downstream owners");
    assert!(
        error
            .to_string()
            .contains("production_product_host_required")
    );
    assert_eq!(journal(&test.fixture), before);

    let repeated = published(&successful(invoke(&test.fixture, operation).await));
    let mut expected = first.publication.clone();
    expected.idempotent = true;
    assert_eq!(repeated.publication, expected);
    let ObjectiveMemoryReadResultV1::Candidates { observation } = repeated.read else {
        panic!("explicit authenticated repeat recaptures the durable publication");
    };
    assert_eq!(observation.candidates.len(), 1);
    assert_eq!(
        observation.candidates[0].content,
        "lemon orchard restart evidence"
    );
    test.fixture.trust(/*revoked*/ true);
    refused(
        invoke(
            &test.fixture,
            json!({"method":"read",
        "objective_id":"capture.2", "objective_revision":1,
        "publication_digest":repeated.publication.publication_digest,
        "query":"lemon", "limit":4}),
        )
        .await,
    );
    assert_eq!(journal(&test.fixture), before);
    assert_eq!(test.cut_digest().await, cut);
    for run in ["run.capture.1", "run.capture.2"] {
        assert!(
            test.client
                .run_status(run.to_string())
                .await
                .expect("real run owner")
                .is_none()
        );
    }
    test.stop().await;
}
