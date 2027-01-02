//! Actual process bootstrap, shared ledger, SQLite retrieval and owner shutdown.
//! Credentials/current policy are test inputs; no model or Observer is dispatched.
use super::*;
use std::sync::atomic::Ordering;

use codex_hepta_learning_ledger::AppendDisposition;
use codex_hepta_learning_ledger::AppendReceipt;
use codex_hepta_learning_ledger::LedgerEvent;
use pretty_assertions::assert_eq;

use crate::CurrentMemoryRetrievalContext;
use crate::cognitive_context::CognitiveContextError;

#[path = "shared_terminal_retrieval_learning_test_support.rs"]
mod support;
use support::Context;
use support::learning_bytes;

#[tokio::test]
async fn signed_chain_and_sqlite_assignment_survive_all_old_owner_drops() {
    let Inputs {
        _root,
        config,
        registry,
        path,
        pin,
        expected,
        signing,
        ..
    } = inputs().await;
    let identity = config.identity().clone();
    let memory = Arc::new(
        CognitiveStore::open(&identity.layout)
            .await
            .expect("local Memory"),
    );
    let context = Context::seed(&memory, &identity).await;
    let provider: Arc<dyn CurrentMemoryRetrievalContext> = context.clone();
    let (bootstrap, activation) = load(&path, pin, &identity).expect("original owners");
    let mut config = config
        .with_cognitive_retrieval_context(provider)
        .expect("current context")
        .with_shared_terminal_process_bootstrap(bootstrap)
        .expect("process owner")
        .with_shared_terminal_retrieval_learning()
        .expect("same writer adapter");
    let sink = config
        .cognitive_retrieval_learning()
        .expect("retrieval sink");
    let weak_sink = Arc::downgrade(&sink);
    let weak_host = Arc::downgrade(&config.intuition_policy_host().expect("host"));
    let weak_memory = Arc::downgrade(&memory);
    let state = Arc::new(AgentdState::new(identity.clone(), registry, 16).expect("state"));
    state
        .intuition_policy
        .set(config.intuition_policy_host().expect("same host"))
        .map_err(|_| ())
        .expect("host attached");
    state
        .cognitive_retrieval_context
        .set(config.cognitive_retrieval_context().expect("provider"))
        .map_err(|_| ())
        .expect("provider attached");
    state
        .cognitive_retrieval_learning
        .set(Arc::clone(&sink))
        .map_err(|_| ())
        .expect("sink attached");
    state
        .attach_cognitive_store(Arc::clone(&memory))
        .expect("same Memory");
    let owner = config
        .take_shared_terminal_process_bootstrap()
        .expect("one owner")
        .compose(Arc::clone(&memory), &identity)
        .expect("real local composition");
    let handle = activation.wait().await.expect("runtime handle");
    state.mark_runtime_prerequisites_ready().expect("stores");
    state
        .refresh_generation()
        .expect("original Fleet generation");
    state.mark_app_server_ready().expect("fixture readiness");
    let cancellation = CancellationToken::new();
    let task = tokio::spawn(owner.run(Arc::clone(&state), cancellation.clone()));
    assert!(
        load(&path, pin, &identity).is_err(),
        "live original writer remains exclusive"
    );
    // The serving State owns publication leases. A global test registry would
    // retain the shared writer after this State and its runtime have stopped.
    let response = crate::cognitive_context::read_with_retrieval_context_and_learning(
        &state.context_plans,
        &memory,
        &identity.agent_id,
        identity.spawn_generation,
        "lemon",
        /*limit*/ 4,
        /*ranker*/ None,
        state.cognitive_retrieval_context.get(),
        state.cognitive_retrieval_learning.get(),
        Some(901),
    )
    .await
    .expect("original SQLite retrieval through shared sink");
    assert_eq!(
        response.items,
        vec![crate::CognitiveContextItem {
            memory_id: context.memory_id.clone(),
            revision: context.revision,
            content: "lemon shared memory".into(),
            content_sha256: context.content_sha256.clone(),
        }]
    );
    let Reply::Snapshot(unacknowledged) = handle.call(Request::Snapshot).await.expect("before ACK")
    else {
        panic!("snapshot before response ACK");
    };
    assert_eq!(*unacknowledged, expected);
    let acknowledged_response =
        crate::cognitive_context::prepare_revalidation_with_retrieval_context(
            &state.context_plans,
            &memory,
            &identity.agent_id,
            &response.snapshot_digest,
            &response.read_digest,
            response.omitted_records,
            &response.items,
            response.plan.as_ref(),
            None,
            identity.spawn_generation,
            state.cognitive_retrieval_context.get(),
        )
        .await
        .expect("original exact-response final use")
        .acknowledge_with_selector()
        .await
        .expect("original explicit ACK through the shared writer");
    assert!(acknowledged_response.retrieval_assignment.is_some());
    let Reply::Snapshot(snapshot) = handle.call(Request::Snapshot).await.expect("same ledger")
    else {
        panic!("snapshot");
    };
    assert_eq!(&snapshot.records()[..1], expected.records());
    assert_eq!(snapshot.records().len(), 2);
    let original_assignment = snapshot.records()[1].clone();
    let LedgerEvent::RetrievalAssignment(assignment) = &original_assignment.event else {
        panic!("retrieval assignment");
    };
    assert!(assignment.context_exposed);
    assert_eq!(
        assignment.delivered_candidate_indices,
        assignment.selected_candidate_indices
    );
    assert_eq!(
        assignment.published_context_digest,
        Some(Digest32::of_bytes(
            &serde_json::to_vec(&response).expect("actual response bytes")
        ))
    );
    assert_eq!(
        original_assignment.predecessor_chain_digest,
        expected.head_digest
    );

    let later = decision("shared-retrieval-later");
    let evidence = signing.sign(
        LearningEvidenceRoleV1::Generator,
        &decision_signing_payload_v2(&later).expect("complete Decision"),
    );
    let Reply::Append(acknowledged) = handle
        .call(Request::Decision {
            predecessor: original_assignment.chain_digest,
            decision: Box::new(later),
            evidence: Box::new(evidence),
        })
        .await
        .expect("original native writer")
    else {
        panic!("append");
    };
    assert_eq!(acknowledged.sequence.get(), 3);
    let Reply::Snapshot(final_snapshot) =
        handle.call(Request::Snapshot).await.expect("final history")
    else {
        panic!("snapshot");
    };
    assert_eq!(
        final_snapshot.records()[2].predecessor_chain_digest,
        original_assignment.chain_digest
    );
    let before = learning_bytes(_root.path());
    cancellation.cancel();
    task.await.expect("join actual owner").expect("clean exit");
    drop(handle);
    drop(state);
    drop(config);
    drop(sink);
    drop(context);
    drop(memory);
    assert!(weak_host.upgrade().is_none());
    assert!(weak_sink.upgrade().is_none());
    assert!(weak_memory.upgrade().is_none());

    // Advance only the independent retained floor to the actual observed ACK.
    // Keep the original signed trust distribution and the original file paths.
    let learning_path = path.parent().expect("root").join("learning.json");
    let mut descriptor: serde_json::Value =
        serde_json::from_slice(&std::fs::read(&learning_path).expect("original descriptor"))
            .expect("descriptor JSON");
    descriptor["acknowledged_sequence"] = json!(acknowledged.sequence.get());
    descriptor["acknowledged_chain_digest"] = json!(acknowledged.chain_digest.to_string());
    let bytes = serde_json::to_vec(&descriptor).expect("retained floor");
    std::fs::write(&learning_path, &bytes).expect("host retained exact ACK");
    let pin = Digest32::of_bytes(&bytes);
    let (restored, verifier) =
        crate::load_shared_terminal_learning_owner_v1(&learning_path, pin, &identity)
            .expect("all previous owner references dropped");
    assert_eq!(verifier.trust_digest(), signing.verifier.trust_digest());
    assert_eq!(
        restored
            .with_writer(|writer| writer.snapshot())
            .expect("owner")
            .expect("history"),
        *final_snapshot
    );
    assert!(crate::load_shared_terminal_learning_owner_v1(&learning_path, pin, &identity).is_err());
    let retry = restored
        .with_writer(|writer| writer.append_retrieval_assignment_current(assignment.clone()))
        .expect("owner")
        .expect("original A after signed B");
    assert_eq!(
        retry,
        AppendReceipt {
            disposition: AppendDisposition::IdempotentReplay,
            sequence: original_assignment.sequence,
            event_digest: original_assignment.event_digest,
            chain_digest: original_assignment.chain_digest,
        }
    );
    let mut changed = assignment.clone();
    changed.recall_packet_digest = digest("changed historical assignment");
    assert!(
        restored
            .with_writer(|writer| { writer.append_retrieval_assignment_current(changed) })
            .expect("owner")
            .is_err()
    );
    assert_eq!(
        restored
            .with_writer(|writer| writer.witness_frontier())
            .expect("owner")
            .expect("original witness")
            .anchor,
        LedgerAnchor {
            sequence: acknowledged.sequence.get(),
            chain_digest: acknowledged.chain_digest
        }
    );
    let reopened_memory = CognitiveStore::open(&identity.layout)
        .await
        .expect("reopen original Memory");
    let readback = crate::cognitive_context::read(
        &reopened_memory,
        &identity.agent_id,
        identity.spawn_generation,
        "lemon",
        /*limit*/ 4,
        /*ranker*/ None,
    )
    .await
    .expect("original persisted content; no learning append");
    assert_eq!(readback.items, response.items);
    assert_eq!(learning_bytes(_root.path()), before);
}

#[tokio::test]
async fn shared_opt_in_preserves_required_inputs_and_both_legacy_exclusions() {
    enum Rejection {
        MissingContext,
        MissingBootstrap,
        DuplicateShared,
        StandaloneBefore,
        StandaloneAfter,
    }
    for rejection in [
        Rejection::MissingContext,
        Rejection::MissingBootstrap,
        Rejection::DuplicateShared,
        Rejection::StandaloneBefore,
        Rejection::StandaloneAfter,
    ] {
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
            .expect("local Memory");
        let context = Context::seed(&memory, &identity).await;
        let (bootstrap, _activation) = load(&path, pin, &identity).expect("original owner");
        let adapter = bootstrap
            .retrieval_learning_for(&identity)
            .expect("derived adapter");
        let before = learning_bytes(_root.path());
        let result = match rejection {
            Rejection::MissingContext => config
                .with_shared_terminal_process_bootstrap(bootstrap)
                .expect("bootstrap")
                .with_shared_terminal_retrieval_learning(),
            Rejection::MissingBootstrap => config
                .with_cognitive_retrieval_context(context)
                .expect("context")
                .with_shared_terminal_retrieval_learning(),
            Rejection::DuplicateShared => config
                .with_cognitive_retrieval_context(context)
                .expect("context")
                .with_shared_terminal_process_bootstrap(bootstrap)
                .expect("bootstrap")
                .with_shared_terminal_retrieval_learning()
                .expect("first opt-in")
                .with_shared_terminal_retrieval_learning(),
            Rejection::StandaloneBefore => config
                .with_cognitive_retrieval_context(context)
                .expect("context")
                .with_cognitive_retrieval_learning(adapter)
                .expect("standalone profile")
                .with_shared_terminal_process_bootstrap(bootstrap),
            Rejection::StandaloneAfter => config
                .with_cognitive_retrieval_context(context)
                .expect("context")
                .with_shared_terminal_process_bootstrap(bootstrap)
                .expect("bootstrap")
                .with_cognitive_retrieval_learning(adapter),
        };
        assert!(result.is_err());
        assert_eq!(learning_bytes(_root.path()), before);
    }
}

#[tokio::test]
async fn adapter_derivation_rejects_changed_identity_and_a_different_original_writer() {
    let Inputs {
        _root,
        config,
        path,
        pin,
        ..
    } = inputs().await;
    let identity = config.identity().clone();
    let (mut bootstrap, _activation) = load(&path, pin, &identity).expect("original owner");
    let before = learning_bytes(_root.path());
    let mut changed_agent = identity.clone();
    changed_agent.agent_id =
        AgentId::parse("00000000-0000-4000-8000-000000000999").expect("other agent");
    let mut changed_generation = identity.clone();
    changed_generation.spawn_generation += 1;
    for changed in [changed_agent, changed_generation] {
        assert!(bootstrap.retrieval_learning_for(&changed).is_err());
    }
    // Another valid fixture has the same agent/generation, but another sole writer.
    let other = Fixture::new(WitnessMode::Writable).await;
    let other_before = learning_bytes(other.root.path());
    bootstrap.host = other
        .config
        .intuition_policy_host()
        .expect("other original host");
    assert!(bootstrap.retrieval_learning_for(&identity).is_err());
    assert_eq!(learning_bytes(_root.path()), before);
    assert_eq!(learning_bytes(other.root.path()), other_before);
}

#[tokio::test]
async fn source_drift_before_shared_assignment_keeps_learning_bytes_unchanged() {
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
        .expect("local Memory");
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
    let before = learning_bytes(_root.path());
    context
        .mutate_on_call
        .store(context.calls.load(Ordering::SeqCst) + 1, Ordering::SeqCst);
    let result = crate::cognitive_context::read_with_retrieval_context_and_learning(
        crate::cognitive_context::test_context_plans(),
        &memory,
        &identity.agent_id,
        identity.spawn_generation,
        "lemon",
        /*limit*/ 4,
        /*ranker*/ None,
        config.cognitive_retrieval_context.as_ref(),
        config.cognitive_retrieval_learning.as_ref(),
        Some(902),
    )
    .await;
    assert!(matches!(
        result,
        Err(CognitiveContextError::Store(
            codex_hepta_memory::CognitiveStoreError::Conflict(_)
        ))
    ));
    assert_eq!(learning_bytes(_root.path()), before);
}

#[path = "cognitive_context_learning_receipt_tests.rs"]
mod receipt;

#[path = "state_cognitive_learning_tests.rs"]
mod typed_state;

#[path = "cognitive_context_publication_bridge_tests.rs"]
mod publication_bridge;
