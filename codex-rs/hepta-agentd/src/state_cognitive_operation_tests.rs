use super::*;
use std::assert_eq;
use std::sync::atomic::AtomicBool;

struct BothInitialReads {
    context: Arc<Context>,
    calls: AtomicUsize,
    armed: AtomicBool,
    gate: (std::sync::Mutex<u8>, std::sync::Condvar),
}

impl CurrentMemoryRetrievalContext for BothInitialReads {
    fn current(
        &self,
        owner: &AgentId,
        body_generation: u64,
    ) -> Result<RetrievalExecutionContextV1, String> {
        let value = self.context.current(owner, body_generation)?;
        if self.armed.load(Ordering::SeqCst) && self.calls.fetch_add(1, Ordering::SeqCst) < 2 {
            // Timing-only barrier over the real provider. No fake receipt/owner.
            let (lock, wake) = &self.gate;
            let mut arrived = lock.lock().map_err(|_| "fixture gate poisoned")?;
            *arrived += 1;
            wake.notify_all();
            let (arrived, timeout) = wake
                .wait_timeout_while(arrived, std::time::Duration::from_secs(2), |count| {
                    *count < 2
                })
                .map_err(|_| "fixture gate poisoned")?;
            if timeout.timed_out() && *arrived < 2 {
                return Err("second original request did not reach the bounded gate".into());
            }
        }
        Ok(value)
    }
}

#[tokio::test]
async fn concurrent_initial_operation_reads_twice_but_commits_once_and_returns_one_context() {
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
    let provider = Arc::new(BothInitialReads {
        context: Arc::clone(&context),
        calls: AtomicUsize::new(0),
        armed: AtomicBool::new(false),
        gate: (std::sync::Mutex::new(0), std::sync::Condvar::new()),
    });
    let current: Arc<dyn CurrentMemoryRetrievalContext> = provider.clone();
    let (bootstrap, _activation) = load(&path, pin, &identity).expect("original owner");
    let config = config
        .with_cognitive_retrieval_context(current)
        .expect("context")
        .with_shared_terminal_process_bootstrap(bootstrap)
        .expect("bootstrap")
        .with_shared_terminal_retrieval_learning()
        .expect("same writer");
    let setup_calls = context.calls.load(Ordering::SeqCst);
    assert!(
        setup_calls > 0,
        "keep the real configuration read in the total"
    );
    provider.armed.store(true, Ordering::SeqCst);
    let state = state(&config, registry, memory);
    // Both calls pass the historical precheck before either leaves its initial
    // provider read. Absence is not a durable operation claim or single-flight.
    let (a, b) = tokio::time::timeout(std::time::Duration::from_secs(5), async {
        tokio::join!(
            state.response(1, 1, context_method()),
            state.response(2, 1, context_method()),
        )
    })
    .await
    .expect("bounded two-call fixture");
    let a = match a.expect("first typed response").payload {
        crate::AgentdPayload::CognitiveContextWithLearningV2(value) => value,
        _ => panic!("typed A"),
    };
    let b = match b.expect("second typed response").payload {
        crate::AgentdPayload::CognitiveContextWithLearningV2(value) => value,
        _ => panic!("typed B"),
    };
    let (fresh, duplicate) = if a.context.is_some() { (a, b) } else { (b, a) };
    assert!(fresh.context.is_some() && fresh.failure.is_none());
    assert!(
        duplicate.context.is_none(),
        "historical append must not produce a second lease"
    );
    assert_eq!(fresh.learning.key, duplicate.learning.key);
    let wire::RetrievalCommitEvidenceV2::Committed {
        append,
        assignment: Some(assignment),
        ..
    } = fresh.learning.evidence
    else {
        panic!("one fresh append");
    };
    let wire::RetrievalCommitEvidenceV2::Observed {
        append: original,
        assignment: repeated,
        prepared_assignment_matched,
        witness_acknowledged: true,
        ..
    } = duplicate.learning.evidence
    else {
        panic!("other full core read retains original commit");
    };
    // Both reads share the stable operation but have distinct actual RPC and
    // owner-issued publication identities in their authenticated responses.
    // Preserve that real difference instead of normalizing the plan or clock.
    assert!(!prepared_assignment_matched);
    assert_eq!(
        duplicate.failure,
        Some(wire::CognitiveLearningFailureV2::IntentConflict)
    );
    assert_eq!(original.sequence, append.sequence);
    assert_eq!(original.chain_digest, append.chain_digest);
    assert_eq!(repeated, assignment);
    assert_eq!(append.sequence, 2);
    assert_eq!(
        *provider.gate.0.lock().expect("gate"),
        2,
        "two initial retrieval paths"
    );
    assert_eq!(
        context.calls.load(Ordering::SeqCst),
        setup_calls + 7,
        "configuration + two initial + two core + two authenticated-plan + one post-ACK checks; not one attempt"
    );
    let before = learning_bytes(_root.path());
    let status = state
        .response(3, 1, status_method(&fresh.learning.key, 1, 941))
        .await
        .expect("read original");
    assert!(matches!(
        status.payload,
        crate::AgentdPayload::CognitiveRetrievalCommitStatusV2(_)
    ));
    assert_eq!(context.calls.load(Ordering::SeqCst), setup_calls + 7);
    assert_eq!(learning_bytes(_root.path()), before);
}
