use super::*;
use codex_hepta_agent_protocol::cognitive_learning as wire;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_fleet::AgentLifecycle;
use codex_hepta_memory::RetrievalExecutionContextV1;
use std::assert_eq;
use std::sync::atomic::AtomicUsize;

struct DrainAfterAppend {
    context: Arc<Context>,
    registry: FleetRegistry,
    owner: AgentId,
    calls: AtomicUsize,
    drain_on_call: AtomicUsize,
}

impl CurrentMemoryRetrievalContext for DrainAfterAppend {
    fn current(
        &self,
        owner: &AgentId,
        body_generation: u64,
    ) -> Result<RetrievalExecutionContextV1, String> {
        let context = self.context.current(owner, body_generation)?;
        if self.calls.fetch_add(1, Ordering::SeqCst) == self.drain_on_call.load(Ordering::SeqCst) {
            self.registry
                .compare_and_transition(&self.owner, 2, AgentLifecycle::Draining)
                .map_err(|error| error.to_string())?;
        }
        Ok(context)
    }
}

fn state(
    config: &AgentdConfig,
    registry: FleetRegistry,
    memory: Arc<CognitiveStore>,
) -> Arc<AgentdState> {
    let value =
        Arc::new(AgentdState::new(config.identity().clone(), registry, 16).expect("real State"));
    value
        .cognitive_retrieval_context
        .set(config.cognitive_retrieval_context().expect("provider"))
        .map_err(|_| ())
        .expect("one provider");
    value
        .cognitive_retrieval_learning
        .set(config.cognitive_retrieval_learning().expect("same sink"))
        .map_err(|_| ())
        .expect("one shared sink");
    value
        .attach_cognitive_store(memory)
        .expect("real SQLite owner");
    value
        .mark_runtime_prerequisites_ready()
        .expect("required owners");
    value.refresh_generation().expect("original Fleet");
    value.mark_app_server_ready().expect("ready");
    value
}

fn context_method() -> crate::AgentdMethod {
    crate::AgentdMethod::CognitiveContextWithLearningV2 {
        operation_id: "retrieval-test:941".into(),
        query: "lemon".into(),
        limit: 4,
        expected_ledger_binding_digest: Sha256Digest::for_bytes(b"native-ledger-binding"),
    }
}

fn status_method(
    key: &wire::RetrievalCommitKeyV2,
    body: u64,
    original_operation: u64,
) -> crate::AgentdMethod {
    crate::AgentdMethod::CognitiveRetrievalCommitStatusV2 {
        query: wire::CognitiveRetrievalCommitQueryV2 {
            ledger_binding_digest: Sha256Digest::for_bytes(b"native-ledger-binding"),
            original_body_generation: body,
            operation_id: format!("retrieval-test:{original_operation}"),
            request_digest: Sha256Digest::parse(key.request_digest.clone())
                .expect("original input digest"),
        },
    }
}

#[tokio::test]
async fn final_state_denial_preserves_ack_and_draining_history_uses_original_identity() {
    let Inputs {
        _root,
        config,
        registry,
        path,
        pin,
        expected,
        ..
    } = inputs().await;
    let identity = config.identity().clone();
    let memory = Arc::new(
        CognitiveStore::open(&identity.layout)
            .await
            .expect("actual Memory"),
    );
    let context = Context::seed(&memory, &identity).await;
    let drain = Arc::new(DrainAfterAppend {
        context: Arc::clone(&context),
        registry: registry.clone(),
        owner: identity.agent_id.clone(),
        calls: AtomicUsize::new(0),
        drain_on_call: AtomicUsize::new(usize::MAX),
    });
    let provider: Arc<dyn CurrentMemoryRetrievalContext> = drain.clone();
    let (bootstrap, _activation) = load(&path, pin, &identity).expect("original owner");
    let config = config
        .with_cognitive_retrieval_context(provider)
        .expect("context")
        .with_shared_terminal_process_bootstrap(bootstrap)
        .expect("bootstrap")
        .with_shared_terminal_retrieval_learning()
        .expect("same writer");
    let setup_calls = context.calls.load(Ordering::SeqCst);
    assert!(
        setup_calls > 0,
        "configuration performs a real currentness read"
    );
    drain
        .drain_on_call
        .store(drain.calls.load(Ordering::SeqCst) + 3, Ordering::SeqCst);
    let state = state(&config, registry.clone(), memory);
    let response = state
        .response(941, 1, context_method())
        .await
        .expect("typed failure");
    let crate::AgentdPayload::CognitiveContextWithLearningV2(failed) = response.payload else {
        panic!("typed context reply");
    };
    assert!(failed.context.is_none());
    assert_eq!(
        failed.failure,
        Some(wire::CognitiveLearningFailureV2::CurrentPermission)
    );
    let wire::RetrievalCommitEvidenceV2::Committed {
        assignment: Some(assignment),
        append,
        witness_acknowledged: true,
    } = &failed.learning.evidence
    else {
        panic!("original known ACK survives State denial");
    };
    assert!(
        assignment.context_exposed,
        "assignment is not a socket-delivery claim"
    );
    assert_eq!(append.sequence, 2);
    assert_eq!(failed.learning.key.original_body_generation, 1);
    assert_eq!(response.current_generation, 3);
    let before = learning_bytes(_root.path());
    let response = state
        .response(942, 1, status_method(&failed.learning.key, 1, 941))
        .await
        .expect("Draining reconciliation");
    assert_eq!(response.request_id, 942);
    assert_eq!(response.spawn_generation, 1);
    assert_eq!(response.current_generation, 3);
    let crate::AgentdPayload::CognitiveRetrievalCommitStatusV2(status) = response.payload else {
        panic!("typed history");
    };
    assert!(status.failure.is_none());
    assert_eq!(status.learning.key, failed.learning.key);
    let wire::RetrievalCommitEvidenceV2::Observed {
        original_predecessor,
        append: observed,
        assignment: stored,
        witness_acknowledged: true,
        prepared_assignment_matched: false,
        ..
    } = status.learning.evidence
    else {
        panic!("historical fact, no recovered context");
    };
    assert_eq!(stored, *assignment);
    assert_eq!(observed.sequence, append.sequence);
    assert_eq!(observed.event_digest, append.event_digest);
    assert_eq!(observed.chain_digest, append.chain_digest);
    assert_eq!(original_predecessor, expected.head_digest.to_string());

    for (body, original) in [(2, 941), (1, 999)] {
        let crate::AgentdPayload::CognitiveRetrievalCommitStatusV2(status) = state
            .response(943, 1, status_method(&failed.learning.key, body, original))
            .await
            .expect("read absent")
            .payload
        else {
            panic!("typed status");
        };
        assert!(matches!(
            status.learning.evidence,
            wire::RetrievalCommitEvidenceV2::NotObserved
        ));
    }
    let crate::AgentdPayload::CognitiveRetrievalCommitStatusV2(stale) = state
        .response(944, 0, status_method(&failed.learning.key, 1, 941))
        .await
        .expect("typed stale rejection")
        .payload
    else {
        panic!("typed status");
    };
    assert_eq!(
        stale.failure,
        Some(wire::CognitiveLearningFailureV2::CurrentPermission)
    );
    assert!(matches!(
        stale.learning.evidence,
        wire::RetrievalCommitEvidenceV2::Unavailable
    ));
    assert_eq!(
        context.calls.load(Ordering::SeqCst),
        setup_calls + 4,
        "configuration plus four current-main runtime checks; history adds none"
    );
    assert_eq!(learning_bytes(_root.path()), before);
    registry
        .compare_and_transition(&identity.agent_id, 3, AgentLifecycle::Stopped)
        .expect("original owner stopped");
    let crate::AgentdPayload::CognitiveRetrievalCommitStatusV2(stopped) = state
        .response(945, 1, status_method(&failed.learning.key, 1, 941))
        .await
        .expect("typed fenced rejection")
        .payload
    else {
        panic!("typed status");
    };
    assert_eq!(
        stopped.failure,
        Some(wire::CognitiveLearningFailureV2::CurrentPermission)
    );
    assert!(matches!(
        stopped.learning.evidence,
        wire::RetrievalCommitEvidenceV2::Unavailable
    ));
    assert_eq!(learning_bytes(_root.path()), before);
}

#[tokio::test]
async fn wrong_prebound_owner_pin_never_appends_and_status_never_retrieves() {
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
            .expect("Memory"),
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
    assert!(
        setup_calls > 0,
        "configuration validates the actual provider"
    );
    let state = state(&config, registry, memory);
    let before = learning_bytes(_root.path());
    let wrong_pin = Sha256Digest::for_bytes(b"another-original-ledger");
    let crate::AgentdPayload::CognitiveContextWithLearningV2(failed) = state
        .response(
            951,
            1,
            crate::AgentdMethod::CognitiveContextWithLearningV2 {
                operation_id: "retrieval-test:951".into(),
                query: "lemon".into(),
                limit: 4,
                expected_ledger_binding_digest: wrong_pin.clone(),
            },
        )
        .await
        .expect("typed owner mismatch")
        .payload
    else {
        panic!("typed context");
    };
    assert!(failed.context.is_none());
    assert!(failed.failure.is_some());
    assert!(matches!(
        failed.learning.evidence,
        wire::RetrievalCommitEvidenceV2::NotSubmitted
    ));
    let calls = context.calls.load(Ordering::SeqCst);
    assert_eq!(
        calls, setup_calls,
        "wrong pin adds no runtime Memory retrieval"
    );
    let crate::AgentdPayload::CognitiveRetrievalCommitStatusV2(status) = state
        .response(
            952,
            1,
            crate::AgentdMethod::CognitiveRetrievalCommitStatusV2 {
                query: wire::CognitiveRetrievalCommitQueryV2 {
                    ledger_binding_digest: wrong_pin,
                    original_body_generation: 1,
                    operation_id: "retrieval-test:951".into(),
                    request_digest: Sha256Digest::parse(failed.learning.key.request_digest.clone())
                        .expect("input digest"),
                },
            },
        )
        .await
        .expect("typed read rejection")
        .payload
    else {
        panic!("typed status");
    };
    assert_eq!(
        status.failure,
        Some(wire::CognitiveLearningFailureV2::RecoveryUnavailable)
    );
    assert!(matches!(
        status.learning.evidence,
        wire::RetrievalCommitEvidenceV2::Unavailable
    ));
    assert_eq!(context.calls.load(Ordering::SeqCst), calls);
    assert_eq!(learning_bytes(_root.path()), before);
}

#[cfg(unix)]
#[path = "client_cognitive_learning_tests.rs"]
mod client;

#[path = "state_cognitive_operation_tests.rs"]
mod operations;

#[cfg(unix)]
#[path = "native_retrieval_context_tests.rs"]
mod native_retrieval;
