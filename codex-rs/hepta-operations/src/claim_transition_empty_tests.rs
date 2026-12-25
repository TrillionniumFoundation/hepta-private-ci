use pretty_assertions::assert_eq;

use super::*;

#[tokio::test]
async fn missing_exact_claim_preserves_row_and_empty_next_claim_commits_recovery() {
    let (directory, store, intent) = setup().await;
    let active = claim(&store, &intent, ClaimKind::Exact, /*owner*/ 1)
        .await
        .unwrap()
        .unwrap();
    assert_eq!(active.fence, 1);
    // Only the fixture changes creation time to place a valid lease in the past.
    // Production clock sampling and both transaction owners remain unchanged.
    alter_fixture(&store, &[
        "DROP TRIGGER cross_owner_outbox_identity_immutable",
        "UPDATE cross_owner_outbox SET lease_until_ms = 1, created_at_ms = 0, updated_at_ms = 0",
    ]).await;
    let worker = StableId::new("worker:next").unwrap();
    let missing = StableId::new("operation:absent").unwrap();
    let before = snapshot(&store).await;
    assert!(matches!(
        store.claim_operation(&intent.scope_id, &missing, &worker, Generation::new(1).unwrap(), Duration::from_secs(30)).await,
        Err(DurableOperationError::Missing(actual)) if actual == missing
    ));
    assert_eq!(snapshot(&store).await, before);
    let absent_destination = StableId::new("destination:absent").unwrap();
    assert_eq!(
        store
            .claim_next(
                &absent_destination,
                &worker,
                Generation::new(1).unwrap(),
                Duration::from_secs(30)
            )
            .await
            .unwrap(),
        None
    );
    let actual: (String, i64, i64, Option<String>, Option<i64>) = sqlx::query_as(
        "SELECT state, fence, attempts, worker_id, lease_until_ms FROM cross_owner_outbox",
    )
    .fetch_one(&store.pool)
    .await
    .unwrap();
    assert_eq!(actual, ("queued".to_owned(), 2, 1, None, None));
    let recovered = snapshot(&store).await;
    store.pool.close().await;
    let reopened = DurableOperationStore::open(&directory.path().join("claims.sqlite3"))
        .await
        .expect("reopen committed empty-queue recovery");
    assert_eq!(snapshot(&reopened).await, recovered);
}

#[tokio::test]
async fn invalid_lease_precedes_missing_selection_and_clock_rollback() {
    let (_directory, store, intent) = setup().await;
    alter_fixture(
        &store,
        &["UPDATE operation_ledger SET updated_at_ms = 9223372036854775807"],
    )
    .await;
    let before = snapshot(&store).await;
    let worker = StableId::new("worker:invalid-lease").unwrap();
    let missing = StableId::new("operation:absent").unwrap();
    for kind in [ClaimKind::Exact, ClaimKind::Next] {
        for millis in [0, 60_001] {
            let lease = Duration::from_millis(millis);
            let generation = Generation::new(1).unwrap();
            let result = match kind {
                ClaimKind::Exact => {
                    store
                        .claim_operation(&intent.scope_id, &missing, &worker, generation, lease)
                        .await
                }
                ClaimKind::Next => {
                    store
                        .claim_next(&intent.destination, &worker, generation, lease)
                        .await
                }
            };
            assert!(matches!(
                result,
                Err(DurableOperationError::Invalid("lease duration"))
            ));
            assert_eq!(snapshot(&store).await, before);
        }
    }
}

#[tokio::test]
async fn exact_clock_rollback_precedes_missing_selection_and_candidate_decode() {
    let (_directory, store, intent) = setup().await;
    alter_fixture(
        &store,
        &["UPDATE operation_ledger SET updated_at_ms = 9223372036854775807, state = X'00'"],
    )
    .await;
    let before = snapshot(&store).await;
    let worker = StableId::new("worker:clock-frontier").unwrap();
    let missing = StableId::new("operation:absent-at-clock-frontier").unwrap();
    for operation in [&intent.operation_id, &missing] {
        assert!(matches!(
            store
                .claim_operation(
                    &intent.scope_id,
                    operation,
                    &worker,
                    Generation::new(1).unwrap(),
                    Duration::from_secs(30)
                )
                .await,
            Err(DurableOperationError::ClockRollback)
        ));
        assert_eq!(snapshot(&store).await, before);
    }
}
