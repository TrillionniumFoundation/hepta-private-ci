use pretty_assertions::assert_eq;

use crate::CognitiveAccess;
use crate::CognitiveScope;
use crate::CognitiveStore;
use crate::FederationConsumerAccess;
use crate::MemoryDraft;
use crate::SharedExperienceGrantV1;
use crate::SharedExperiencePurposeV1;
use crate::cognitive_test_support::agent_id;
use crate::cognitive_test_support::layout;
use crate::cognitive_test_support::memory_revision;
use crate::cognitive_test_support::source;
use crate::cognitive_test_support::workspace;

#[tokio::test]
async fn existing_read_only_never_bootstraps_a_missing_database() {
    let temp = tempfile::tempdir().expect("temp");
    let layout = layout(&temp, &agent_id(91));
    assert!(
        CognitiveStore::open_existing_read_only(&layout)
            .await
            .is_err()
    );
    assert!(!layout.cognitive_root().join("cognitive_1.sqlite3").exists());
    let store = CognitiveStore::open(&layout)
        .await
        .expect("explicit fixture bootstrap");
    let path = store.path().to_path_buf();
    store.close().await;
    std::fs::remove_file(&path).expect("remove fixture database");
    assert!(
        CognitiveStore::open_existing_read_only(&layout)
            .await
            .is_err()
    );
    assert!(
        !path.exists(),
        "no create fallback for a formerly initialized store"
    );
}

#[tokio::test]
async fn existing_read_only_checks_original_schema_and_cannot_append() {
    let temp = tempfile::tempdir().expect("temp");
    let owner = agent_id(92);
    let layout = layout(&temp, &owner);
    let writer = CognitiveStore::open(&layout)
        .await
        .expect("fixture bootstrap");
    let reader = CognitiveStore::open_existing_read_only(&layout)
        .await
        .expect("existing reader");
    let access = CognitiveAccess::agent_private(owner);
    assert!(
        reader
            .append_source(
                &access,
                &source(
                    CognitiveScope::AgentPrivate,
                    "cannot.write",
                    "read-only caller"
                )
            )
            .await
            .is_err()
    );
    reader.close().await;
    sqlx::query("DROP TRIGGER shared_experience_use_no_update")
        .execute(&writer.pool)
        .await
        .expect("fixture schema corruption");
    assert!(
        CognitiveStore::open_existing_read_only(&layout)
            .await
            .is_err(),
        "readonly opening must run the original schema oracle"
    );
}

#[tokio::test]
async fn existing_read_only_observes_real_replay_grant_then_revocation() {
    let temp = tempfile::tempdir().expect("temp");
    let owner = agent_id(93);
    let consumer_id = agent_id(94);
    let layout = layout(&temp, &owner);
    let writer = CognitiveStore::open(&layout)
        .await
        .expect("fixture bootstrap");
    let access = CognitiveAccess::agent_private(owner);
    let citation = writer
        .append_source(
            &access,
            &source(
                CognitiveScope::AgentPrivate,
                "existing.replay",
                "source observation",
            ),
        )
        .await
        .expect("source");
    let memory = writer
        .remember_memory(
            &access,
            &MemoryDraft {
                stable_key: "existing.replay.memory".into(),
                revision: memory_revision(
                    CognitiveScope::AgentPrivate,
                    "source observation",
                    citation,
                ),
            },
        )
        .await
        .expect("memory");
    let consumer = FederationConsumerAccess::new(consumer_id.clone(), workspace("capture"));
    let purpose = SharedExperiencePurposeV1::Replay {
        parameter_scope: "native.terminal".into(),
        artifact_consumer: consumer_id,
    };
    let now = std::time::SystemTime::now()
        .duration_since(std::time::UNIX_EPOCH)
        .expect("clock")
        .as_secs();
    let grant = writer
        .grant_shared_experience(
            &access,
            &SharedExperienceGrantV1 {
                memory_id: memory.id.memory_id,
                memory_revision: memory.id.revision,
                consumer: consumer.clone(),
                purpose: purpose.clone(),
                expires_at_unix_seconds: i64::try_from(now).expect("seconds") + 60,
            },
            0,
        )
        .await
        .expect("explicit grant");
    let reader = CognitiveStore::open_existing_read_only(&layout)
        .await
        .expect("existing reader");
    let read = reader
        .read_shared_experience(&consumer, grant.policy_id(), &purpose)
        .await
        .expect("live grant readback");
    assert_eq!(read, grant);
    writer
        .revoke_shared_experience(&access, &grant)
        .await
        .expect("source revoke");
    assert!(
        reader
            .read_shared_experience(&consumer, grant.policy_id(), &purpose)
            .await
            .is_err(),
        "readonly pool must observe a later current revocation"
    );
}
