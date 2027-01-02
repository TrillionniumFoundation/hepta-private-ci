use super::*;

use pretty_assertions::assert_eq;

async fn state(
    store: &StandaloneSqliteOperationStore,
    intent: &OperationIntentV1,
) -> (DurableOperationRecord, OutboxStatusV1) {
    (
        store
            .operation(&intent.scope_id, &intent.operation_id)
            .await
            .expect("operation read")
            .expect("operation row"),
        store
            .outbox_status(&intent.destination, &intent.scope_id, &intent.operation_id)
            .await
            .expect("outbox read")
            .expect("outbox row"),
    )
}

async fn prepare_indeterminate(store: &StandaloneSqliteOperationStore, intent: &OperationIntentV1) {
    store
        .prepare_intent(intent)
        .await
        .expect("prepare operation");
    store
        .claim_next(
            &intent.destination,
            &stable_id("worker:terminal"),
            intent.owner_generation,
            Duration::from_secs(/*secs*/ 1),
        )
        .await
        .expect("claim operation")
        .expect("claim row");
    let claimed = state(store, intent).await;
    assert_eq!(claimed.0.state, DurableOperationState::Prepared);
    assert_eq!(claimed.1.state, DurableOutboxState::Leased);

    // A claim leaves the operation prepared. These tests start at the existing
    // terminal-observer entry, using the unresolved fixture pattern from the
    // retirement tests. Keep both rows unleased so reopen cannot race expiry.
    let mut tx = store
        .pool
        .begin_with("BEGIN IMMEDIATE")
        .await
        .expect("fixture transaction");
    let now = now_millis().expect("fixture clock");
    sqlx::query(
        "UPDATE operation_ledger SET state = 'indeterminate', indeterminate_digest = ?,
         revision = revision + 1, updated_at_ms = ? WHERE scope_id = ? AND operation_id = ?",
    )
    .bind(
        Digest32::of_bytes(b"unresolved terminal fixture")
            .as_array()
            .as_slice(),
    )
    .bind(now)
    .bind(intent.scope_id.as_str())
    .bind(intent.operation_id.as_str())
    .execute(&mut *tx)
    .await
    .expect("fixture indeterminate operation");
    sqlx::query(
        "UPDATE cross_owner_outbox SET state = 'indeterminate', fence = fence + 1,
         worker_id = NULL, lease_until_ms = NULL, updated_at_ms = ?, terminal_at_ms = ?
         WHERE destination = ? AND scope_id = ? AND operation_id = ?",
    )
    .bind(now)
    .bind(now)
    .bind(intent.destination.as_str())
    .bind(intent.scope_id.as_str())
    .bind(intent.operation_id.as_str())
    .execute(&mut *tx)
    .await
    .expect("fixture indeterminate outbox");
    tx.commit().await.expect("commit unresolved fixture");

    let unresolved = state(store, intent).await;
    assert_eq!(unresolved.0.state, DurableOperationState::Indeterminate);
    assert_eq!(unresolved.1.state, DurableOutboxState::Indeterminate);
    assert_eq!(unresolved.1.lease_until_unix_ms, None);
}

fn observation(intent: &OperationIntentV1) -> ReconciliationReceiptV1 {
    ReconciliationReceiptV1 {
        outcome: ReconciliationOutcome::Applied,
        evidence_digest: Digest32::of_bytes(b"destination terminal evidence"),
        observer_id: stable_id("observer:terminal"),
        observer_generation: intent.owner_generation,
    }
}

#[tokio::test]
async fn terminal_outbox_signed_fence_failure_rolls_back_prior_ledger_update() {
    let directory = tempfile::tempdir().expect("tempdir");
    let path = directory.path().join("operations.sqlite3");
    let store = StandaloneSqliteOperationStore::open(&path)
        .await
        .expect("open");
    let intent = intent(b"outbox fence boundary");
    prepare_indeterminate(&store, &intent).await;
    sqlx::query("UPDATE cross_owner_outbox SET fence = ? WHERE operation_id = ?")
        .bind(i64::MAX)
        .bind(intent.operation_id.as_str())
        .execute(&store.pool)
        .await
        .expect("fixture maximum signed fence");
    let before = state(&store, &intent).await;
    assert!(matches!(
        store
            .observe_terminal(
                &intent.scope_id,
                &intent.operation_id,
                &observation(&intent)
            )
            .await,
        Err(DurableOperationError::Capacity)
    ));
    assert_eq!(state(&store, &intent).await, before);
    store.close().await;
    let reopened = StandaloneSqliteOperationStore::open(&path)
        .await
        .expect("reopen");
    assert_eq!(state(&reopened, &intent).await, before);
}

#[tokio::test]
async fn terminal_revision_signed_failure_does_not_acknowledge_outbox() {
    let directory = tempfile::tempdir().expect("tempdir");
    let store = StandaloneSqliteOperationStore::open(&directory.path().join("operations.sqlite3"))
        .await
        .expect("open");
    let intent = intent(b"revision boundary");
    prepare_indeterminate(&store, &intent).await;
    sqlx::query("UPDATE operation_ledger SET revision = ? WHERE operation_id = ?")
        .bind(i64::MAX)
        .bind(intent.operation_id.as_str())
        .execute(&store.pool)
        .await
        .expect("fixture maximum signed revision");
    let before = state(&store, &intent).await;
    assert!(matches!(
        store
            .observe_terminal(
                &intent.scope_id,
                &intent.operation_id,
                &observation(&intent)
            )
            .await,
        Err(DurableOperationError::Capacity)
    ));
    assert_eq!(state(&store, &intent).await, before);
}

#[tokio::test]
async fn terminal_replay_after_reopen_and_conflict_preserve_both_rows() {
    let directory = tempfile::tempdir().expect("tempdir");
    let path = directory.path().join("operations.sqlite3");
    let store = StandaloneSqliteOperationStore::open(&path)
        .await
        .expect("open");
    let intent = intent(b"terminal replay");
    prepare_indeterminate(&store, &intent).await;
    let receipt = observation(&intent);
    let terminal = store
        .observe_terminal(&intent.scope_id, &intent.operation_id, &receipt)
        .await
        .expect("terminal observation");
    let before = state(&store, &intent).await;
    store.close().await;
    let reopened = StandaloneSqliteOperationStore::open(&path)
        .await
        .expect("reopen");
    assert_eq!(
        reopened
            .observe_terminal(&intent.scope_id, &intent.operation_id, &receipt)
            .await
            .expect("exact replay"),
        terminal
    );
    assert_eq!(state(&reopened, &intent).await, before);
    let changed = ReconciliationReceiptV1 {
        evidence_digest: Digest32::of_bytes(b"different destination evidence"),
        ..receipt
    };
    match reopened
        .observe_terminal(&intent.scope_id, &intent.operation_id, &changed)
        .await
        .expect_err("conflicting terminal observation")
    {
        DurableOperationError::Conflict(id) => assert_eq!(id, intent.operation_id),
        error => panic!("unexpected error: {error}"),
    }
    assert_eq!(state(&reopened, &intent).await, before);
}

#[tokio::test]
async fn acknowledged_outbox_keeps_full_row_when_operation_first_becomes_terminal() {
    let directory = tempfile::tempdir().expect("tempdir");
    let store = StandaloneSqliteOperationStore::open(&directory.path().join("operations.sqlite3"))
        .await
        .expect("open");
    let intent = intent(b"acknowledged outbox");
    prepare_indeterminate(&store, &intent).await;
    sqlx::query(
        "UPDATE cross_owner_outbox SET state = 'acked', fence = ?, worker_id = NULL,
         lease_until_ms = NULL, acknowledgement_digest = ?, terminal_at_ms = updated_at_ms
         WHERE operation_id = ?",
    )
    .bind(i64::MAX)
    .bind(
        Digest32::of_bytes(b"existing acknowledgement")
            .as_array()
            .as_slice(),
    )
    .bind(intent.operation_id.as_str())
    .execute(&store.pool)
    .await
    .expect("fixture prior acknowledgement");
    let before = state(&store, &intent).await;
    let terminal = store
        .observe_terminal(
            &intent.scope_id,
            &intent.operation_id,
            &observation(&intent),
        )
        .await
        .expect("operation terminal with existing acknowledgement");
    let after = state(&store, &intent).await;
    assert_eq!(after, (terminal, before.1));
}
