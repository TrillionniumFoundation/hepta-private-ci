use std::time::Duration;

use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;
use sqlx::Row;

use crate::DispatchClaim;
use crate::DurableOperationError;
use crate::StandaloneSqliteOperationIntentV1 as OperationIntentV1;
use crate::StandaloneSqliteOperationStore;

#[path = "claim_transition_empty_tests.rs"]
mod empty_tests;

#[derive(Clone, Copy)]
enum ClaimKind {
    Exact,
    Next,
}

async fn setup() -> (
    tempfile::TempDir,
    StandaloneSqliteOperationStore,
    OperationIntentV1,
) {
    let directory = tempfile::tempdir().expect("tempdir");
    let store = StandaloneSqliteOperationStore::open(&directory.path().join("claims.sqlite3"))
        .await
        .expect("open");
    let intent = OperationIntentV1 {
        scope_id: StableId::new("scope:claim-transition").unwrap(),
        operation_id: StableId::new("operation:claim-transition").unwrap(),
        expected_predecessor: None,
        destination: StableId::new("destination:claim-transition").unwrap(),
        payload_digest: Digest32::of_bytes(b"claim-transition"),
        owner_generation: Generation::new(1).unwrap(),
    };
    store.prepare_intent(&intent).await.expect("prepare");
    (directory, store, intent)
}

async fn alter_fixture(store: &StandaloneSqliteOperationStore, statements: &[&'static str]) {
    let mut connection = store.pool.acquire().await.unwrap();
    sqlx::query("PRAGMA ignore_check_constraints = ON")
        .execute(&mut *connection)
        .await
        .unwrap();
    for &statement in statements {
        sqlx::query(statement)
            .execute(&mut *connection)
            .await
            .unwrap();
    }
    sqlx::query("PRAGMA ignore_check_constraints = OFF")
        .execute(&mut *connection)
        .await
        .unwrap();
}

async fn snapshot(store: &StandaloneSqliteOperationStore) -> Vec<String> {
    let row = sqlx::query(
        "SELECT quote(l.owner_generation), quote(l.revision), quote(l.writer_fence),
                quote(l.state), quote(l.updated_at_ms), quote(l.terminal_at_ms),
                quote(l.destination), quote(o.owner_generation), quote(o.state),
                quote(o.fence), quote(o.attempts), quote(o.worker_id), quote(o.lease_until_ms),
                quote(o.next_eligible_at_ms), quote(o.updated_at_ms), quote(o.terminal_at_ms)
         FROM operation_ledger l JOIN cross_owner_outbox o
         ON l.scope_id = o.scope_id AND l.operation_id = o.operation_id",
    )
    .fetch_one(&store.pool)
    .await
    .unwrap();
    (0..row.len()).map(|index| row.get(index)).collect()
}

async fn claim(
    store: &StandaloneSqliteOperationStore,
    intent: &OperationIntentV1,
    kind: ClaimKind,
    owner: u64,
) -> Result<Option<DispatchClaim>, DurableOperationError> {
    let worker = StableId::new("worker:claim-transition").unwrap();
    let generation = Generation::new(owner).unwrap();
    let lease = Duration::from_secs(30);
    match kind {
        ClaimKind::Exact => {
            store
                .claim_operation(
                    &intent.scope_id,
                    &intent.operation_id,
                    &worker,
                    generation,
                    lease,
                )
                .await
        }
        ClaimKind::Next => {
            store
                .claim_next(&intent.destination, &worker, generation, lease)
                .await
        }
    }
}

#[tokio::test]
async fn exact_ineligible_does_not_decode_generation_or_attempts() {
    let (_directory, store, intent) = setup().await;
    alter_fixture(&store, &[
        "UPDATE operation_ledger SET owner_generation = X'00'",
        "UPDATE cross_owner_outbox SET state = 'unknown', owner_generation = X'00', attempts = -1",
    ]).await;
    let before = snapshot(&store).await;
    assert_eq!(
        claim(&store, &intent, ClaimKind::Exact, /*owner*/ 1)
            .await
            .unwrap(),
        None
    );
    assert_eq!(snapshot(&store).await, before);
}

#[tokio::test]
async fn exact_nonprepared_still_decodes_outbox_and_signed_schedule_first() {
    for statement in [
        "UPDATE cross_owner_outbox SET state = X'00'",
        "UPDATE cross_owner_outbox SET next_eligible_at_ms = X'00'",
    ] {
        let (_directory, store, intent) = setup().await;
        alter_fixture(
            &store,
            &[
                "UPDATE operation_ledger SET state = 'indeterminate'",
                statement,
            ],
        )
        .await;
        let before = snapshot(&store).await;
        assert!(matches!(
            claim(&store, &intent, ClaimKind::Exact, /*owner*/ 1).await,
            Err(DurableOperationError::Unavailable(_))
        ));
        assert_eq!(snapshot(&store).await, before);
    }
}

#[tokio::test]
async fn stale_generation_precedes_corrupt_attempts_in_both_claim_paths() {
    for kind in [ClaimKind::Exact, ClaimKind::Next] {
        let (_directory, store, intent) = setup().await;
        alter_fixture(&store, &[
            "UPDATE operation_ledger SET owner_generation = X'0000000000000002'",
            "UPDATE cross_owner_outbox SET owner_generation = X'0000000000000002', attempts = -1",
        ]).await;
        let before = snapshot(&store).await;
        assert!(matches!(
            claim(&store, &intent, kind, /*owner*/ 1).await,
            Err(DurableOperationError::StaleGeneration)
        ));
        assert_eq!(snapshot(&store).await, before);
    }
}

#[tokio::test]
async fn attempt_limit_keeps_exact_rollback_and_next_quarantine_sql_arithmetic() {
    for kind in [ClaimKind::Exact, ClaimKind::Next] {
        let (_directory, store, intent) = setup().await;
        alter_fixture(
            &store,
            &[
                "UPDATE operation_ledger SET revision = 8",
                "UPDATE cross_owner_outbox SET attempts = 16, fence = -1",
            ],
        )
        .await;
        let before = snapshot(&store).await;
        assert!(matches!(
            claim(&store, &intent, kind, /*owner*/ 1).await,
            Err(DurableOperationError::Capacity)
        ));
        match kind {
            ClaimKind::Exact => assert_eq!(snapshot(&store).await, before),
            ClaimKind::Next => {
                let actual: (String, String, i64, i64, i64) = sqlx::query_as(
                    "SELECT l.state, o.state, l.revision, o.fence, o.attempts
                     FROM operation_ledger l JOIN cross_owner_outbox o
                     ON l.scope_id = o.scope_id AND l.operation_id = o.operation_id",
                )
                .fetch_one(&store.pool)
                .await
                .unwrap();
                assert_eq!(
                    actual,
                    ("quarantined".to_owned(), "quarantined".to_owned(), 9, 0, 16)
                );
            }
        }
    }
}

#[tokio::test]
async fn exact_negative_schedule_reaches_the_original_generation_decoder() {
    let (_directory, store, intent) = setup().await;
    alter_fixture(
        &store,
        &[
            "UPDATE operation_ledger SET owner_generation = X'00'",
            "UPDATE cross_owner_outbox SET next_eligible_at_ms = -1",
        ],
    )
    .await;
    let before = snapshot(&store).await;
    assert!(matches!(
        claim(&store, &intent, ClaimKind::Exact, /*owner*/ 1).await,
        Err(DurableOperationError::Corrupt(message)) if message == "invalid generation width"
    ));
    assert_eq!(snapshot(&store).await, before);
}

#[tokio::test]
async fn zero_generation_retains_raw_exact_and_typed_next_admission() {
    for kind in [ClaimKind::Exact, ClaimKind::Next] {
        let (_directory, store, intent) = setup().await;
        alter_fixture(
            &store,
            &[
                "UPDATE operation_ledger SET owner_generation = X'0000000000000000'",
                "UPDATE cross_owner_outbox SET owner_generation = X'0000000000000000'",
            ],
        )
        .await;
        let before = snapshot(&store).await;
        let result = claim(&store, &intent, kind, /*owner*/ 1).await;
        match kind {
            ClaimKind::Exact => assert_eq!(
                result.unwrap().unwrap().owner_generation,
                Generation::new(1).unwrap()
            ),
            ClaimKind::Next => {
                assert!(matches!(result, Err(DurableOperationError::Corrupt(_))));
                assert_eq!(snapshot(&store).await, before);
            }
        }
    }
}

#[tokio::test]
async fn generation_sources_remain_distinct_for_exact_and_next() {
    for kind in [ClaimKind::Exact, ClaimKind::Next] {
        let (_directory, store, intent) = setup().await;
        alter_fixture(
            &store,
            &["UPDATE operation_ledger SET owner_generation = X'0000000000000005'"],
        )
        .await;
        let before = snapshot(&store).await;
        let result = claim(&store, &intent, kind, /*owner*/ 1).await;
        match kind {
            ClaimKind::Exact => {
                assert!(matches!(
                    result,
                    Err(DurableOperationError::StaleGeneration)
                ));
                assert_eq!(snapshot(&store).await, before);
            }
            ClaimKind::Next => assert_eq!(
                result.unwrap().unwrap().owner_generation,
                Generation::new(1).unwrap()
            ),
        }
    }
}

#[tokio::test]
async fn late_fence_bind_does_not_mask_revision_corruption() {
    for kind in [ClaimKind::Exact, ClaimKind::Next] {
        let (_directory, store, intent) = setup().await;
        alter_fixture(
            &store,
            &[
                "UPDATE operation_ledger SET revision = -1",
                "UPDATE cross_owner_outbox SET fence = 9223372036854775807",
            ],
        )
        .await;
        let before = snapshot(&store).await;
        let expected = match kind {
            ClaimKind::Exact => "invalid operation revision",
            ClaimKind::Next => "negative integer",
        };
        assert!(matches!(
            claim(&store, &intent, kind, /*owner*/ 1).await,
            Err(DurableOperationError::Corrupt(message)) if message == expected
        ));
        assert_eq!(snapshot(&store).await, before);
    }
}

#[tokio::test]
async fn late_fence_bind_does_not_mask_destination_decode_failure() {
    for kind in [ClaimKind::Exact, ClaimKind::Next] {
        let (_directory, store, intent) = setup().await;
        alter_fixture(
            &store,
            &[
                "DROP TRIGGER operation_ledger_identity_immutable",
                "UPDATE operation_ledger SET destination = X'00'",
                "UPDATE cross_owner_outbox SET fence = 9223372036854775807",
            ],
        )
        .await;
        let before = snapshot(&store).await;
        assert!(matches!(
            claim(&store, &intent, kind, /*owner*/ 1).await,
            Err(DurableOperationError::Unavailable(_))
        ));
        assert_eq!(snapshot(&store).await, before);
    }
}

#[tokio::test]
async fn first_update_failure_precedes_second_update_revision_bind_overflow() {
    for kind in [ClaimKind::Exact, ClaimKind::Next] {
        let (_directory, store, intent) = setup().await;
        alter_fixture(
            &store,
            &[
                "UPDATE operation_ledger SET revision = 9223372036854775807",
                "CREATE TRIGGER claim_update_refused BEFORE UPDATE ON cross_owner_outbox
             BEGIN SELECT RAISE(ABORT, 'claim_outbox_blocked'); END",
            ],
        )
        .await;
        let before = snapshot(&store).await;
        assert!(matches!(
            claim(&store, &intent, kind, /*owner*/ 1).await,
            Err(DurableOperationError::Unavailable(message)) if message.contains("claim_outbox_blocked")
        ));
        assert_eq!(snapshot(&store).await, before);
    }
}

#[tokio::test]
async fn revision_bind_overflow_rolls_back_the_already_updated_outbox() {
    for kind in [ClaimKind::Exact, ClaimKind::Next] {
        let (directory, store, intent) = setup().await;
        alter_fixture(
            &store,
            &["UPDATE operation_ledger SET revision = 9223372036854775807"],
        )
        .await;
        let before = snapshot(&store).await;
        assert!(matches!(
            claim(&store, &intent, kind, /*owner*/ 1).await,
            Err(DurableOperationError::Capacity)
        ));
        assert_eq!(snapshot(&store).await, before);
        store.pool.close().await;
        let reopened =
            StandaloneSqliteOperationStore::open(&directory.path().join("claims.sqlite3"))
                .await
                .expect("reopen after rollback");
        assert_eq!(snapshot(&reopened).await, before);
    }
}

#[tokio::test]
async fn renew_revision_bind_failure_rolls_back_outbox_and_preserves_first_update_error() {
    for refuse_first_update in [false, true] {
        let (directory, store, intent) = setup().await;
        let claimed = claim(&store, &intent, ClaimKind::Next, /*owner*/ 1)
            .await
            .expect("claim before renew boundary")
            .expect("valid claim");
        alter_fixture(
            &store,
            &["UPDATE operation_ledger SET revision = 9223372036854775807"],
        )
        .await;
        if refuse_first_update {
            alter_fixture(
                &store,
                &[
                    "CREATE TRIGGER renew_update_refused BEFORE UPDATE ON cross_owner_outbox
                   BEGIN SELECT RAISE(ABORT, 'renew_outbox_blocked'); END",
                ],
            )
            .await;
        }
        let before = snapshot(&store).await;

        // The counter still fits u64. The signed revision bind remains after
        // the first outbox UPDATE, including that UPDATE's original error.
        let result = store
            .renew_claim(&claimed, Duration::from_secs(/*secs*/ 30))
            .await;
        if refuse_first_update {
            assert!(matches!(
                result,
                Err(DurableOperationError::Unavailable(message))
                    if message.contains("renew_outbox_blocked")
            ));
        } else {
            assert!(matches!(result, Err(DurableOperationError::Capacity)));
        }
        assert_eq!(snapshot(&store).await, before);
        if refuse_first_update {
            alter_fixture(&store, &["DROP TRIGGER renew_update_refused"]).await;
        }
        store.pool.close().await;
        let reopened =
            StandaloneSqliteOperationStore::open(&directory.path().join("claims.sqlite3"))
                .await
                .expect("reopen after failed renew");
        assert_eq!(snapshot(&reopened).await, before);
        reopened.close().await;
    }
}
