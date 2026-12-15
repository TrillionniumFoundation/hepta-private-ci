//! The retained Replay owner mutation joins the managed write protocol.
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
use pretty_assertions::assert_ne;

#[tokio::test]
async fn queued_original_replay_withdrawal_refreshes_dirty_and_keeps_its_cas() {
    let fixture = ManagedFixture::new().await;
    let access = CognitiveAccess::agent_private(fixture.writer.owner_agent_id().clone());
    let citation = fixture
        .store
        .append_source(
            &access,
            &source(
                CognitiveScope::AgentPrivate,
                "managed-replay-source",
                "retained original source",
            ),
        )
        .await
        .unwrap();
    let memory = fixture
        .store
        .remember_memory(
            &access,
            &MemoryDraft {
                stable_key: "managed-replay-memory".into(),
                revision: memory_revision(
                    CognitiveScope::AgentPrivate,
                    "original result",
                    citation,
                ),
            },
        )
        .await
        .unwrap();
    let now = i64::try_from(
        std::time::SystemTime::now()
            .duration_since(std::time::UNIX_EPOCH)
            .unwrap()
            .as_secs(),
    )
    .unwrap();
    let grant = SharedExperienceGrantV1 {
        memory_id: memory.id.memory_id,
        memory_revision: memory.id.revision,
        consumer: FederationConsumerAccess::new(
            agent_id(/*suffix*/ 2),
            workspace("managed-replay-consumer"),
        ),
        purpose: SharedExperiencePurposeV1::Replay {
            parameter_scope: "original.memory".into(),
            artifact_consumer: agent_id(/*suffix*/ 2),
        },
        expires_at_unix_seconds: now + 60,
    };
    let admitted = fixture
        .store
        .grant_shared_experience(&access, &grant, /*expected_revision*/ 0)
        .await
        .unwrap();
    let key = admitted.policy_id().clone();
    let mut barrier = fixture.store.begin_checkpoint_barrier().await.unwrap();
    fixture
        .writer
        .acknowledge_bound_owner_transaction(&mut barrier)
        .await
        .unwrap();
    let before = fixture.peer.receipt.lock().unwrap().clone();
    let began_writes = fixture.peer.began_writes.notified();
    tokio::pin!(began_writes);
    began_writes.as_mut().enable();
    let store = fixture.store.clone();
    let original_access = access.clone();
    let original_key = key.clone();
    let withdrawal = tokio::spawn(async move {
        store
            .revoke_shared_replay_policy(
                &original_access,
                &original_key,
                /*expected_revision*/ 1,
            )
            .await
    });
    tokio::time::timeout(Duration::from_secs(5), began_writes)
        .await
        .unwrap();
    fixture
        .writer
        .acknowledge_bound_owner_transaction(&mut barrier)
        .await
        .unwrap();
    assert_eq!(
        fixture.peer.receipt.lock().unwrap().head.phase,
        CognitiveCheckpointPhase::Current
    );
    assert!(!fixture.store.commit_gate.commit_allowed());
    assert!(!withdrawal.is_finished());
    barrier.rollback().await.unwrap();
    assert_eq!(
        tokio::time::timeout(Duration::from_secs(5), withdrawal)
            .await
            .unwrap()
            .unwrap()
            .unwrap(),
        2
    );
    let rows: Vec<(i64, i64)> = sqlx::query_as(
        "SELECT revision, revoked FROM shared_experience_use_events WHERE policy_id=? ORDER BY revision",
    ).bind(key.as_str()).fetch_all(fixture.store.observation_pool()).await.unwrap();
    assert_eq!(rows, vec![(1, 0), (2, 1)]);
    assert!(
        fixture
            .store
            .read_shared_experience(&grant.consumer, &key, &grant.purpose)
            .await
            .is_err()
    );
    assert_eq!(
        fixture
            .store
            .revoke_shared_replay_policy(&access, &key, /*expected_revision*/ 1)
            .await
            .unwrap(),
        2
    );
    assert!(
        fixture
            .store
            .revoke_shared_replay_policy(&access, &key, /*expected_revision*/ 3)
            .await
            .is_err()
    );
    let dirty = fixture.peer.receipt.lock().unwrap().clone();
    assert_eq!(dirty.head.phase, CognitiveCheckpointPhase::Dirty);
    assert_eq!(dirty.head.last_current, before.head.last_current);
    assert_ne!(
        fixture.store.recovery_anchor().await.unwrap(),
        before.head.last_current
    );
    assert!(!fixture.writer.checkpoint_fenced());
}
