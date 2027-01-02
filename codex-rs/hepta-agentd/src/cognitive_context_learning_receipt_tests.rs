use super::*;
use crate::cognitive_retrieval_learning::RetrievalCommitQueryV2;
use crate::cognitive_retrieval_learning::RetrievalCommitStateV2;
use pretty_assertions::assert_eq;

#[tokio::test]
async fn real_sqlite_wrapper_failure_keeps_ack_and_complete_original_intent() {
    let Inputs {
        _root,
        config,
        path,
        pin,
        expected,
        ..
    } = inputs().await;
    let identity = config.identity().clone();
    let memory = CognitiveStore::open(&identity.layout)
        .await
        .expect("original Memory");
    let context = Context::seed(&memory, &identity).await;
    let provider: Arc<dyn CurrentMemoryRetrievalContext> = context.clone();
    let (bootstrap, _activation) = load(&path, pin, &identity).expect("same original owners");
    let config = config
        .with_cognitive_retrieval_context(Arc::clone(&provider))
        .expect("provider")
        .with_shared_terminal_process_bootstrap(bootstrap)
        .expect("bootstrap")
        .with_shared_terminal_retrieval_learning()
        .expect("same writer");
    let sink = config
        .cognitive_retrieval_learning()
        .expect("original adapter");
    // Configuration validates the real provider first. Keep that cost; arm
    // relative to its completed calls, without resetting the total counter.
    let setup_calls = context.calls.load(Ordering::SeqCst);
    assert!(setup_calls > 0);
    // `fetch_add` returns the prior count. Runtime offsets 0/1/2/3 are
    // admission, core, authenticated plan, and post-ACK; inject at the last one.
    context
        .mutate_on_call
        .store(setup_calls + 3, Ordering::SeqCst);
    let key = RetrievalCommitQueryV2::for_request(
        identity.agent_id.clone(),
        identity.spawn_generation,
        codex_hepta_types::StableId::new("wrapper:913").expect("original operation"),
        digest("native-ledger-binding"),
        "lemon",
        4,
    )
    .expect("host pin");
    let completion = crate::cognitive_context::read_with_learning_receipt(
        crate::cognitive_context::test_context_plans(),
        &memory,
        key,
        913,
        "lemon",
        4,
        None,
        &provider,
        &sink,
    )
    .await;
    let (result, progress, append_failure) = completion.into_parts();
    assert!(matches!(
        result,
        Err(CognitiveContextError::Store(
            codex_hepta_memory::CognitiveStoreError::Conflict(_)
        ))
    ));
    assert!(append_failure.is_none());
    assert!(progress.acknowledged());
    let RetrievalCommitStateV2::LedgerCommitted {
        append,
        witness_acknowledged: true,
    } = progress.state()
    else {
        panic!("original acknowledged receipt");
    };
    assert_eq!(append.sequence.get(), 2);
    let intent = progress.intent().expect("original complete bridge input");
    assert!(intent.assignment().context_exposed);
    let before = learning_bytes(_root.path());
    let original = sink
        .recover_exact_retrieval_commit(intent)
        .expect("same owner read")
        .expect("actual assignment");
    assert_eq!(original.predecessor, expected.head_digest);
    assert_eq!(original.assignment, *intent.assignment());
    assert_eq!(original.receipt.append.sequence, append.sequence);
    assert_eq!(original.receipt.append.event_digest, append.event_digest);
    assert_eq!(original.receipt.append.chain_digest, append.chain_digest);
    assert_eq!(learning_bytes(_root.path()), before);
    assert_eq!(
        context.calls.load(Ordering::SeqCst),
        setup_calls + 4,
        "configuration plus four current-main runtime checks; history adds none"
    );
}

#[tokio::test]
async fn drift_before_append_retains_not_submitted_and_zero_learning_mutation() {
    let Inputs {
        _root,
        config,
        path,
        pin,
        ..
    } = inputs().await;
    let identity = config.identity().clone();
    let memory = CognitiveStore::open(&identity.layout)
        .await
        .expect("original Memory");
    let context = Context::seed(&memory, &identity).await;
    let provider: Arc<dyn CurrentMemoryRetrievalContext> = context.clone();
    let (bootstrap, _activation) = load(&path, pin, &identity).expect("original owners");
    let config = config
        .with_cognitive_retrieval_context(Arc::clone(&provider))
        .expect("provider")
        .with_shared_terminal_process_bootstrap(bootstrap)
        .expect("bootstrap")
        .with_shared_terminal_retrieval_learning()
        .expect("same writer");
    let sink = config
        .cognitive_retrieval_learning()
        .expect("original adapter");
    let key = RetrievalCommitQueryV2::for_request(
        identity.agent_id.clone(),
        identity.spawn_generation,
        codex_hepta_types::StableId::new("wrapper:914").expect("original operation"),
        digest("native-ledger-binding"),
        "lemon",
        4,
    )
    .expect("host pin");
    let before = learning_bytes(_root.path());
    let setup_calls = context.calls.load(Ordering::SeqCst);
    assert!(setup_calls > 0);
    context
        .mutate_on_call
        .store(setup_calls + 1, Ordering::SeqCst);
    let (result, progress, append_failure) = crate::cognitive_context::read_with_learning_receipt(
        crate::cognitive_context::test_context_plans(),
        &memory,
        key,
        914,
        "lemon",
        4,
        None,
        &provider,
        &sink,
    )
    .await
    .into_parts();
    assert!(result.is_err());
    assert!(matches!(
        progress.state(),
        RetrievalCommitStateV2::NotSubmitted
    ));
    assert!(progress.intent().is_none());
    assert!(append_failure.is_none());
    assert_eq!(learning_bytes(_root.path()), before);
}
