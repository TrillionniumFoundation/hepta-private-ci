use pretty_assertions::assert_eq;
use tempfile::TempDir;

use super::CognitiveStore;
use crate::cognitive_test_support::agent_id;
use crate::cognitive_test_support::layout;

#[tokio::test]
async fn unpolled_close_retains_recovery_fence_without_shutdown_acknowledgement()
-> Result<(), Box<dyn std::error::Error>> {
    let temp = TempDir::new()?;
    let owner = agent_id(/*suffix*/ 175);
    let owner_layout = layout(&temp, &owner);
    let store = CognitiveStore::open(&owner_layout).await?;
    let pool = store.pool.clone();
    let mut connection = pool.acquire().await?;

    // Construct and cancel the close operation before its first poll.
    drop(store.close());
    sqlx::query("SELECT 1").execute(&mut *connection).await?;
    let remained_fenced =
        super::CognitiveStoreOpenGuard::acquire_exclusive(owner_layout.cognitive_root()).is_err();

    // Always finish the real SQLite worker, including on the old failing path.
    connection.close().await?;
    pool.close().await;
    assert!(
        remained_fenced,
        "an unpolled close must not admit a recovered generation"
    );
    assert!(
        super::CognitiveStoreOpenGuard::acquire_exclusive(owner_layout.cognitive_root()).is_err(),
        "separate pool cleanup cannot acknowledge the cancelled close owner"
    );
    Ok(())
}

#[tokio::test]
async fn cancelled_close_retains_recovery_fence_until_checked_out_connection_closes()
-> Result<(), Box<dyn std::error::Error>> {
    let temp = TempDir::new()?;
    let owner = agent_id(/*suffix*/ 173);
    let owner_layout = layout(&temp, &owner);
    let store = CognitiveStore::open(&owner_layout).await?;
    let before = store.recovery_anchor().await?;
    let pool = store.pool.clone();
    let mut connection = pool.acquire().await?;
    let mut closing = Box::pin(store.close());
    std::future::poll_fn(|context| {
        assert!(closing.as_mut().poll(context).is_pending());
        std::task::Poll::Ready(())
    })
    .await;
    tokio::time::timeout(std::time::Duration::from_secs(/*secs*/ 2), async {
        while !pool.is_closed() {
            tokio::task::yield_now().await;
        }
    })
    .await?;
    drop(closing);

    // Pool shutdown is pending: this is still a live SQLite connection.
    sqlx::query("SELECT 1").execute(&mut *connection).await?;
    assert!(
        super::CognitiveStoreOpenGuard::acquire_exclusive(owner_layout.cognitive_root()).is_err(),
        "cancelling the close waiter must not admit a recovered generation"
    );
    connection.close().await?;
    let exclusive = tokio::time::timeout(std::time::Duration::from_secs(/*secs*/ 2), async {
        loop {
            if let Ok(exclusive) =
                super::CognitiveStoreOpenGuard::acquire_exclusive(owner_layout.cognitive_root())
            {
                break exclusive;
            }
            tokio::task::yield_now().await;
        }
    })
    .await?;
    assert_eq!(pool.size(), 0);
    drop(exclusive);
    let reopened = CognitiveStore::open(&owner_layout).await?;
    assert_eq!(reopened.recovery_anchor().await?, before);
    reopened.close().await;
    Ok(())
}

#[test]
fn cancelled_close_retains_recovery_fence_after_runtime_shutdown()
-> Result<(), Box<dyn std::error::Error>> {
    let temp = TempDir::new()?;
    let owner = agent_id(/*suffix*/ 174);
    let owner_layout = layout(&temp, &owner);
    let runtime = tokio::runtime::Builder::new_current_thread()
        .enable_all()
        .build()?;
    let (pool, connection) = runtime.block_on(async {
        let store = CognitiveStore::open(&owner_layout).await?;
        let pool = store.pool.clone();
        let connection = pool.acquire().await?;
        let mut closing = Box::pin(store.close());
        std::future::poll_fn(|context| {
            assert!(closing.as_mut().poll(context).is_pending());
            std::task::Poll::Ready(())
        })
        .await;
        tokio::time::timeout(std::time::Duration::from_secs(/*secs*/ 2), async {
            while !pool.is_closed() {
                tokio::task::yield_now().await;
            }
        })
        .await?;
        drop(closing);
        Ok::<_, Box<dyn std::error::Error>>((pool, connection))
    })?;
    drop(runtime);
    let remained_fenced =
        super::CognitiveStoreOpenGuard::acquire_exclusive(owner_layout.cognitive_root()).is_err();

    // Explicitly clean up the real worker even when the old implementation
    // released its fence. A new runtime is not the lost shutdown owner's ACK.
    let cleanup = tokio::runtime::Builder::new_current_thread()
        .enable_all()
        .build()?;
    cleanup.block_on(async {
        connection.close().await?;
        pool.close().await;
        Ok::<_, sqlx::Error>(())
    })?;
    assert!(
        remained_fenced,
        "a lost shutdown owner must retain its fence"
    );
    assert!(
        super::CognitiveStoreOpenGuard::acquire_exclusive(owner_layout.cognitive_root()).is_err(),
        "unrelated cleanup cannot acknowledge the lost shutdown owner"
    );
    Ok(())
}

#[tokio::test]
async fn concurrent_close_waits_for_live_connection_before_recovery_and_reopen()
-> Result<(), Box<dyn std::error::Error>> {
    let temp = TempDir::new()?;
    let owner = agent_id(/*suffix*/ 176);
    let owner_layout = layout(&temp, &owner);
    let store = CognitiveStore::open(&owner_layout).await?;
    let other_store = store.clone();
    let pool = store.pool.clone();
    let mut connection = pool.acquire().await?;

    let first = tokio::spawn(store.close());
    let second = tokio::spawn(other_store.close());
    tokio::time::timeout(std::time::Duration::from_secs(/*secs*/ 2), async {
        while !pool.is_closed() {
            tokio::task::yield_now().await;
        }
    })
    .await?;
    sqlx::query("SELECT 1").execute(&mut *connection).await?;
    assert!(!first.is_finished());
    assert!(!second.is_finished());
    assert!(
        super::CognitiveStoreOpenGuard::acquire_exclusive(owner_layout.cognitive_root()).is_err(),
        "concurrent close must retain the recovery fence while a real connection is alive"
    );

    connection.close().await?;
    tokio::time::timeout(std::time::Duration::from_secs(/*secs*/ 2), async {
        first.await?;
        second.await?;
        Ok::<_, tokio::task::JoinError>(())
    })
    .await??;
    assert_eq!(pool.size(), 0);
    let exclusive =
        super::CognitiveStoreOpenGuard::acquire_exclusive(owner_layout.cognitive_root())?;
    assert!(
        CognitiveStore::open(&owner_layout).await.is_err(),
        "a fresh store cannot bypass the exclusive recovery fence"
    );
    drop(exclusive);
    let reopened = CognitiveStore::open(&owner_layout).await?;
    reopened.close().await;
    Ok(())
}
