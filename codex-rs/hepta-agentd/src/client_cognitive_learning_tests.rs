use super::*;
use codex_uds::UnixStream;
use std::assert_eq;
use tokio::io::AsyncWriteExt;
use tokio::task::JoinHandle;

struct Server {
    root: tempfile::TempDir,
    _socket_root: tempfile::TempDir,
    _config: AgentdConfig,
    context: Arc<Context>,
    setup_calls: usize,
    client: crate::AgentdClient,
    cancellation: CancellationToken,
    task: Option<JoinHandle<Result<(), crate::AgentdError>>>,
}

impl Server {
    async fn new() -> Self {
        let Inputs {
            _root,
            config,
            registry,
            path,
            pin,
            ..
        } = inputs().await;
        let identity = config.identity().clone();
        let memory = Arc::new(
            CognitiveStore::open(&identity.layout)
                .await
                .expect("real Memory"),
        );
        let context = Context::seed(&memory, &identity).await;
        let provider: Arc<dyn CurrentMemoryRetrievalContext> = context.clone();
        let (bootstrap, _activation) = load(&path, pin, &identity).expect("original owner");
        let config = config
            .with_cognitive_retrieval_context(provider)
            .expect("context")
            .with_shared_terminal_process_bootstrap(bootstrap)
            .expect("bootstrap")
            .with_shared_terminal_retrieval_learning()
            .expect("same writer");
        let setup_calls = context.calls.load(Ordering::SeqCst);
        assert!(setup_calls > 0, "configuration reads the real provider");
        let state = state(&config, registry, memory);
        // An explicit short Unix fixture path avoids Darwin SUN_LEN dependence.
        let socket_root = tempfile::Builder::new()
            .prefix("hepta-r-")
            .tempdir_in("/tmp")
            .expect("short socket root");
        let socket_path = socket_root
            .path()
            .canonicalize()
            .expect("canonical root")
            .join("r.sock");
        let cancellation = CancellationToken::new();
        let server = crate::control::AgentdControlServer::bind(
            socket_path.clone(),
            state,
            cancellation.clone(),
        )
        .await
        .expect("original control server");
        let client =
            crate::AgentdClient::new(socket_path, identity.agent_id, identity.spawn_generation)
                .expect("original client");
        Self {
            root: _root,
            _socket_root: socket_root,
            _config: config,
            context,
            setup_calls,
            client,
            cancellation,
            task: Some(tokio::spawn(server.run())),
        }
    }

    async fn close(&mut self) {
        self.cancellation.cancel();
        if let Some(task) = self.task.take() {
            task.await
                .expect("join original control server")
                .expect("clean stop");
        }
    }
}

impl Drop for Server {
    fn drop(&mut self) {
        self.cancellation.cancel();
    }
}

#[tokio::test]
async fn real_control_socket_carries_ack_and_readonly_history_without_reretrieval() {
    let mut fixture = Server::new().await;
    let prepared = fixture
        .client
        .prepare_cognitive_context_with_learning_v2(
            codex_hepta_types::StableId::new("socket:original").expect("original operation"),
            "lemon".into(),
            4,
            Sha256Digest::for_bytes(b"native-ledger-binding"),
        )
        .expect("allocate original identity");
    let original_request = prepared.request().clone();
    let key = prepared.recovery_query().clone();
    assert_eq!(key.operation_id, "socket:original");
    assert_eq!(original_request.request_id, 1, "RPC is local correlation");
    let received = prepared.send().await.expect("actual typed reply");
    assert!(received.failure.is_none());
    assert!(
        received
            .context
            .as_ref()
            .is_some_and(|context| !context.items.is_empty())
    );
    let wire::RetrievalCommitEvidenceV2::Committed {
        assignment: Some(original),
        append,
        witness_acknowledged: true,
    } = received.learning.evidence
    else {
        panic!("original ACK crossed socket");
    };
    assert_eq!(append.sequence, 2);
    let before = learning_bytes(fixture.root.path());
    let calls = fixture.context.calls.load(Ordering::SeqCst);
    let status = fixture
        .client
        .cognitive_retrieval_commit_status_v2(key.clone())
        .await
        .expect("same owner read-only status");
    let wire::RetrievalCommitEvidenceV2::Observed {
        assignment,
        append: readback,
        witness_acknowledged: true,
        prepared_assignment_matched: false,
        ..
    } = status.learning.evidence
    else {
        panic!("stored fact only");
    };
    assert_eq!(assignment, original);
    assert_eq!(readback.sequence, append.sequence);
    assert_eq!(readback.event_digest, append.event_digest);
    assert_eq!(readback.chain_digest, append.chain_digest);
    assert_eq!(fixture.context.calls.load(Ordering::SeqCst), calls);
    assert_eq!(learning_bytes(fixture.root.path()), before);
    fixture.close().await;

    let prepared = fixture
        .client
        .prepare_cognitive_context_with_learning_v2(
            codex_hepta_types::StableId::new("socket:original").expect("original operation"),
            "lemon".into(),
            4,
            Sha256Digest::for_bytes(b"native-ledger-binding"),
        )
        .expect("original operation transport failure");
    let failed_request = prepared.request().clone();
    let failed_key = prepared.recovery_query().clone();
    let failure = prepared.send().await.expect_err("closed real socket");
    assert_eq!(failure.original_request(), &failed_request);
    assert_eq!(failure.recovery_query(), &failed_key);
    assert!(failure.unmatched_payload().is_none());
    assert_eq!(learning_bytes(fixture.root.path()), before);
}

#[tokio::test]
async fn lost_socket_reply_is_recovered_only_by_querying_original_commit() {
    let mut fixture = Server::new().await;
    let prepared = fixture
        .client
        .prepare_cognitive_context_with_learning_v2(
            codex_hepta_types::StableId::new("socket:original").expect("original operation"),
            "lemon".into(),
            4,
            Sha256Digest::for_bytes(b"native-ledger-binding"),
        )
        .expect("pre-I/O original identity");
    let key = prepared.recovery_query().clone();
    let request = prepared.request().clone();
    drop(prepared);
    let socket = fixture
        ._socket_root
        .path()
        .canonicalize()
        .expect("socket root")
        .join("r.sock");
    let mut stream = UnixStream::connect(socket)
        .await
        .expect("same-UID original socket");
    let mut bytes = serde_json::to_vec(&request).expect("original exact frame");
    bytes.push(b'\n');
    stream.write_all(&bytes).await.expect("send exactly once");
    stream.shutdown().await.expect("finish request");
    drop(stream); // No response is read; the server's original task is not cancelled.

    let status = tokio::time::timeout(std::time::Duration::from_secs(5), async {
        for _ in 0..128 {
            let status = fixture
                .client
                .cognitive_retrieval_commit_status_v2(key.clone())
                .await
                .expect("read original owner");
            match &status.learning.evidence {
                wire::RetrievalCommitEvidenceV2::Observed { .. }
                    if fixture.context.calls.load(Ordering::SeqCst) == fixture.setup_calls + 4 =>
                {
                    return status;
                }
                wire::RetrievalCommitEvidenceV2::Observed { .. }
                | wire::RetrievalCommitEvidenceV2::NotObserved => tokio::task::yield_now().await,
                other => panic!("unexpected read-only status: {other:?}"),
            }
        }
        panic!("original task did not settle within bounded reads");
    })
    .await
    .expect("bounded reconciliation");
    let wire::RetrievalCommitEvidenceV2::Observed {
        append,
        witness_acknowledged: true,
        ..
    } = &status.learning.evidence
    else {
        panic!("actual original ACK");
    };
    assert_eq!(append.sequence, 2);
    assert_eq!(status.learning.key.operation_id, key.operation_id);
    assert_eq!(
        fixture.context.calls.load(Ordering::SeqCst),
        fixture.setup_calls + 4,
        "configuration plus four checks of the one original retrieval"
    );
    let before = learning_bytes(fixture.root.path());
    assert_eq!(
        fixture
            .client
            .cognitive_retrieval_commit_status_v2(key)
            .await
            .expect("second read"),
        status
    );
    assert_eq!(learning_bytes(fixture.root.path()), before);
    fixture.close().await;
}

#[path = "client_cognitive_operation_tests.rs"]
mod operations;
