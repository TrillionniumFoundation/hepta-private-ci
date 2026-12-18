use super::*;
use crate::CognitiveScope;
use crate::FederationConsumerAccess;
use crate::MemoryDraft;
use crate::SharedExperienceGrantV1;
use crate::SharedExperiencePurposeV1;
use crate::cognitive_test_support::agent_id;
use crate::cognitive_test_support::layout;
use crate::cognitive_test_support::memory_revision;
use crate::cognitive_test_support::source;
use crate::cognitive_test_support::workspace;
use pretty_assertions::assert_eq;

#[tokio::test]
async fn cold_replay_withdrawal_preserves_cas_and_rejects_foreign_owner() {
    let temp = tempfile::tempdir().unwrap();
    let owner = agent_id(/*suffix*/ 1);
    let owner_layout = layout(&temp, &owner);
    let store = CognitiveStore::open(&owner_layout).await.unwrap();
    let access = CognitiveAccess::agent_private(owner);
    let citation = store
        .append_source(
            &access,
            &source(
                CognitiveScope::AgentPrivate,
                "replay.control",
                "actual source",
            ),
        )
        .await
        .unwrap();
    let memory = store
        .remember_memory(
            &access,
            &MemoryDraft {
                stable_key: "replay.control".into(),
                revision: memory_revision(
                    CognitiveScope::AgentPrivate,
                    "observed result",
                    citation.clone(),
                ),
            },
        )
        .await
        .unwrap();
    let grant = SharedExperienceGrantV1 {
        memory_id: memory.id.memory_id.clone(),
        memory_revision: memory.id.revision,
        consumer: FederationConsumerAccess::new(
            agent_id(/*suffix*/ 2),
            workspace("consumer.workspace"),
        ),
        purpose: SharedExperiencePurposeV1::Replay {
            parameter_scope: "code.head".into(),
            artifact_consumer: agent_id(/*suffix*/ 2),
        },
        expires_at_unix_seconds: super::super::now().unwrap() + 60,
    };
    let admitted = store
        .grant_shared_experience(&access, &grant, /*expected_revision*/ 0)
        .await
        .unwrap();
    let key = admitted.policy_id().clone();
    drop(admitted);
    drop(store);
    let store = CognitiveStore::open(&owner_layout).await.unwrap();
    assert!(
        store
            .revoke_shared_replay_policy(
                &CognitiveAccess::agent_private(agent_id(/*suffix*/ 3)),
                &key,
                /*expected_revision*/ 1
            )
            .await
            .is_err()
    );
    assert!(
        store
            .revoke_shared_replay_policy(
                &CognitiveAccess::workspace_private(
                    agent_id(/*suffix*/ 1),
                    workspace("owner.workspace")
                ),
                &key,
                /*expected_revision*/ 1
            )
            .await
            .is_err()
    );
    assert!(
        store
            .revoke_shared_replay_policy(&access, &key, /*expected_revision*/ 2)
            .await
            .is_err()
    );
    assert!(
        store
            .read_shared_experience(&grant.consumer, &key, &grant.purpose)
            .await
            .is_ok()
    );
    assert_eq!(
        store
            .revoke_shared_replay_policy(&access, &key, /*expected_revision*/ 1)
            .await
            .unwrap(),
        2
    );
    assert_eq!(
        store
            .revoke_shared_replay_policy(&access, &key, /*expected_revision*/ 1)
            .await
            .unwrap(),
        2
    );
    assert!(
        store
            .read_shared_experience(&grant.consumer, &key, &grant.purpose)
            .await
            .is_err()
    );
    let renewed = store
        .grant_shared_experience(&access, &grant, /*expected_revision*/ 2)
        .await
        .unwrap();
    assert!(
        store
            .revoke_shared_replay_policy(&access, &key, /*expected_revision*/ 1)
            .await
            .is_err()
    );
    assert_eq!(
        store
            .read_shared_experience(&grant.consumer, &key, &grant.purpose)
            .await
            .unwrap(),
        renewed
    );
    store
        .forget_memory(
            &access,
            &memory.id.memory_id,
            /*expected_revision*/ 1,
            &crate::ForgetMemoryDraft {
                scope: CognitiveScope::AgentPrivate,
                reason: "explicit withdrawal".into(),
                valid_from_unix_seconds: super::super::now().unwrap(),
                citations: vec![citation],
            },
        )
        .await
        .unwrap();
    assert!(
        store
            .read_shared_experience(&grant.consumer, &key, &grant.purpose)
            .await
            .is_err()
    );
    assert_eq!(
        store
            .revoke_shared_replay_policy(&access, &key, /*expected_revision*/ 3)
            .await
            .unwrap(),
        4
    );
}

#[tokio::test]
async fn replay_control_cannot_withdraw_recall() {
    let temp = tempfile::tempdir().unwrap();
    let owner = agent_id(/*suffix*/ 1);
    let store = CognitiveStore::open(&layout(&temp, &owner)).await.unwrap();
    let access = CognitiveAccess::agent_private(owner);
    let citation = store
        .append_source(
            &access,
            &source(CognitiveScope::AgentPrivate, "recall.control", "source"),
        )
        .await
        .unwrap();
    let memory = store
        .remember_memory(
            &access,
            &MemoryDraft {
                stable_key: "recall.control".into(),
                revision: memory_revision(CognitiveScope::AgentPrivate, "recall", citation),
            },
        )
        .await
        .unwrap();
    let grant = SharedExperienceGrantV1 {
        memory_id: memory.id.memory_id,
        memory_revision: memory.id.revision,
        consumer: FederationConsumerAccess::new(
            agent_id(/*suffix*/ 2),
            workspace("consumer.workspace"),
        ),
        purpose: SharedExperiencePurposeV1::Recall,
        expires_at_unix_seconds: super::super::now().unwrap() + 60,
    };
    let admitted = store
        .grant_shared_experience(&access, &grant, /*expected_revision*/ 0)
        .await
        .unwrap();
    assert!(
        store
            .revoke_shared_replay_policy(
                &access,
                admitted.policy_id(),
                /*expected_revision*/ 1
            )
            .await
            .is_err()
    );
    assert_eq!(
        store
            .read_shared_experience(&grant.consumer, admitted.policy_id(), &grant.purpose)
            .await
            .unwrap(),
        admitted
    );
}

#[tokio::test]
async fn expired_workspace_policy_can_be_withdrawn_cold_with_exact_scope() {
    let temp = tempfile::tempdir().unwrap();
    let owner = agent_id(/*suffix*/ 1);
    let owner_layout = layout(&temp, &owner);
    let store = CognitiveStore::open(&owner_layout).await.unwrap();
    let scope = CognitiveScope::WorkspacePrivate {
        workspace_sha256: workspace("owner.workspace"),
    };
    let access = CognitiveAccess::workspace_private(owner.clone(), workspace("owner.workspace"));
    let citation = store
        .append_source(&access, &source(scope.clone(), "expired.replay", "source"))
        .await
        .unwrap();
    let memory = store
        .remember_memory(
            &access,
            &MemoryDraft {
                stable_key: "expired.replay".into(),
                revision: memory_revision(scope, "workspace result", citation),
            },
        )
        .await
        .unwrap();
    let grant = SharedExperienceGrantV1 {
        memory_id: memory.id.memory_id,
        memory_revision: memory.id.revision,
        consumer: FederationConsumerAccess::new(
            agent_id(/*suffix*/ 2),
            workspace("consumer.workspace"),
        ),
        purpose: SharedExperiencePurposeV1::Replay {
            parameter_scope: "workspace.head".into(),
            artifact_consumer: agent_id(/*suffix*/ 2),
        },
        expires_at_unix_seconds: super::super::now().unwrap() + 60,
    };
    let admitted = store
        .grant_shared_experience(&access, &grant, /*expected_revision*/ 0)
        .await
        .unwrap();
    let key = admitted.policy_id().clone();
    // Author an already-expired historical revision without sleeping or changing
    // the production clock. The original no-update/no-delete guards stay active.
    let expired_at = super::super::now().unwrap() - 1;
    let appended = sqlx::query("INSERT INTO shared_experience_use_events SELECT policy_id,revision+1,0,memory_id,memory_revision,content_sha256,consumer_agent_id,consumer_workspace_sha256,purpose,parameter_scope,artifact_consumer_id,? FROM shared_experience_use_events WHERE policy_id=? AND revision=1")
        .bind(expired_at).bind(key.as_str()).execute(&store.pool).await.unwrap();
    assert_eq!(appended.rows_affected(), 1);
    drop(admitted);
    drop(store);
    let store = CognitiveStore::open(&owner_layout).await.unwrap();
    assert!(
        store
            .read_shared_experience(&grant.consumer, &key, &grant.purpose)
            .await
            .is_err()
    );
    for wrong in [
        CognitiveAccess::agent_private(owner.clone()),
        CognitiveAccess::workspace_private(owner, workspace("different.workspace")),
    ] {
        assert!(
            store
                .revoke_shared_replay_policy(&wrong, &key, /*expected_revision*/ 2)
                .await
                .is_err()
        );
    }
    assert_eq!(
        store
            .revoke_shared_replay_policy(&access, &key, /*expected_revision*/ 2)
            .await
            .unwrap(),
        3
    );
    drop(store);
    let store = CognitiveStore::open(&owner_layout).await.unwrap();
    assert_eq!(
        store
            .revoke_shared_replay_policy(&access, &key, /*expected_revision*/ 2)
            .await
            .unwrap(),
        3
    );
    assert!(
        store
            .read_shared_experience(&grant.consumer, &key, &grant.purpose)
            .await
            .is_err()
    );
    let rows: Vec<(i64, i64, i64)> = sqlx::query_as("SELECT revision,expires_at,revoked FROM shared_experience_use_events WHERE policy_id=? ORDER BY revision")
        .bind(key.as_str()).fetch_all(&store.pool).await.unwrap();
    assert_eq!(
        rows,
        vec![
            (1, grant.expires_at_unix_seconds, 0),
            (2, expired_at, 0),
            (3, expired_at, 1)
        ]
    );
}
