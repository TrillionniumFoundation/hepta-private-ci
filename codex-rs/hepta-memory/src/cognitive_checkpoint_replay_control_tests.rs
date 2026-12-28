//! Real owner SQLite serialization and the existing test-only protected peer.

use super::*;
use crate::CognitiveAccess;
use crate::CognitiveScope;
use crate::FederationConsumerAccess;
use crate::MemoryDraft;
use crate::SharedExperienceGrantV1;
use crate::SharedExperiencePurposeV1;
use crate::cognitive_test_support::agent_id;
use crate::cognitive_test_support::memory_revision;
use crate::cognitive_test_support::source;
use crate::cognitive_test_support::workspace;
use pretty_assertions::assert_eq;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

#[tokio::test]
async fn replay_withdrawal_refreshes_dirty_after_waiting_behind_current_publication() {
    let fixture = ManagedFixture::new().await;
    let access = CognitiveAccess::agent_private(fixture.writer.owner_agent_id().clone());
    let citation = fixture
        .store
        .append_source(
            &access,
            &source(
                CognitiveScope::AgentPrivate,
                /*event_key*/ "managed.replay.control",
                /*content*/ "original replay source",
            ),
        )
        .await
        .unwrap();
    let memory = fixture
        .store
        .remember_memory(
            &access,
            &MemoryDraft {
                stable_key: "managed.replay.control".to_string(),
                revision: memory_revision(
                    CognitiveScope::AgentPrivate,
                    /*content*/ "observed replay result",
                    citation,
                ),
            },
        )
        .await
        .unwrap();
    let grant = SharedExperienceGrantV1 {
        memory_id: memory.id.memory_id,
        memory_revision: memory.id.revision,
        consumer: FederationConsumerAccess::new(
            agent_id(/*suffix*/ 2),
            workspace("managed.replay.consumer"),
        ),
        purpose: SharedExperiencePurposeV1::Replay {
            parameter_scope: "managed.replay.head".to_string(),
            artifact_consumer: agent_id(/*suffix*/ 2),
        },
        expires_at_unix_seconds: i64::try_from(
            SystemTime::now()
                .duration_since(UNIX_EPOCH)
                .unwrap()
                .as_secs(),
        )
        .unwrap()
            + 60,
    };
    let admitted = fixture
        .store
        .grant_shared_experience(&access, &grant, /*expected_revision*/ 0)
        .await
        .unwrap();
    fixture.writer.acknowledge_current().await.unwrap();
    let before = fixture.peer.receipt.lock().unwrap().clone();
    assert_eq!(before.head.phase, CognitiveCheckpointPhase::Current);

    // Retain the real SQLite writer barrier while the revoker checks out its
    // original owner connection. The peer notification identifies that actual
    // checkout's Dirty transition; no scheduling delay stands in for it.
    let mut barrier = fixture.store.begin_checkpoint_barrier().await.unwrap();
    fixture
        .peer
        .hold_dirty_reply
        .store(/*val*/ true, Ordering::SeqCst);
    let store = fixture.store.clone();
    let policy = admitted.policy_id().clone();
    let mut withdrawing = tokio::spawn(async move {
        store
            .revoke_shared_replay_policy(&access, &policy, /*expected_revision*/ 1)
            .await
    });
    tokio::time::timeout(
        Duration::from_secs(5),
        fixture.peer.dirty_reply_waiting.notified(),
    )
    .await
    .unwrap();
    assert_eq!(
        fixture.peer.receipt.lock().unwrap().head.phase,
        CognitiveCheckpointPhase::Dirty
    );
    fixture
        .peer
        .hold_dirty_reply
        .store(/*val*/ false, Ordering::SeqCst);
    fixture.peer.release_dirty_reply.notify_one();

    // Use the original checkpoint implementation under the held SQLite lock.
    // Its coordinator serializes after the revoker's checkout ACK and closes
    // the old Dirty permission before the revoker can acquire that lock.
    let current = fixture
        .writer
        .checkpoint_current_transaction(
            &mut barrier,
            fixture.checkpoint.as_ref(),
            Duration::from_secs(2),
        )
        .await
        .unwrap();
    assert_eq!(current, before.head.last_current);
    assert_eq!(
        fixture.peer.receipt.lock().unwrap().head.phase,
        CognitiveCheckpointPhase::Current
    );
    assert!(!fixture.store.commit_gate.commit_allowed());
    assert!(
        tokio::time::timeout(Duration::from_millis(20), &mut withdrawing)
            .await
            .is_err()
    );
    barrier.rollback().await.unwrap();

    let revision = tokio::time::timeout(Duration::from_secs(5), withdrawing)
        .await
        .unwrap()
        .unwrap()
        .expect("the original Replay writer must refresh Dirty after acquiring SQLite's lock");
    assert_eq!(revision, 2);
    let dirty = fixture.peer.receipt.lock().unwrap().clone();
    assert_eq!(dirty.head.phase, CognitiveCheckpointPhase::Dirty);
    assert_eq!(dirty.head.last_current, current);
    assert!(!fixture.store.commit_gate.is_fenced());
    assert!(
        fixture
            .store
            .read_shared_experience(&grant.consumer, admitted.policy_id(), &grant.purpose)
            .await
            .is_err()
    );
    let changed = fixture.store.recovery_anchor().await.unwrap();
    assert_ne!(changed, current);
    fixture.writer.acknowledge_current().await.unwrap();
    let published = fixture.peer.receipt.lock().unwrap().clone();
    assert_eq!(published.head.phase, CognitiveCheckpointPhase::Current);
    assert_eq!(published.head.last_current, changed);
    assert!(!fixture.store.commit_gate.commit_allowed());
}
