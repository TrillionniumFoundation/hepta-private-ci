//! A real SQLite writer wait must not admit a grant after its fixed expiry.

use super::*;
use crate::CognitiveScope;
use crate::MemoryDraft;
use crate::cognitive_test_support::agent_id;
use crate::cognitive_test_support::layout;
use crate::cognitive_test_support::memory_revision;
use crate::cognitive_test_support::source;
use crate::cognitive_test_support::workspace;
use pretty_assertions::assert_eq;
use std::time::Duration;

#[tokio::test]
async fn shared_grant_rechecks_fixed_expiry_after_actual_sqlite_writer_wait() {
    let temp = tempfile::tempdir().unwrap();
    let owner = agent_id(/*suffix*/ 14);
    let store = CognitiveStore::open(&layout(&temp, &owner)).await.unwrap();
    let access = CognitiveAccess::agent_private(owner);
    let citation = store
        .append_source(
            &access,
            &source(
                CognitiveScope::AgentPrivate,
                "shared-expiry-after-acquisition",
                "original source remains unchanged while the writer is held",
            ),
        )
        .await
        .unwrap();
    let memory = store
        .remember_memory(
            &access,
            &MemoryDraft {
                stable_key: "shared.expiry.after.acquisition".into(),
                revision: memory_revision(
                    CognitiveScope::AgentPrivate,
                    "verified source with a deliberately short grant",
                    citation,
                ),
            },
        )
        .await
        .unwrap();
    let before = store.recovery_anchor().await.unwrap();
    let held = store.pool.begin_with("BEGIN IMMEDIATE").await.unwrap();
    let mut held_connections = Vec::new();
    for _ in 1..store.pool.options().get_max_connections() {
        held_connections.push(store.pool.acquire().await.unwrap());
    }
    assert_eq!(store.pool.num_idle(), 0);
    let request = SharedExperienceGrantV1 {
        memory_id: memory.id.memory_id.clone(),
        memory_revision: memory.id.revision,
        consumer: FederationConsumerAccess::new(
            agent_id(/*suffix*/ 15),
            workspace("shared.expiry.blocked.consumer"),
        ),
        purpose: SharedExperiencePurposeV1::Recall,
        expires_at_unix_seconds: now().unwrap() + 2,
    };
    assert!(store.prepare_shared_experience_grant(&request).is_ok());
    let mut pending =
        Box::pin(store.grant_shared_experience(&access, &request, /*expected_revision*/ 0));
    let waiting = std::future::poll_fn(|context| {
        std::task::Poll::Ready(std::future::Future::poll(pending.as_mut(), context).is_pending())
    })
    .await;
    assert!(waiting, "the original SQLite writer prevents acquisition");

    // Poll the actual grant while the original write transaction and all
    // other pool connections remain held. Its valid fixed expiry passes.
    tokio::select! {
        result = &mut pending => panic!("grant crossed the held SQLite writer: {result:?}"),
        _ = tokio::time::sleep(Duration::from_secs(/*secs*/ 3)) => {}
    }
    assert!(now().unwrap() >= request.expires_at_unix_seconds);
    held.rollback().await.unwrap();
    drop(held_connections);
    let result = tokio::time::timeout(Duration::from_secs(/*secs*/ 5), pending)
        .await
        .unwrap();
    assert!(matches!(
        result,
        Err(CognitiveStoreError::Invalid(reason))
            if reason == "shared use expiry outside bounded lifetime"
    ));
    let grants: i64 = sqlx::query_scalar("SELECT COUNT(*) FROM shared_experience_use_events")
        .fetch_one(&store.pool)
        .await
        .unwrap();
    assert_eq!(grants, 0);
    assert_eq!(store.recovery_anchor().await.unwrap(), before);
    store.close().await;
}
