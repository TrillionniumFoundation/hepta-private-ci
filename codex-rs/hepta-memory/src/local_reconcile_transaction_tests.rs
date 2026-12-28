//! Original transaction-control differential tests. These are not yet run.
//! Each side owns a separate database with identical full business identities.
use pretty_assertions::assert_eq;
use sqlx::Column;
use sqlx::Row;
use sqlx::TypeInfo;
use sqlx::ValueRef;
use tempfile::TempDir;

use super::LocalLeaseOutbox;
use super::LocalLeaseOutboxError;
use super::LocalOutcomeState;
use super::LocalReconcileOutcome;
use crate::CognitiveStore;
use crate::LocalLeaseAcquire;
use crate::cognitive_test_support::agent_id;
use crate::cognitive_test_support::layout;
use crate::cognitive_test_support::with_lease_test_unix_seconds;

struct Scenario {
    _temp: TempDir,
    store: CognitiveStore,
    owner: LocalLeaseOutbox,
    occurrence: String,
}

async fn scenario() -> Scenario {
    let temp = TempDir::new().expect("independent store directory");
    let identity = agent_id(/*suffix*/ 219);
    let store = CognitiveStore::open(&layout(&temp, &identity))
        .await
        .expect("store");
    let owner = match store
        .acquire_local_lease("l".repeat(512), 1, "f".repeat(256))
        .await
        .expect("full-length original lease")
    {
        LocalLeaseAcquire::Acquired(owner) | LocalLeaseAcquire::Replay(owner) => owner,
    };
    let occurrence = "o".repeat(512);
    owner
        .admit(occurrence.clone(), "topic", "payload")
        .await
        .expect("admission");
    owner
        .mark_indeterminate(occurrence.clone(), "lost local acknowledgement")
        .await
        .expect("original Indeterminate event");
    Scenario {
        _temp: temp,
        store,
        owner,
        occurrence,
    }
}

#[derive(Debug, Eq, PartialEq)]
enum Cell {
    Null,
    Integer(i64),
    Text(String),
    Blob(Vec<u8>),
}

#[derive(Debug, Eq, PartialEq)]
struct DatabaseSnapshot {
    leases: Vec<Vec<(String, Cell)>>,
    events: Vec<Vec<(String, Cell)>>,
    outbox: Vec<Vec<(String, Cell)>>,
}

async fn rows(store: &CognitiveStore, query: &'static str) -> Vec<Vec<(String, Cell)>> {
    sqlx::query(query)
        .fetch_all(&store.pool)
        .await
        .expect("complete ordered rows")
        .into_iter()
        .map(|row| {
            row.columns()
                .iter()
                .enumerate()
                .map(|(index, column)| {
                    let raw = row.try_get_raw(index).expect("raw cell");
                    let value = if raw.is_null() {
                        Cell::Null
                    } else {
                        match raw.type_info().name() {
                            "INTEGER" | "INT4" => {
                                Cell::Integer(row.try_get(index).expect("integer"))
                            }
                            "TEXT" => Cell::Text(row.try_get(index).expect("complete text")),
                            "BLOB" => Cell::Blob(row.try_get(index).expect("complete bytes")),
                            other => panic!("unexpected original journal type: {other}"),
                        }
                    };
                    (column.name().to_owned(), value)
                })
                .collect()
        })
        .collect()
}

async fn snapshot(store: &CognitiveStore) -> DatabaseSnapshot {
    DatabaseSnapshot {
        leases: rows(
            store,
            "SELECT * FROM cognitive_local_leases ORDER BY lease_id, lease_sequence",
        )
        .await,
        events: rows(
            store,
            "SELECT * FROM cognitive_local_events ORDER BY lease_id, event_sequence",
        )
        .await,
        outbox: rows(
            store,
            "SELECT * FROM cognitive_local_outbox ORDER BY lease_id, outbox_sequence",
        )
        .await,
    }
}

#[tokio::test]
async fn native_transaction_matches_the_complete_original_for_all_three_outcomes() {
    with_lease_test_unix_seconds(/*seconds*/ 100, async {
        for outcome in [
            LocalReconcileOutcome::Committed,
            LocalReconcileOutcome::Rejected,
            LocalReconcileOutcome::StillIndeterminate,
        ] {
            let actual = scenario().await;
            let original = scenario().await;
            let payload = "p".repeat(65_536);
            let expected = original
                .owner
                .frozen_original_reconcile_with_payload(
                    original.occurrence.clone(),
                    outcome,
                    payload.clone(),
                )
                .await
                .expect("complete original receipt");
            // This calls the actual product feature route and fixed native symbol.
            let observed = actual
                .owner
                .reconcile_with_payload(actual.occurrence.clone(), outcome, payload)
                .await
                .expect("actual HIA continuation receipt");
            assert_eq!(observed, expected);
            assert!(!observed.external_effect);
            assert_eq!(
                snapshot(&actual.store).await,
                snapshot(&original.store).await
            );
            assert_eq!(
                actual.owner.snapshot_counts().await.expect("counts"),
                original
                    .owner
                    .snapshot_counts()
                    .await
                    .expect("original counts")
            );
        }
    })
    .await;
}

#[tokio::test]
async fn still_indeterminate_replay_keeps_the_original_event_and_skips_the_insert_clock() {
    with_lease_test_unix_seconds(/*seconds*/ 100, async {
        let actual = scenario().await;
        let original = scenario().await;
        let outcome = LocalReconcileOutcome::StillIndeterminate;
        let first = actual
            .owner
            .reconcile_with_payload(
                actual.occurrence.clone(),
                outcome,
                "original observation".to_owned(),
            )
            .await
            .expect("first current observation");
        let expected = original
            .owner
            .frozen_original_reconcile_with_payload(
                original.occurrence.clone(),
                outcome,
                "original observation".to_owned(),
            )
            .await
            .expect("first reference observation");
        assert_eq!(first, expected);
        let before = snapshot(&actual.store).await;
        // An unbound lease's exact replay must not read either clock. If an
        // insert is attempted, this original clock value cannot fit SQLite i64.
        with_lease_test_unix_seconds(/*seconds*/ u64::MAX, async {
            let observed = actual
                .owner
                .reconcile_with_payload(
                    actual.occurrence.clone(),
                    outcome,
                    "original observation".to_owned(),
                )
                .await
                .expect("no clock on replay");
            let expected = original
                .owner
                .frozen_original_reconcile_with_payload(
                    original.occurrence.clone(),
                    outcome,
                    "original observation".to_owned(),
                )
                .await
                .expect("original replay");
            assert_eq!(observed, first);
            assert_eq!(observed, expected);
            let a = actual
                .owner
                .reconcile_with_payload(
                    actual.occurrence.clone(),
                    outcome,
                    "changed observation".to_owned(),
                )
                .await
                .expect_err("CAS before insertion clock");
            let b = original
                .owner
                .frozen_original_reconcile_with_payload(
                    original.occurrence.clone(),
                    outcome,
                    "changed observation".to_owned(),
                )
                .await
                .expect_err("original CAS");
            assert!(matches!(a, LocalLeaseOutboxError::CasConflict(_)));
            assert_eq!(format!("{a:?}"), format!("{b:?}"));
        })
        .await;
        assert_eq!(snapshot(&actual.store).await, before);
        assert_eq!(
            snapshot(&actual.store).await,
            snapshot(&original.store).await
        );
    })
    .await;
}

#[tokio::test]
async fn terminal_outcome_short_circuits_before_replay_or_new_write() {
    with_lease_test_unix_seconds(/*seconds*/ 100, async {
        let actual = scenario().await;
        let original = scenario().await;
        actual
            .owner
            .reconcile_with_payload(
                actual.occurrence.clone(),
                LocalReconcileOutcome::Committed,
                "terminal".to_owned(),
            )
            .await
            .expect("terminal");
        original
            .owner
            .frozen_original_reconcile_with_payload(
                original.occurrence.clone(),
                LocalReconcileOutcome::Committed,
                "terminal".to_owned(),
            )
            .await
            .expect("original terminal");
        let before = snapshot(&actual.store).await;
        with_lease_test_unix_seconds(/*seconds*/ u64::MAX, async {
            let a = actual
                .owner
                .reconcile_with_payload(
                    actual.occurrence.clone(),
                    LocalReconcileOutcome::StillIndeterminate,
                    "late observation".to_owned(),
                )
                .await
                .expect_err("late");
            let b = original
                .owner
                .frozen_original_reconcile_with_payload(
                    original.occurrence.clone(),
                    LocalReconcileOutcome::StillIndeterminate,
                    "late observation".to_owned(),
                )
                .await
                .expect_err("original late");
            assert!(matches!(a, LocalLeaseOutboxError::IllegalTransition(_)));
            assert_eq!(format!("{a:?}"), format!("{b:?}"));
        })
        .await;
        assert_eq!(
            actual
                .owner
                .status(actual.occurrence.clone())
                .await
                .expect("status"),
            LocalOutcomeState::Committed
        );
        assert_eq!(snapshot(&actual.store).await, before);
        assert_eq!(
            snapshot(&actual.store).await,
            snapshot(&original.store).await
        );
    })
    .await;
}

#[tokio::test]
async fn original_insert_failure_retains_its_store_error_and_rolls_back_the_same_transaction() {
    with_lease_test_unix_seconds(/*seconds*/ 100, async {
        let actual = scenario().await;
        let original = scenario().await;
        const FAIL: &str = "CREATE TRIGGER reject_reconcile BEFORE INSERT ON cognitive_local_events WHEN NEW.event_kind LIKE 'reconcile_%' BEGIN SELECT RAISE(FAIL, 'fixed reconciliation insertion failure'); END";
        for store in [&actual.store, &original.store] {
            sqlx::query(FAIL).execute(&store.pool).await.expect("same explicit insert failure");
        }
        let before = snapshot(&actual.store).await;
        let a = actual.owner.reconcile_with_payload(actual.occurrence.clone(),
            LocalReconcileOutcome::Rejected, "rejected".to_owned()).await.expect_err("insert fails");
        let b = original.owner.frozen_original_reconcile_with_payload(original.occurrence.clone(),
            LocalReconcileOutcome::Rejected, "rejected".to_owned()).await.expect_err("original insert fails");
        assert!(matches!(a, LocalLeaseOutboxError::Store(_)));
        assert!(a.to_string().contains("fixed reconciliation insertion failure"));
        assert!(b.to_string().contains("fixed reconciliation insertion failure"));
        assert_eq!(format!("{a:?}"), format!("{b:?}"));
        assert_eq!(snapshot(&actual.store).await, before);
        assert_eq!(snapshot(&actual.store).await, snapshot(&original.store).await);
    }).await;
}

#[path = "local_reconcile_settlement_tests.rs"]
mod settlement_tests;
