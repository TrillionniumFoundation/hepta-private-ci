use std::path::Path;

use pretty_assertions::assert_eq;

use super::super::encode_u64;
use super::super::now_millis;
use super::super::owner_handoff_native::codec::Boundary;
use super::super::owner_handoff_native::codec::Native;
use super::super::owner_handoff_native::codec::REPLY_BYTES;
use super::super::owner_handoff_native::codec::REQUEST_BYTES;
use super::generation;
use super::intent;
use crate::DurableOperationError;
use crate::DurableOperationRecord;
use crate::DurableOperationState;
use crate::DurableOutboxState;
use crate::OutboxStatusV1;
use crate::StandaloneSqliteOperationIntentV1 as OperationIntentV1;
use crate::StandaloneSqliteOperationStore;
use codex_hepta_types::Digest32;

// These are explicit SQLite fixtures, not accepted authority or dispatch
// receipts. Both stores run the original migrations and original row decoders.
async fn seeded(
    path: &Path,
    operation_state: DurableOperationState,
    outbox_state: DurableOutboxState,
) -> (StandaloneSqliteOperationStore, OperationIntentV1) {
    let store = StandaloneSqliteOperationStore::open(path)
        .await
        .expect("open fixture");
    let mut operation = intent(b"owner-handoff-real-store-oracle");
    operation.owner_generation = generation(/*value*/ 2);
    store
        .prepare_intent(&operation)
        .await
        .expect("original prepare");
    if operation_state == DurableOperationState::Prepared {
        assert_eq!(outbox_state, DurableOutboxState::Queued);
        return (store, operation);
    }
    let now = now_millis().expect("clock");
    let authority = Digest32::of_bytes(b"fixture-authority");
    let dispatch = Digest32::of_bytes(b"fixture-dispatch");
    let unknown = Digest32::of_bytes(b"fixture-original-unknown");
    sqlx::query(
        "UPDATE operation_ledger SET state = ?, writer_fence = 7, revision = 3,
         authority_epoch = ?, authority_digest = ?, dispatch_digest = ?,
         indeterminate_digest = ?, updated_at_ms = ?",
    )
    .bind(operation_state.as_str())
    .bind(encode_u64(/*value*/ 9))
    .bind(authority.as_array().as_slice())
    .bind(dispatch.as_array().as_slice())
    .bind(unknown.as_array().as_slice())
    .bind(now)
    .execute(&store.pool)
    .await
    .expect("explicit ledger fixture");
    let leased = outbox_state == DurableOutboxState::Leased;
    let worker = leased.then_some("worker:handoff-fixture");
    let lease = leased.then_some(now + 59_000);
    let terminal = (!leased).then_some(now);
    let acknowledgement = (outbox_state == DurableOutboxState::Acknowledged)
        .then_some(dispatch.into_array().to_vec());
    sqlx::query(
        "UPDATE cross_owner_outbox SET state = ?, fence = 9, attempts = 1,
         worker_id = ?, lease_until_ms = ?, terminal_at_ms = ?,
         acknowledgement_digest = ?, updated_at_ms = ?",
    )
    .bind(outbox_state.as_str())
    .bind(worker)
    .bind(lease)
    .bind(terminal)
    .bind(acknowledgement)
    .bind(now)
    .execute(&store.pool)
    .await
    .expect("explicit outbox fixture");
    (store, operation)
}

async fn snapshot(
    store: &StandaloneSqliteOperationStore,
    operation: &OperationIntentV1,
) -> (DurableOperationRecord, OutboxStatusV1) {
    let record = store
        .operation(&operation.scope_id, &operation.operation_id)
        .await
        .expect("read current ledger")
        .expect("ledger row");
    let outbox = store
        .outbox_status(
            &operation.destination,
            &operation.scope_id,
            &operation.operation_id,
        )
        .await
        .expect("read current outbox")
        .expect("outbox row");
    (record, outbox)
}

fn without_wall_clock(
    mut rows: (DurableOperationRecord, OutboxStatusV1),
) -> (DurableOperationRecord, OutboxStatusV1) {
    // Independent real clocks differ. Retain every other field and the presence
    // of each optional timestamp; same-store rollback checks use no normalization.
    assert!(rows.0.updated_at_unix_ms >= rows.0.created_at_unix_ms);
    assert!(rows.1.updated_at_unix_ms >= rows.1.created_at_unix_ms);
    rows.0.created_at_unix_ms = 0;
    rows.0.updated_at_unix_ms = 0;
    rows.0.terminal_at_unix_ms = rows.0.terminal_at_unix_ms.map(|_| 0);
    rows.1.created_at_unix_ms = 0;
    rows.1.updated_at_unix_ms = 0;
    rows.1.next_eligible_unix_ms = 0;
    rows.1.lease_until_unix_ms = rows.1.lease_until_unix_ms.map(|_| 0);
    rows.1.terminal_at_unix_ms = rows.1.terminal_at_unix_ms.map(|_| 0);
    rows
}

fn error_text(error: DurableOperationError) -> String {
    format!("{error:?}: {error}")
}

#[tokio::test]
async fn actual_hia_handoff_two_sqlite_stores_match_full_original_and_replay() {
    for (state, outbox, owner) in [
        (
            DurableOperationState::Dispatching,
            DurableOutboxState::Leased,
            3,
        ),
        (
            DurableOperationState::Dispatched,
            DurableOutboxState::Acknowledged,
            1_u64 << 63,
        ),
        (
            DurableOperationState::Indeterminate,
            DurableOutboxState::Indeterminate,
            u64::MAX,
        ),
    ] {
        let left_dir = tempfile::tempdir().expect("native tempdir");
        let right_dir = tempfile::tempdir().expect("reference tempdir");
        let (left, operation) =
            seeded(&left_dir.path().join("native.sqlite3"), state, outbox).await;
        let (right, _) = seeded(&right_dir.path().join("reference.sqlite3"), state, outbox).await;
        let before = snapshot(&left, &operation).await;
        let generation = generation(owner);
        let adopted = left
            .adopt_unsettled_generation(&operation.scope_id, &operation.operation_id, generation)
            .await
            .expect("public actual HIA route");
        right
            .adopt_unsettled_generation_original(
                &operation.scope_id,
                &operation.operation_id,
                generation,
            )
            .await
            .expect("complete original async method");
        let left_rows = snapshot(&left, &operation).await;
        let right_rows = snapshot(&right, &operation).await;
        assert_eq!(
            without_wall_clock(left_rows.clone()),
            without_wall_clock(right_rows)
        );
        assert_eq!(adopted, left_rows.0);
        assert_eq!(adopted.writer_fence, 10);
        assert_eq!(adopted.revision, before.0.revision + 1);
        assert_eq!(adopted.intent.owner_generation, generation);
        assert_eq!(left_rows.1.intent.owner_generation, generation);
        assert_eq!(adopted.state, DurableOperationState::Indeterminate);
        if state == DurableOperationState::Indeterminate {
            assert_eq!(adopted.indeterminate_digest, before.0.indeterminate_digest);
        }
        let replay = left
            .adopt_unsettled_generation(&operation.scope_id, &operation.operation_id, generation)
            .await
            .expect("equal generation replay");
        assert_eq!(replay, adopted);
        assert_eq!(snapshot(&left, &operation).await, left_rows);
        left.close().await;
        right.close().await;
    }
}

#[tokio::test]
async fn actual_hia_handoff_prefix_errors_precede_corrupt_outbox_decode() {
    let left_dir = tempfile::tempdir().expect("native tempdir");
    let right_dir = tempfile::tempdir().expect("reference tempdir");
    let (left, operation) = seeded(
        &left_dir.path().join("native.sqlite3"),
        DurableOperationState::Prepared,
        DurableOutboxState::Queued,
    )
    .await;
    let (right, _) = seeded(
        &right_dir.path().join("reference.sqlite3"),
        DurableOperationState::Prepared,
        DurableOutboxState::Queued,
    )
    .await;
    for store in [&left, &right] {
        let mut connection = store.pool.acquire().await.expect("fixture connection");
        sqlx::query("PRAGMA ignore_check_constraints = ON")
            .persistent(/*persistent*/ false)
            .execute(&mut *connection)
            .await
            .expect("explicit corruption fixture");
        sqlx::query("UPDATE cross_owner_outbox SET fence = -1")
            .execute(&mut *connection)
            .await
            .expect("negative stored fence");
        sqlx::query("PRAGMA ignore_check_constraints = OFF")
            .persistent(/*persistent*/ false)
            .execute(&mut *connection)
            .await
            .expect("restore check constraints");
    }
    let before = left
        .operation(&operation.scope_id, &operation.operation_id)
        .await
        .expect("ledger")
        .expect("row");
    assert_eq!(
        left.adopt_unsettled_generation(
            &operation.scope_id,
            &operation.operation_id,
            generation(/*value*/ 2),
        )
        .await
        .expect("replay before loading corrupt outbox"),
        before
    );
    right
        .adopt_unsettled_generation_original(
            &operation.scope_id,
            &operation.operation_id,
            generation(/*value*/ 2),
        )
        .await
        .expect("original replay also precedes outbox");
    for owner in [1, 3] {
        let a = left
            .adopt_unsettled_generation(
                &operation.scope_id,
                &operation.operation_id,
                generation(owner),
            )
            .await
            .expect_err("prefix error");
        let b = right
            .adopt_unsettled_generation_original(
                &operation.scope_id,
                &operation.operation_id,
                generation(owner),
            )
            .await
            .expect_err("original prefix error");
        assert_eq!(error_text(a), error_text(b));
    }
    for store in [&left, &right] {
        sqlx::query("UPDATE operation_ledger SET state = 'indeterminate'")
            .execute(&store.pool)
            .await
            .expect("advance fixture to handoff branch");
    }
    let a = left
        .adopt_unsettled_generation(
            &operation.scope_id,
            &operation.operation_id,
            generation(/*value*/ 3),
        )
        .await
        .expect_err("negative fence decode");
    let b = right
        .adopt_unsettled_generation_original(
            &operation.scope_id,
            &operation.operation_id,
            generation(/*value*/ 3),
        )
        .await
        .expect_err("original negative fence decode");
    assert_eq!(error_text(a), error_text(b));
    assert!(
        matches!(left.adopt_unsettled_generation(&operation.scope_id,
        &operation.operation_id, generation(/*value*/ 3)).await,
        Err(DurableOperationError::Corrupt(message)) if message == "negative integer")
    );
    for store in [&left, &right] {
        sqlx::query("UPDATE cross_owner_outbox SET fence = 0")
            .execute(&store.pool)
            .await
            .expect("repair corruption fixture");
    }
    let a = left
        .adopt_unsettled_generation(
            &operation.scope_id,
            &operation.operation_id,
            generation(/*value*/ 3),
        )
        .await
        .expect_err("queued outbox state");
    let b = right
        .adopt_unsettled_generation_original(
            &operation.scope_id,
            &operation.operation_id,
            generation(/*value*/ 3),
        )
        .await
        .expect_err("original queued state");
    assert_eq!(error_text(a), error_text(b));
    left.close().await;
    right.close().await;
}

struct FailSecond {
    calls: usize,
}

impl Boundary for FailSecond {
    fn invoke(
        &mut self,
        source: &[u8; REQUEST_BYTES],
        output: &mut [u8; REPLY_BYTES],
    ) -> Result<u32, DurableOperationError> {
        self.calls += 1;
        if self.calls == 2 {
            return Err(DurableOperationError::NativeBoundary);
        }
        Native.invoke(source, output)
    }
}

#[tokio::test]
async fn actual_hia_handoff_late_boundary_and_sql_failure_rollback_complete_rows() {
    let left_dir = tempfile::tempdir().expect("native tempdir");
    let right_dir = tempfile::tempdir().expect("reference tempdir");
    let (left, operation) = seeded(
        &left_dir.path().join("native.sqlite3"),
        DurableOperationState::Indeterminate,
        DurableOutboxState::Indeterminate,
    )
    .await;
    let (right, _) = seeded(
        &right_dir.path().join("reference.sqlite3"),
        DurableOperationState::Indeterminate,
        DurableOutboxState::Indeterminate,
    )
    .await;
    let before_left = snapshot(&left, &operation).await;
    let before_right = snapshot(&right, &operation).await;
    let mut boundary = FailSecond { calls: 0 };
    assert!(matches!(
        left.adopt_hia_with(
            &operation.scope_id,
            &operation.operation_id,
            generation(/*value*/ 3),
            &mut boundary
        )
        .await,
        Err(DurableOperationError::NativeBoundary)
    ));
    assert_eq!(boundary.calls, 2);
    assert_eq!(snapshot(&left, &operation).await, before_left);
    for store in [&left, &right] {
        let mut connection = store.pool.acquire().await.expect("DDL connection");
        sqlx::query(
            "CREATE TRIGGER handoff_test_abort BEFORE UPDATE ON cross_owner_outbox
                     BEGIN SELECT RAISE(ABORT, 'handoff fixture abort'); END",
        )
        .persistent(/*persistent*/ false)
        .execute(&mut *connection)
        .await
        .expect("install second-write failure");
    }
    let a = left
        .adopt_unsettled_generation(
            &operation.scope_id,
            &operation.operation_id,
            generation(/*value*/ 3),
        )
        .await
        .expect_err("second SQL rejects");
    let b = right
        .adopt_unsettled_generation_original(
            &operation.scope_id,
            &operation.operation_id,
            generation(/*value*/ 3),
        )
        .await
        .expect_err("original second SQL rejects");
    assert!(matches!(&a, DurableOperationError::Unavailable(_)));
    assert_eq!(error_text(a), error_text(b));
    assert_eq!(snapshot(&left, &operation).await, before_left);
    assert_eq!(snapshot(&right, &operation).await, before_right);
    for store in [&left, &right] {
        let mut connection = store.pool.acquire().await.expect("DDL connection");
        sqlx::query("DROP TRIGGER handoff_test_abort")
            .persistent(/*persistent*/ false)
            .execute(&mut *connection)
            .await
            .expect("remove failure fixture");
    }
    left.adopt_unsettled_generation(
        &operation.scope_id,
        &operation.operation_id,
        generation(/*value*/ 3),
    )
    .await
    .expect("actual recovery");
    right
        .adopt_unsettled_generation_original(
            &operation.scope_id,
            &operation.operation_id,
            generation(/*value*/ 3),
        )
        .await
        .expect("original recovery");
    assert_eq!(
        without_wall_clock(snapshot(&left, &operation).await),
        without_wall_clock(snapshot(&right, &operation).await)
    );
    left.close().await;
    right.close().await;
}

#[tokio::test]
async fn actual_hia_handoff_keeps_signed_sql_capacity_after_full_u64_decision() {
    let left_dir = tempfile::tempdir().expect("native tempdir");
    let right_dir = tempfile::tempdir().expect("reference tempdir");
    let (left, operation) = seeded(
        &left_dir.path().join("native.sqlite3"),
        DurableOperationState::Indeterminate,
        DurableOutboxState::Indeterminate,
    )
    .await;
    let (right, _) = seeded(
        &right_dir.path().join("reference.sqlite3"),
        DurableOperationState::Indeterminate,
        DurableOutboxState::Indeterminate,
    )
    .await;
    for store in [&left, &right] {
        sqlx::query("UPDATE cross_owner_outbox SET fence = ?")
            .bind(i64::MAX)
            .execute(&store.pool)
            .await
            .expect("signed storage edge");
    }
    let before_left = snapshot(&left, &operation).await;
    let before_right = snapshot(&right, &operation).await;
    let a = left
        .adopt_unsettled_generation(
            &operation.scope_id,
            &operation.operation_id,
            generation(u64::MAX),
        )
        .await
        .expect_err("signed write capacity");
    let b = right
        .adopt_unsettled_generation_original(
            &operation.scope_id,
            &operation.operation_id,
            generation(u64::MAX),
        )
        .await
        .expect_err("original signed write capacity");
    assert!(matches!(&a, DurableOperationError::Capacity));
    assert_eq!(error_text(a), error_text(b));
    assert_eq!(snapshot(&left, &operation).await, before_left);
    assert_eq!(snapshot(&right, &operation).await, before_right);
    for store in [&left, &right] {
        sqlx::query("UPDATE cross_owner_outbox SET fence = 9")
            .execute(&store.pool)
            .await
            .expect("repair exact stored value");
    }
    left.adopt_unsettled_generation(
        &operation.scope_id,
        &operation.operation_id,
        generation(u64::MAX),
    )
    .await
    .expect("complete current row is re-read");
    right
        .adopt_unsettled_generation_original(
            &operation.scope_id,
            &operation.operation_id,
            generation(u64::MAX),
        )
        .await
        .expect("original repaired row");
    assert_eq!(
        without_wall_clock(snapshot(&left, &operation).await),
        without_wall_clock(snapshot(&right, &operation).await)
    );
    left.close().await;
    right.close().await;
}
