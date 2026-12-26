use super::*;
use pretty_assertions::assert_eq;

#[tokio::test]
async fn diagnostics_distinguish_backoff_lease_retries_and_ack_without_mutating() {
    let temp = TempDir::new().unwrap();
    let store = HeptaEvidenceStore::open(&config(temp.path()))
        .await
        .unwrap();
    let queued = enqueue(&store, /*sequence*/ 1).await;
    let (issuer, _) = fixture(/*sequence*/ 1, u64::MAX);
    let first = claim(&store, queued.delivery_id, /*lease_ms*/ 60_000)
        .await
        .unwrap();
    let leased = store.authbus_outbox_diagnostics().await.unwrap();
    assert_eq!(
        (leased.queued, leased.leased, leased.retained_claim_retries),
        (0, 1, 0)
    );
    store
        .retry_authbus_delivery(&issuer, &first.lease, /*delay_ms*/ 60_000)
        .await
        .unwrap();
    let before = store
        .authbus_delivery_status(queued.delivery_id)
        .await
        .unwrap();
    let backoff = store.authbus_outbox_diagnostics().await.unwrap();
    assert_eq!((backoff.queued, backoff.waiting_for_backoff), (1, 1));
    assert_eq!(
        store
            .authbus_delivery_status(queued.delivery_id)
            .await
            .unwrap(),
        before
    );
    sqlx::query(
        "UPDATE authbus_outbox SET available_at_ms = 0, fence = fence + 1 WHERE delivery_id = ?",
    )
    .bind(queued.delivery_id.as_array().as_slice())
    .execute(&store.pool)
    .await
    .unwrap();
    let second = claim(&store, queued.delivery_id, /*lease_ms*/ 60_000)
        .await
        .unwrap();
    assert_eq!(
        store
            .authbus_outbox_diagnostics()
            .await
            .unwrap()
            .retained_claim_retries,
        1
    );
    assert!(matches!(
        store
            .ack_authbus_delivery(&issuer, &first.lease, Digest32::of_bytes(b"stale"))
            .await,
        Err(AuthBusOutboxError::StaleLease)
    ));
    store
        .ack_authbus_delivery(&issuer, &second.lease, Digest32::of_bytes(b"receipt"))
        .await
        .unwrap();
    let done = store.authbus_outbox_diagnostics().await.unwrap();
    assert_eq!((done.acked, done.retained_ack_latency_samples), (1, 1));
    assert_eq!(done.oldest_unsettled_age_ms, None);
}
