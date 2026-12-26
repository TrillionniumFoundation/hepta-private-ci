use pretty_assertions::assert_eq;
use tempfile::TempDir;

use super::CognitiveStore;
use super::CognitiveStoreError;
use crate::CognitiveAccess;
use crate::CognitiveScope;
use crate::cognitive_test_support::agent_id;
use crate::cognitive_test_support::layout;
use crate::cognitive_test_support::source;

async fn configure_all_connections(
    store: &CognitiveStore,
    pragma: &'static str,
) -> Result<(), sqlx::Error> {
    let mut connections = Vec::new();
    for _ in 0..5 {
        let mut connection = store.pool.acquire().await?;
        sqlx::query(pragma).execute(&mut *connection).await?;
        connections.push(connection);
    }
    for mut connection in connections {
        connection.return_to_pool().await;
    }
    assert_eq!(store.pool.num_idle(), 5);
    Ok(())
}

#[tokio::test]
async fn acknowledged_begin_busy_preserves_admission_and_complete_cut()
-> Result<(), Box<dyn std::error::Error>> {
    let temp = TempDir::new()?;
    let owner = agent_id(/*suffix*/ 97);
    let store = CognitiveStore::open(&layout(&temp, &owner)).await?;
    let before = store.recovery_anchor().await?;
    configure_all_connections(&store, "PRAGMA busy_timeout = 0").await?;
    let held = store.pool.begin_with("BEGIN IMMEDIATE").await?;
    let result = store.begin_write_transaction().await;
    assert!(matches!(
        result,
        Err(CognitiveStoreError::Unavailable(ref text)) if text.contains("(code: 5)")
    ));
    assert!(store.commit_gate.commit_allowed());
    held.rollback().await?;
    assert_eq!(store.recovery_anchor().await?, before);
    store
        .append_source(
            &CognitiveAccess::agent_private(owner.clone()),
            &source(
                CognitiveScope::AgentPrivate,
                "after-busy",
                "acknowledged rejection leaves the owner usable",
            ),
        )
        .await?;
    let committed = store.recovery_anchor().await?;
    store.close().await;
    let reopened = CognitiveStore::open(&layout(&temp, &owner)).await?;
    assert_eq!(reopened.recovery_anchor().await?, committed);
    reopened.close().await;
    Ok(())
}

#[tokio::test]
async fn non_busy_begin_failure_keeps_the_original_owner_fenced()
-> Result<(), Box<dyn std::error::Error>> {
    let temp = TempDir::new()?;
    let owner = agent_id(/*suffix*/ 98);
    let store = CognitiveStore::open(&layout(&temp, &owner)).await?;
    let before = store.recovery_anchor().await?;
    configure_all_connections(&store, "PRAGMA query_only = ON").await?;
    let result = store.begin_write_transaction().await;
    assert!(matches!(
        result,
        Err(CognitiveStoreError::Unavailable(ref text)) if text.contains("(code: 8)")
    ));
    assert!(!store.commit_gate.commit_allowed());
    configure_all_connections(&store, "PRAGMA query_only = OFF").await?;
    assert!(matches!(
        store
            .append_source(
                &CognitiveAccess::agent_private(owner.clone()),
                &source(
                    CognitiveScope::AgentPrivate,
                    "after-failure",
                    "must not commit",
                ),
            )
            .await,
        Err(CognitiveStoreError::Unavailable(ref text))
            if text == "cognitive pool is not admitted for guarded writes"
    ));
    store.close().await;
    let reopened = CognitiveStore::open(&layout(&temp, &owner)).await?;
    assert_eq!(reopened.recovery_anchor().await?, before);
    reopened.close().await;
    Ok(())
}
