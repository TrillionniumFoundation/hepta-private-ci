use super::*;
use codex_hepta_types::StableId;
use std::assert_eq;

fn another_client(fixture: &Server) -> crate::AgentdClient {
    let identity = fixture._config.identity();
    crate::AgentdClient::new(
        fixture
            ._socket_root
            .path()
            .canonicalize()
            .expect("socket root")
            .join("r.sock"),
        identity.agent_id.clone(),
        identity.spawn_generation,
    )
    .expect("new transport client, same real State")
}

#[tokio::test]
async fn two_clients_same_rpc_have_distinct_operations_and_reconnect_keeps_original() {
    let mut fixture = Server::new().await;
    let second = another_client(&fixture);
    let pin = Sha256Digest::for_bytes(b"native-ledger-binding");
    // Fixture operations stand for two different retained caller intents.
    let first = fixture
        .client
        .prepare_cognitive_context_with_learning_v2(
            StableId::new("native:original-a").expect("A"),
            "lemon".into(),
            4,
            pin.clone(),
        )
        .expect("A request");
    let second_request = second
        .prepare_cognitive_context_with_learning_v2(
            StableId::new("native:original-b").expect("B"),
            "lemon".into(),
            4,
            pin.clone(),
        )
        .expect("B request");
    assert_eq!(first.request().request_id, 1);
    assert_eq!(second_request.request().request_id, 1);
    let original_query = first.recovery_query().clone();
    let a = first.send().await.expect("real A");
    let b = second_request.send().await.expect("real B");
    assert!(a.failure.is_none() && b.failure.is_none());
    assert!(a.context.is_some() && b.context.is_some());
    assert_ne!(a.learning.key.record_id, b.learning.key.record_id);
    assert_ne!(a.learning.key.episode_id, b.learning.key.episode_id);
    let wire::RetrievalCommitEvidenceV2::Committed {
        append: a_append, ..
    } = &a.learning.evidence
    else {
        panic!("A is a fresh actual append");
    };
    let wire::RetrievalCommitEvidenceV2::Committed {
        append: b_append, ..
    } = &b.learning.evidence
    else {
        panic!("B is a distinct fresh actual append");
    };
    assert_eq!(a_append.sequence, 2);
    assert_eq!(b_append.sequence, 3);

    drop(second);
    let reconnected = another_client(&fixture);
    let before = learning_bytes(fixture.root.path());
    let calls = fixture.context.calls.load(Ordering::SeqCst);
    assert_eq!(
        calls,
        fixture.setup_calls + 8,
        "configuration plus two original retrievals, four currentness checks each"
    );
    let observed = reconnected
        .cognitive_retrieval_commit_status_v2(original_query.clone())
        .await
        .expect("read original operation after reconnect");
    assert_eq!(observed.learning.key, a.learning.key);
    let wire::RetrievalCommitEvidenceV2::Observed {
        append, witness, ..
    } = &observed.learning.evidence
    else {
        panic!("original history");
    };
    assert_eq!(append.sequence, a_append.sequence);
    assert_eq!(append.chain_digest, a_append.chain_digest);
    assert_eq!(witness.sequence, b_append.sequence);

    // A duplicate initial request with an already-stored operation only returns
    // history. It must not retrieve again or issue a new Context lease.
    let replay = reconnected
        .prepare_cognitive_context_with_learning_v2(
            StableId::new("native:original-a").expect("original A"),
            "lemon".into(),
            4,
            pin.clone(),
        )
        .expect("same original intent")
        .send()
        .await
        .expect("original history");
    assert!(replay.context.is_none());
    assert_eq!(
        replay.failure,
        Some(wire::CognitiveLearningFailureV2::OriginalCommitObserved)
    );
    assert_eq!(replay.learning.key, a.learning.key);
    assert!(matches!(
        replay.learning.evidence,
        wire::RetrievalCommitEvidenceV2::Observed {
            prepared_assignment_matched: false,
            ..
        }
    ));

    for (query, limit) in [("different bounded query", 4), ("lemon", 3)] {
        let rejected = reconnected
            .prepare_cognitive_context_with_learning_v2(
                StableId::new("native:original-a").expect("same operation"),
                query.into(),
                limit,
                pin.clone(),
            )
            .expect("different intent is well formed")
            .send()
            .await
            .expect("typed conflict");
        assert!(rejected.context.is_none());
        assert!(rejected.failure.is_some());
        assert_eq!(rejected.learning.key.record_id, a.learning.key.record_id);
        assert_ne!(rejected.learning.key.episode_id, a.learning.key.episode_id);
        assert!(matches!(
            rejected.learning.evidence,
            wire::RetrievalCommitEvidenceV2::NotSubmitted
        ));
    }
    assert_eq!(
        fixture.context.calls.load(Ordering::SeqCst),
        calls,
        "history and changed-input rejection perform no new retrieval"
    );
    assert_eq!(learning_bytes(fixture.root.path()), before);
    assert_eq!(
        reconnected
            .cognitive_retrieval_commit_status_v2(original_query)
            .await
            .expect("original unchanged")
            .learning,
        observed.learning
    );
    fixture.close().await;
}
