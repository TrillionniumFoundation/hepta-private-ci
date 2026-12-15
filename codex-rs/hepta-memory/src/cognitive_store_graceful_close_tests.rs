//! Retained-descriptor graceful close on the currently supported Unix backend.
//! Windows positive recovery remains a separate, unqualified State dependency.

use super::*;
use pretty_assertions::assert_eq;

#[tokio::test]
async fn graceful_close_retains_store_fence_until_sqlite_connections_finish() {
    let temp = TempDir::new().expect("temp dir");
    let owner = agent_id(197);
    let (store, _, _) = seeded(&temp, &owner).await;
    let anchor = store.recovery_anchor().await.expect("current witness");
    let authority = recovery_authority(&owner);
    let pool = store.pool.clone();
    let connection = pool.acquire().await.expect("retain original connection");
    let closing = tokio::spawn(store.close());

    tokio::time::timeout(std::time::Duration::from_secs(5), async {
        while !pool.is_closed() {
            tokio::task::yield_now().await;
        }
    })
    .await
    .expect("graceful shutdown starts");
    assert!(!closing.is_finished());
    assert!(matches!(
        CognitiveStore::open_with_recovery(
            &layout(&temp, &owner),
            CognitiveRecoveryRequirement::ExactCurrentCut(&anchor),
            &authority,
            &RecoveryVerifier,
        )
        .await,
        Err(CognitiveRecoveryError::Unavailable(reason))
            if reason.contains("cannot fence active store handles")
    ));

    drop(connection);
    tokio::time::timeout(std::time::Duration::from_secs(5), closing)
        .await
        .expect("graceful shutdown finishes")
        .expect("close task succeeds");
    drop(pool);
    let recovered = CognitiveStore::open_with_recovery(
        &layout(&temp, &owner),
        CognitiveRecoveryRequirement::ExactCurrentCut(&anchor),
        &authority,
        &RecoveryVerifier,
    )
    .await
    .expect("recovery follows the completed close");
    assert_eq!(
        recovered.recovery_anchor().await.expect("recovered anchor"),
        anchor
    );
    recovered.close().await;
}
