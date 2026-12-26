//! SQLite mechanics only. These fixtures do not supply deployed user consent.
use super::*;
use crate::CognitiveAccess;
use crate::CognitiveScope;
use crate::FederationConsumerAccess;
use crate::MemoryDraft;
use crate::ProductionAuthorityLease;
use crate::ProductionAuthorityToken;
use crate::SharedExperienceGrantV1;
use crate::SharedExperiencePurposeV1;
use crate::cognitive_test_support::agent_id;
use crate::cognitive_test_support::layout;
use crate::cognitive_test_support::memory_revision;
use crate::cognitive_test_support::source;
use crate::cognitive_test_support::workspace;
use codex_hepta_operations::OperationIntentV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;

async fn fixture(
    temp: &tempfile::TempDir,
) -> (
    CognitiveStore,
    ProductionDurableWriter,
    CognitiveAccess,
    SharedExperienceGrantV1,
) {
    let owner = agent_id(101);
    let store = CognitiveStore::open(&layout(temp, &owner)).await.unwrap();
    let access = CognitiveAccess::agent_private(owner.clone());
    let source = store
        .append_source(
            &access,
            &source(
                CognitiveScope::AgentPrivate,
                "effect-source",
                "observed result",
            ),
        )
        .await
        .unwrap();
    let memory = store
        .remember_memory(
            &access,
            &MemoryDraft {
                stable_key: "effect-memory".into(),
                revision: memory_revision(
                    CognitiveScope::AgentPrivate,
                    "verified material",
                    source,
                ),
            },
        )
        .await
        .unwrap();
    let now = super::super::now_unix_seconds().unwrap();
    let authority = ProductionAuthorityLease::from_verified_parts(
        owner.clone(),
        Sha256Digest::for_bytes(b"fixture writer grant"),
        1,
        1,
        now + 3600,
        ProductionAuthorityToken::from_verified_bytes(b"fixture token".to_vec()).unwrap(),
    )
    .unwrap();
    let expected = authority.clone();
    let verifier = move |candidate: &ProductionAuthorityLease, agent: &AgentId| {
        if candidate == &expected && agent == &expected.agent_id {
            Ok(())
        } else {
            Err("fixture owner mismatch".into())
        }
    };
    let writer =
        ProductionDurableWriter::open(store.clone(), authority, &verifier, "effect-lease", 1)
            .await
            .unwrap();
    let grant = SharedExperienceGrantV1 {
        memory_id: memory.id.memory_id,
        memory_revision: 1,
        consumer: FederationConsumerAccess::new(agent_id(102), workspace("consumer")),
        purpose: SharedExperiencePurposeV1::Replay {
            parameter_scope: "fixture.action-only.cohort".into(),
            artifact_consumer: agent_id(102),
        },
        expires_at_unix_seconds: now as i64 + 600,
    };
    (store, writer, access, grant)
}

async fn prepare(writer: &ProductionDurableWriter, id: &str) -> ProductionDispatchRequest {
    let intent = OperationIntentV1::new(
        StableId::new(id).unwrap(),
        StableId::new(writer.owner_agent_id().as_str()).unwrap(),
        StableId::new("cognitive.store.replay-grant.v1").unwrap(),
        Digest32::of_bytes(b"fixture payload"),
        Digest32::of_bytes(b"fixture scope"),
        Generation::new(1).unwrap(),
        /*expected_predecessor*/ None,
    )
    .unwrap();
    writer
        .prepare_operation(intent, "fixture effect mechanics", "fixture payload")
        .await
        .unwrap();
    writer
        .reconciliation_request(id, "cognitive.store.replay-grant.v1")
        .await
        .unwrap()
}

#[tokio::test]
async fn policy_and_private_effect_rollback_together_then_commit_immutably() {
    let temp = tempfile::tempdir().unwrap();
    let (store, writer, access, grant) = fixture(&temp).await;
    let request = prepare(&writer, "effect.atomic").await;
    let fixture_digest = Sha256Digest::for_bytes(b"not production signing authority");
    let mut tx = store.pool.begin_with("BEGIN IMMEDIATE").await.unwrap();
    let policy = store
        .grant_shared_experience_tx(&mut tx, &access, &grant, 0)
        .await
        .unwrap();
    append_effect_tx(&writer, &mut tx, &request, &policy, &fixture_digest)
        .await
        .unwrap();
    tx.rollback().await.unwrap();
    assert!(
        store
            .read_shared_experience(&grant.consumer, policy.policy_id(), &grant.purpose)
            .await
            .is_err()
    );
    let mut tx = store.pool.begin_with("BEGIN IMMEDIATE").await.unwrap();
    assert_eq!(
        read_effect_tx(&store, &mut tx, &request.occurrence_key)
            .await
            .unwrap(),
        None
    );
    let policy = store
        .grant_shared_experience_tx(&mut tx, &access, &grant, 0)
        .await
        .unwrap();
    let effect = append_effect_tx(&writer, &mut tx, &request, &policy, &fixture_digest)
        .await
        .unwrap();
    writer
        .lease
        .apply_in_transaction(
            &mut tx,
            request.occurrence_key.clone(),
            serde_json::to_string(&effect).unwrap(),
        )
        .await
        .unwrap();
    tx.commit().await.unwrap();
    let mut tx = store.pool.begin().await.unwrap();
    assert_eq!(
        read_effect_tx(&store, &mut tx, &request.occurrence_key)
            .await
            .unwrap(),
        Some(effect.clone())
    );
    tx.commit().await.unwrap();
    assert!(
        sqlx::query("UPDATE replay_grant_effect_v1 SET receipt_json='{}'")
            .execute(&store.pool)
            .await
            .is_err()
    );
    assert!(
        sqlx::query("DELETE FROM replay_grant_effect_v1")
            .execute(&store.pool)
            .await
            .is_err()
    );
    prepare(&writer, "effect.alias").await;
    for setting in [
        "PRAGMA recursive_triggers=OFF",
        "PRAGMA recursive_triggers=ON",
    ] {
        let mut connection = store.pool.acquire().await.unwrap();
        sqlx::query(setting)
            .execute(&mut *connection)
            .await
            .unwrap();
        assert!(sqlx::query("INSERT OR REPLACE INTO replay_grant_effect_v1 SELECT operation_id,payload_sha256,policy_id,policy_revision,'{}',receipt_sha256 FROM replay_grant_effect_v1").execute(&mut *connection).await.is_err());
        assert!(sqlx::query("INSERT OR REPLACE INTO replay_grant_effect_v1 SELECT 'effect.alias',payload_sha256,policy_id,policy_revision,receipt_json,receipt_sha256 FROM replay_grant_effect_v1").execute(&mut *connection).await.is_err());
    }
    store
        .revoke_shared_experience(&access, &policy)
        .await
        .unwrap();
    assert!(store.revalidate_shared_experience(&policy).await.is_err());
    let mut tx = store.pool.begin().await.unwrap();
    assert_eq!(
        read_effect_tx(&store, &mut tx, &request.occurrence_key)
            .await
            .unwrap(),
        Some(effect)
    );
    tx.commit().await.unwrap();
}

#[tokio::test]
async fn generic_success_json_and_existing_policy_do_not_mint_private_effect() {
    let temp = tempfile::tempdir().unwrap();
    let (store, writer, access, grant) = fixture(&temp).await;
    let policy = store
        .grant_shared_experience(&access, &grant, 0)
        .await
        .unwrap();
    let request = prepare(&writer, "effect.generic-forgery").await;
    writer
        .apply(
            &request.occurrence_key,
            format!(
                "{{\"profile\":\"{PROFILE}\",\"policy_id\":\"{}\",\"policy_revision\":1}}",
                policy.policy_id().as_str()
            ),
        )
        .await
        .unwrap();
    assert_eq!(
        writer.status(&request.occurrence_key).await.unwrap(),
        crate::LocalOutcomeState::Committed
    );
    let mut tx = store.pool.begin().await.unwrap();
    assert_eq!(
        read_effect_tx(&store, &mut tx, &request.occurrence_key)
            .await
            .unwrap(),
        None
    );
    tx.commit().await.unwrap();
    // The existing low-level grant is real; it proves neither a new FinalUse
    // signature nor a private target effect for this other operation.
    store.revalidate_shared_experience(&policy).await.unwrap();
}
