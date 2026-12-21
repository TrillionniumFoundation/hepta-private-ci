use pretty_assertions::assert_eq;
use tempfile::TempDir;

use super::CognitiveStore;
use super::CognitiveStoreError;
use crate::CognitiveAccess;
use crate::CognitiveScope;
use crate::cognitive_test_support::agent_id;
use crate::cognitive_test_support::layout;
use crate::cognitive_test_support::source;

#[tokio::test]
async fn cancelled_owner_transaction_fences_shared_pool_before_returning()
-> Result<(), Box<dyn std::error::Error>> {
    let temp = TempDir::new()?;
    let owner = agent_id(/*suffix*/ 90);
    let store = CognitiveStore::open(&layout(&temp, &owner)).await?;
    let clone = store.clone();
    let mut held = store.pool.acquire().await?;
    sqlx::query("CREATE TABLE settlement_probe (value INTEGER NOT NULL)")
        .execute(&mut *held)
        .await?;
    let (ready, admitted) = tokio::sync::oneshot::channel();
    let task = tokio::spawn(async move {
        let mut transaction = clone.begin_write_transaction().await?;
        sqlx::query("INSERT INTO settlement_probe (value) VALUES (1)")
            .execute(transaction.connection())
            .await
            .map_err(super::unavailable)?;
        assert!(
            ready.send(()).is_ok(),
            "test admission receiver was dropped"
        );
        std::future::pending::<()>().await;
        Ok::<(), CognitiveStoreError>(())
    });
    admitted.await?;
    task.abort();
    assert!(matches!(task.await, Err(error) if error.is_cancelled()));
    assert!(!store.commit_gate.commit_allowed());
    let result = sqlx::query("INSERT INTO settlement_probe (value) VALUES (2)")
        .execute(&mut *held)
        .await;
    assert!(
        result.is_err(),
        "checked-out connection must share the owner fence"
    );
    if let Err(error) = result {
        assert_eq!(
            error
                .as_database_error()
                .and_then(sqlx::error::DatabaseError::code)
                .as_deref(),
            Some("531")
        );
    }
    let rows: i64 = sqlx::query_scalar("SELECT COUNT(*) FROM settlement_probe")
        .fetch_one(&mut *held)
        .await?;
    assert_eq!(rows, 0);
    assert!(matches!(
        store
            .append_source(
                &CognitiveAccess::agent_private(owner),
                &source(
                    CognitiveScope::AgentPrivate,
                    "after-uncertainty",
                    "must not commit"
                ),
            )
            .await,
        Err(CognitiveStoreError::Unavailable(_))
    ));
    drop(held);
    store.close().await;
    Ok(())
}

#[tokio::test]
async fn acknowledged_commit_and_rollback_leave_owner_pool_usable()
-> Result<(), Box<dyn std::error::Error>> {
    let temp = TempDir::new()?;
    let owner = agent_id(/*suffix*/ 91);
    let store = CognitiveStore::open(&layout(&temp, &owner)).await?;
    sqlx::query("CREATE TABLE settlement_probe (value INTEGER NOT NULL)")
        .execute(&store.pool)
        .await?;
    let mut transaction = store.begin_write_transaction().await?;
    sqlx::query("INSERT INTO settlement_probe (value) VALUES (1)")
        .execute(transaction.connection())
        .await?;
    transaction.commit().await?;

    let mut transaction = store.begin_write_transaction().await?;
    sqlx::query("INSERT INTO settlement_probe (value) VALUES (2)")
        .execute(transaction.connection())
        .await?;
    transaction.rollback().await?;

    assert!(store.commit_gate.commit_allowed());
    let rows: i64 = sqlx::query_scalar("SELECT COUNT(*) FROM settlement_probe")
        .fetch_one(&store.pool)
        .await?;
    assert_eq!(rows, 1);
    let clone = store.clone();
    clone
        .append_source(
            &CognitiveAccess::agent_private(owner),
            &source(
                CognitiveScope::AgentPrivate,
                "settled",
                "subsequent owned write",
            ),
        )
        .await?;
    drop(clone);
    store.close().await;
    Ok(())
}

#[tokio::test]
async fn read_only_adapter_rejects_guarded_begin_without_fencing_its_owner()
-> Result<(), Box<dyn std::error::Error>> {
    let temp = TempDir::new()?;
    let owner = agent_id(/*suffix*/ 92);
    let store = CognitiveStore::open(&layout(&temp, &owner)).await?;
    let view =
        CognitiveStore::from_read_only_pool(store.pool.clone(), owner.clone(), store.path.clone());
    assert!(!view.commit_gate.commit_allowed());
    assert!(matches!(
        view.begin_write_transaction().await,
        Err(CognitiveStoreError::Unavailable(_))
    ));
    assert!(store.commit_gate.commit_allowed());
    store
        .append_source(
            &CognitiveAccess::agent_private(owner),
            &source(
                CognitiveScope::AgentPrivate,
                "owner",
                "owner remains writable",
            ),
        )
        .await?;
    let rows: i64 = sqlx::query_scalar("SELECT COUNT(*) FROM source_ledger")
        .fetch_one(&view.pool)
        .await?;
    assert_eq!(rows, 1);
    drop(view);
    store.close().await;
    Ok(())
}

#[tokio::test]
async fn deferred_owned_acquisition_preserves_concurrent_reader_behavior()
-> Result<(), Box<dyn std::error::Error>> {
    let temp = TempDir::new()?;
    let owner = agent_id(/*suffix*/ 96);
    let store = CognitiveStore::open(&layout(&temp, &owner)).await?;
    let before: i64 = sqlx::query_scalar("SELECT COUNT(*) FROM cognitive_meta")
        .fetch_one(&store.pool)
        .await?;
    let held = store.pool.begin_with("BEGIN IMMEDIATE").await?;
    let mut deferred = store.begin_deferred_write_transaction().await?;
    let count: i64 = sqlx::query_scalar("SELECT COUNT(*) FROM cognitive_meta")
        .fetch_one(deferred.connection())
        .await?;
    assert_eq!(count, before);
    deferred.rollback().await?;
    assert!(store.commit_gate.commit_allowed());
    held.rollback().await?;
    store
        .append_source(
            &CognitiveAccess::agent_private(owner),
            &source(
                CognitiveScope::AgentPrivate,
                "after-deferred",
                "ordinary source",
            ),
        )
        .await?;
    assert!(store.commit_gate.commit_allowed());
    store.close().await;
    Ok(())
}
