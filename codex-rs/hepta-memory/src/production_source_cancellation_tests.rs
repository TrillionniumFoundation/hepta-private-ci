use super::*;
use std::task::Poll;

use pretty_assertions::assert_eq;

#[tokio::test(flavor = "current_thread")]
async fn dropped_source_dispatch_fences_original_pool_before_writer_lock_release() {
    let temp = TempDir::new().expect("temp");
    let store = store(&temp).await;
    let owner = store.owner_agent_id().clone();
    let target = CognitiveSourceOutboxTarget::new(
        store.clone(),
        CognitiveAccess::agent_private(owner.clone()),
    )
    .expect("source target");
    let held = store
        .pool
        .begin_with("BEGIN IMMEDIATE")
        .await
        .expect("writer lock");
    let operation_id = "operation:cancelled-source";
    let (draft, payload) = source_payload(operation_id, b"cancelled before settlement");
    let intent = operation(
        &owner,
        operation_id,
        &payload,
        &draft,
        /*predecessor*/ None,
    );
    let mut dispatch = target.dispatch(direct_request(&intent, payload));
    std::future::poll_fn(|context| {
        assert!(dispatch.as_mut().poll(context).is_pending());
        Poll::Ready(())
    })
    .await;
    drop(dispatch);
    assert!(!store.commit_gate.commit_allowed());
    held.rollback().await.expect("release original writer lock");
    assert!(matches!(
        store
            .append_source(&CognitiveAccess::agent_private(owner), &draft)
            .await,
        Err(CognitiveStoreError::Unavailable(_))
    ));
    let rows: i64 = sqlx::query_scalar("SELECT COUNT(*) FROM source_ledger")
        .fetch_one(&store.pool)
        .await
        .expect("source count");
    assert_eq!(rows, 0);
    drop(target);
    store.close().await;
}
