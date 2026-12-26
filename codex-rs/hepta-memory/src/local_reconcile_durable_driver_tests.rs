//! Actual HIA -> shared original services -> one native SQLite session.
//! Each reference/actual side owns a different fresh database. The original
//! SQLx fixture pool is retired before any native writer opens the actual DB.
//! These are unexecuted test sources, not production authority or worker proof.
use super::*;
use crate::CognitiveStore;
use crate::LocalLeaseAcquire;
use crate::cognitive_test_support::agent_id;
use crate::cognitive_test_support::layout;
use crate::cognitive_test_support::with_lease_test_unix_seconds;
use crate::local_sqlite_durable_profile::native_tests as actual;
use pretty_assertions::assert_eq;
use sqlx::Column as _;
use sqlx::Connection as _;
use sqlx::Row as _;
use sqlx::TypeInfo as _;
use sqlx::ValueRef as _;
use sqlx::sqlite::SqliteConnectOptions;
use sqlx::sqlite::SqliteConnection;
use std::path::Path;
use std::path::PathBuf;
use tempfile::TempDir;

struct Scenario {
    directory: TempDir,
    store: CognitiveStore,
    owner: LocalLeaseOutbox,
    occurrence: String,
    path: PathBuf,
}

async fn scenario(bound: bool) -> Scenario {
    let directory = TempDir::new().expect("independent database only");
    let identity = agent_id(/*suffix*/ 219);
    let store = CognitiveStore::open(&layout(&directory, &identity))
        .await
        .expect("original store");
    let acquired = if bound {
        store
            .acquire_local_lease_bound(
                "l".repeat(512),
                /*authority*/ 1,
                /*owner*/ 1,
                /*generation*/ 1,
                "f".repeat(256),
                /*expiry*/ 200,
            )
            .await
    } else {
        store
            .acquire_local_lease("l".repeat(512), /*generation*/ 1, "f".repeat(256))
            .await
    }
    .expect("original lease acquisition");
    let owner = match acquired {
        LocalLeaseAcquire::Acquired(owner) | LocalLeaseAcquire::Replay(owner) => owner,
    };
    let occurrence = "o".repeat(512);
    owner
        .admit(occurrence.clone(), "topic", "payload")
        .await
        .expect("original admission/outbox");
    owner
        .mark_indeterminate(occurrence.clone(), "lost local acknowledgement")
        .await
        .expect("original uncertain event");
    let path = store
        .path()
        .canonicalize()
        .expect("same concrete fixture path");
    Scenario {
        directory,
        store,
        owner,
        occurrence,
        path,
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

async fn read_rows(
    connection: &mut SqliteConnection,
    query: &'static str,
) -> Vec<Vec<(String, Cell)>> {
    sqlx::query(query)
        .fetch_all(connection)
        .await
        .expect("complete read-only rows")
        .into_iter()
        .map(|row| {
            row.columns()
                .iter()
                .enumerate()
                .map(|(index, column)| {
                    let raw = row.try_get_raw(index).expect("raw column");
                    let value = if raw.is_null() {
                        Cell::Null
                    } else {
                        match raw.type_info().name() {
                            "INTEGER" | "INT4" => {
                                Cell::Integer(row.try_get(index).expect("i64 column"))
                            }
                            "TEXT" => Cell::Text(row.try_get(index).expect("complete text column")),
                            "BLOB" => Cell::Blob(row.try_get(index).expect("complete blob column")),
                            other => panic!("unexpected original journal storage class {other}"),
                        }
                    };
                    (column.name().to_owned(), value)
                })
                .collect()
        })
        .collect()
}

#[expect(
    clippy::disallowed_methods,
    reason = "The test independently snapshots existing journal tables through read-only SQLx as the original reference."
)]
async fn snapshot(path: &Path) -> DatabaseSnapshot {
    let options = SqliteConnectOptions::new()
        .filename(path)
        .create_if_missing(false)
        .read_only(true);
    let mut connection = SqliteConnection::connect_with(&options)
        .await
        .expect("read-only existing fixture");
    let value = DatabaseSnapshot {
        leases: read_rows(
            &mut connection,
            "SELECT * FROM cognitive_local_leases ORDER BY lease_id, lease_sequence",
        )
        .await,
        events: read_rows(
            &mut connection,
            "SELECT * FROM cognitive_local_events ORDER BY lease_id, event_sequence",
        )
        .await,
        outbox: read_rows(
            &mut connection,
            "SELECT * FROM cognitive_local_outbox ORDER BY lease_id, outbox_sequence",
        )
        .await,
    };
    connection
        .close()
        .await
        .expect("read-only connection close");
    value
}

fn run(
    value: &Scenario,
    session: &mut DurableSession,
    outcome: LocalReconcileOutcome,
    payload: String,
) -> AttemptResult {
    run_reconcile_attempt(
        &value.owner,
        session,
        value.occurrence.clone(),
        outcome,
        payload,
        NonZeroU64::new(/*n*/ 41).unwrap(),
        UnlockNotify::Disabled,
    )
    .expect("attach same fixture owner")
}

fn assert_known_cleanup(value: &AttemptResult) {
    match &value.cleanup {
        CleanupRecord::NotNeeded => {}
        CleanupRecord::Rollback {
            effect: Ok(effect), ..
        } => {
            let result = effect.result.as_ref().expect("real rollback result");
            assert_eq!(
                (
                    effect.returned,
                    result.bridge_status,
                    result.semantic_code,
                    result.request_event,
                    result.acknowledgement_event,
                    result.sqlite_rc
                ),
                (0, 0, 0, 21, 22, 0)
            );
            assert!(effect.errors.is_ok());
        }
        _ => panic!("known fixture failure did not reach an observed rollback boundary"),
    }
    let state = value
        .final_resource
        .as_ref()
        .expect("actual final resource");
    assert_eq!(
        (
            state.state[5],
            state.state[7],
            state.state[10],
            state.state[14]
        ),
        (2, 0, 0, 0)
    );
}

#[tokio::test]
async fn concrete_driver_matches_original_full_transaction_for_all_outcomes_and_reopens() {
    with_lease_test_unix_seconds(/*seconds*/ 100, async {
        let library = actual::library();
        for outcome in [
            LocalReconcileOutcome::Committed,
            LocalReconcileOutcome::Rejected,
            LocalReconcileOutcome::StillIndeterminate,
        ] {
            let native = scenario(/*bound*/ false).await;
            let reference = scenario(/*bound*/ false).await;
            native.store.pool.close().await;
            let mut session = actual::open(&library, &native.path);
            let expected = reference
                .owner
                .frozen_original_reconcile_with_payload(
                    reference.occurrence.clone(),
                    outcome,
                    "p".repeat(65_536),
                )
                .await
                .expect("original full transaction");
            let result = run(&native, &mut session, outcome, "p".repeat(65_536));
            assert_known_cleanup(&result);
            assert_eq!(
                result.actions.iter().map(|a| a.action).collect::<Vec<_>>(),
                [1, 2, 3, 4, 5, 7, 8, 9, 10, 11, 13, 14, 15, 16, 17, 18, 20]
            );
            let observed = result.business.expect("actual concrete native transaction");
            assert_eq!(observed, expected);
            assert!(!observed.external_effect);
            let committed = result.commit.as_ref().expect("actual one COMMIT");
            assert_eq!(
                committed.disposition,
                codex_utils_hia_native::sqlite_error_capture::durable::CommitDisposition::Committed
            );
            assert_eq!(committed.last_insert_observation.unwrap().changes, 1);
            actual::close(&mut session);
            session.destroy().expect("fully closed actual writer");
            reference.store.pool.close().await;
            let expected_database = snapshot(&reference.path).await;
            assert_eq!(snapshot(&native.path).await, expected_database);
            // Drop the old original owner/store before original product reopen.
            // This is real restart verification after the native writer closes.
            drop(native.owner);
            drop(native.store);
            let reopened =
                CognitiveStore::open(&layout(&native.directory, &agent_id(/*suffix*/ 219)))
                    .await
                    .expect("original reopen verifies native-written chain");
            reopened.pool.close().await;
            assert_eq!(snapshot(&native.path).await, expected_database);
        }
        library
            .verify_artifacts()
            .expect("qualified inputs unchanged");
    })
    .await;
}

#[tokio::test]
async fn concrete_replay_and_payload_cas_skip_insert_and_the_insert_clock() {
    with_lease_test_unix_seconds(/*seconds*/ 100, async {
        let native = scenario(/*bound*/ false).await;
        let reference = scenario(/*bound*/ false).await;
        native.store.pool.close().await;
        let library = actual::library();
        let mut session = actual::open(&library, &native.path);
        let outcome = LocalReconcileOutcome::StillIndeterminate;
        let expected = reference
            .owner
            .frozen_original_reconcile_with_payload(
                reference.occurrence.clone(),
                outcome,
                "observation".into(),
            )
            .await
            .unwrap();
        let first = run(&native, &mut session, outcome, "observation".into());
        assert_eq!(first.business.unwrap(), expected);
        let before = snapshot(&native.path).await;
        with_lease_test_unix_seconds(/*seconds*/ u64::MAX, async {
            let expected = reference
                .owner
                .frozen_original_reconcile_with_payload(
                    reference.occurrence.clone(),
                    outcome,
                    "observation".into(),
                )
                .await
                .unwrap();
            let replay = run(&native, &mut session, outcome, "observation".into());
            assert_known_cleanup(&replay);
            assert!(
                !replay
                    .actions
                    .iter()
                    .any(|a| matches!(a.action, 6 | 14..=18))
            );
            assert!(replay.actions.iter().any(|a| a.action == 19));
            assert_eq!(replay.business.unwrap(), expected);
            let expected = reference
                .owner
                .frozen_original_reconcile_with_payload(
                    reference.occurrence.clone(),
                    outcome,
                    "changed".into(),
                )
                .await
                .unwrap_err();
            let rejected = run(&native, &mut session, outcome, "changed".into());
            assert_known_cleanup(&rejected);
            assert!(!rejected.actions.iter().any(|a| a.action >= 14));
            let observed = rejected.business.unwrap_err();
            assert!(matches!(observed, LocalLeaseOutboxError::CasConflict(_)));
            assert_eq!(format!("{observed:?}"), format!("{expected:?}"));
        })
        .await;
        actual::close(&mut session);
        session.destroy().unwrap();
        reference.store.pool.close().await;
        assert_eq!(snapshot(&native.path).await, before);
        assert_eq!(
            snapshot(&native.path).await,
            snapshot(&reference.path).await
        );
        library.verify_artifacts().unwrap();
    })
    .await;
}

#[tokio::test]
async fn concrete_terminal_state_precedes_replay_and_new_material() {
    with_lease_test_unix_seconds(/*seconds*/ 100, async {
        let native = scenario(/*bound*/ false).await;
        let reference = scenario(/*bound*/ false).await;
        native.store.pool.close().await;
        let library = actual::library();
        let mut session = actual::open(&library, &native.path);
        let expected = reference
            .owner
            .frozen_original_reconcile_with_payload(
                reference.occurrence.clone(),
                LocalReconcileOutcome::Committed,
                "terminal".into(),
            )
            .await
            .unwrap();
        assert_eq!(
            run(
                &native,
                &mut session,
                LocalReconcileOutcome::Committed,
                "terminal".into()
            )
            .business
            .unwrap(),
            expected
        );
        let before = snapshot(&native.path).await;
        with_lease_test_unix_seconds(/*seconds*/ u64::MAX, async {
            let expected = reference
                .owner
                .frozen_original_reconcile_with_payload(
                    reference.occurrence.clone(),
                    LocalReconcileOutcome::StillIndeterminate,
                    "late".into(),
                )
                .await
                .unwrap_err();
            let result = run(
                &native,
                &mut session,
                LocalReconcileOutcome::StillIndeterminate,
                "late".into(),
            );
            assert_known_cleanup(&result);
            assert!(!result.actions.iter().any(|a| a.action >= 11));
            let observed = result.business.unwrap_err();
            assert!(matches!(
                observed,
                LocalLeaseOutboxError::IllegalTransition(_)
            ));
            assert_eq!(format!("{observed:?}"), format!("{expected:?}"));
        })
        .await;
        actual::close(&mut session);
        session.destroy().unwrap();
        reference.store.pool.close().await;
        assert_eq!(snapshot(&native.path).await, before);
        assert_eq!(
            snapshot(&native.path).await,
            snapshot(&reference.path).await
        );
        library.verify_artifacts().unwrap();
    })
    .await;
}

#[tokio::test]
async fn concrete_insert_failure_preserves_original_store_error_and_real_rollback() {
    with_lease_test_unix_seconds(/*seconds*/ 100, async {
        let native = scenario(/*bound*/ false).await;
        let reference = scenario(/*bound*/ false).await;
        const REJECT: &str = "CREATE TRIGGER qualification_reject BEFORE INSERT ON cognitive_local_events WHEN NEW.event_kind LIKE 'reconcile_%' BEGIN SELECT RAISE(FAIL, 'fixed reconciliation insertion failure'); END";
        for value in [&native, &reference] {
            sqlx::query(REJECT).execute(&value.store.pool).await.expect("explicit fresh trigger");
        }
        let before = snapshot(&native.path).await;
        native.store.pool.close().await;
        let library = actual::library();
        let mut session = actual::open(&library, &native.path);
        let expected = reference.owner.frozen_original_reconcile_with_payload(reference.occurrence.clone(),
            LocalReconcileOutcome::Rejected, "rejected".into()).await.unwrap_err();
        let result = run(&native, &mut session, LocalReconcileOutcome::Rejected, "rejected".into());
        assert_known_cleanup(&result);
        assert!(!result.actions.iter().any(|a| matches!(a.action, 18 | 19 | 20)));
        let observed = result.business.unwrap_err();
        assert!(matches!(observed, LocalLeaseOutboxError::Store(_)));
        assert_eq!(format!("{observed:?}"), format!("{expected:?}"));
        actual::close(&mut session);
        session.destroy().unwrap();
        reference.store.pool.close().await;
        assert_eq!(snapshot(&native.path).await, before);
        assert_eq!(snapshot(&native.path).await, snapshot(&reference.path).await);
        library.verify_artifacts().unwrap();
    }).await;
}

#[tokio::test]
async fn concrete_bound_expiry_uses_original_clock_before_admission_queries() {
    with_lease_test_unix_seconds(/*seconds*/ 100, async {
        let native = scenario(/*bound*/ true).await;
        let reference = scenario(/*bound*/ true).await;
        native.store.pool.close().await;
        let library = actual::library();
        let mut session = actual::open(&library, &native.path);
        let before = snapshot(&native.path).await;
        with_lease_test_unix_seconds(/*seconds*/ 201, async {
            let expected = reference
                .owner
                .frozen_original_reconcile_with_payload(
                    reference.occurrence.clone(),
                    LocalReconcileOutcome::Committed,
                    "expired".into(),
                )
                .await
                .unwrap_err();
            let result = run(
                &native,
                &mut session,
                LocalReconcileOutcome::Committed,
                "expired".into(),
            );
            assert_known_cleanup(&result);
            assert_eq!(
                result.actions.iter().map(|a| a.action).collect::<Vec<_>>(),
                [1, 2, 3, 4, 5, 6, 0]
            );
            let observed = result.business.unwrap_err();
            assert_eq!(format!("{observed:?}"), format!("{expected:?}"));
        })
        .await;
        actual::close(&mut session);
        session.destroy().unwrap();
        reference.store.pool.close().await;
        assert_eq!(snapshot(&native.path).await, before);
        assert_eq!(
            snapshot(&native.path).await,
            snapshot(&reference.path).await
        );
        library.verify_artifacts().unwrap();
    })
    .await;
}

#[tokio::test]
async fn concrete_successor_uses_terminal_predecessor_sql_and_full_old_pair_identity() {
    with_lease_test_unix_seconds(/*seconds*/ 100, async {
        let mut native = scenario(/*bound*/ false).await;
        let mut reference = scenario(/*bound*/ false).await;
        for value in [&mut native, &mut reference] {
            assert!(
                value.owner.release().await.is_err(),
                "current writer must not strand an unresolved intent"
            );
            // Legacy/imported history in this fresh fixture is not permission
            // to weaken the current release guard. The original append helper
            // preserves full hash identity; acquisition then uses exact-head CAS.
            let mut transaction = value
                .store
                .pool
                .begin_with("BEGIN IMMEDIATE")
                .await
                .unwrap();
            let (previous, _) = crate::local_lease_outbox::load_lease_chain(
                &mut transaction,
                &value.owner.lease_id,
                &value.owner.owner_agent_id,
            )
            .await
            .unwrap();
            let previous = previous.unwrap();
            let terminal = crate::local_lease_outbox::append_lease(
                &mut transaction,
                &value.owner.lease_id,
                &value.owner.owner_agent_id,
                /*generation*/ 1,
                &value.owner.fencing_token,
                LocalLeaseState::Released,
                Some(&previous),
                /*binding*/ None,
            )
            .await
            .unwrap();
            transaction.commit().await.unwrap();
            value.owner = match value
                .store
                .acquire_local_lease_after_head(
                    "l".repeat(512),
                    terminal,
                    /*generation*/ 2,
                    "successor-fence",
                )
                .await
                .expect("original exact-head CAS acquisition")
            {
                LocalLeaseAcquire::Acquired(owner) | LocalLeaseAcquire::Replay(owner) => owner,
            };
        }
        native.store.pool.close().await;
        let library = actual::library();
        let mut session = actual::open(&library, &native.path);
        let expected = reference
            .owner
            .frozen_original_reconcile_with_payload(
                reference.occurrence.clone(),
                LocalReconcileOutcome::Rejected,
                "successor observation".into(),
            )
            .await
            .unwrap();
        let result = run(
            &native,
            &mut session,
            LocalReconcileOutcome::Rejected,
            "successor observation".into(),
        );
        assert_known_cleanup(&result);
        assert!(
            result
                .actions
                .iter()
                .any(|a| (a.action, a.sql_id) == (12, 6))
        );
        assert_eq!(result.business.unwrap(), expected);
        actual::close(&mut session);
        session.destroy().unwrap();
        reference.store.pool.close().await;
        assert_eq!(
            snapshot(&native.path).await,
            snapshot(&reference.path).await
        );
        library.verify_artifacts().unwrap();
    })
    .await;
}

#[tokio::test]
async fn concrete_ignore_insert_keeps_original_receipt_without_new_affected_rows_rule() {
    with_lease_test_unix_seconds(/*seconds*/ 100, async {
        let native = scenario(/*bound*/ false).await;
        let reference = scenario(/*bound*/ false).await;
        const IGNORE: &str = "CREATE TRIGGER qualification_ignore BEFORE INSERT ON cognitive_local_events WHEN NEW.event_kind LIKE 'reconcile_%' BEGIN SELECT RAISE(IGNORE); END";
        for value in [&native, &reference] {
            sqlx::query(IGNORE).execute(&value.store.pool).await.expect("explicit fresh IGNORE trigger");
        }
        let before = snapshot(&native.path).await;
        native.store.pool.close().await;
        let library = actual::library();
        let mut session = actual::open(&library, &native.path);
        let expected = reference.owner.frozen_original_reconcile_with_payload(reference.occurrence.clone(),
            LocalReconcileOutcome::Committed, "ignored".into()).await.unwrap();
        let result = run(&native, &mut session, LocalReconcileOutcome::Committed, "ignored".into());
        assert_known_cleanup(&result);
        let observation = result.commit.as_ref().unwrap().last_insert_observation.unwrap();
        assert_eq!((observation.status, observation.changes), (1, 0));
        assert_eq!(result.business.unwrap(), expected);
        actual::close(&mut session);
        session.destroy().unwrap();
        reference.store.pool.close().await;
        assert_eq!(snapshot(&native.path).await, before);
        assert_eq!(snapshot(&native.path).await, snapshot(&reference.path).await);
        // A successful COMMIT can coexist with no inserted row. This is not
        // permission to resolve any prior UNKNOWN by negative readback.
        library.verify_artifacts().unwrap();
    }).await;
}

#[tokio::test]
async fn actual_automatic_rollback_keeps_primary_error_and_native_unknown_isolation() {
    with_lease_test_unix_seconds(/*seconds*/ 100, async {
        let native = scenario(/*bound*/ false).await;
        let reference = scenario(/*bound*/ false).await;
        const ROLLBACK: &str = "CREATE TRIGGER qualification_rollback BEFORE INSERT ON cognitive_local_events WHEN NEW.event_kind LIKE 'reconcile_%' BEGIN SELECT RAISE(ROLLBACK, 'fixed native automatic rollback'); END";
        for value in [&native, &reference] {
            sqlx::query(ROLLBACK).execute(&value.store.pool).await.expect("explicit fresh rollback trigger");
        }
        let before = snapshot(&native.path).await;
        native.store.pool.close().await;
        let library = actual::library();
        let mut session = actual::open(&library, &native.path);
        let expected = reference.owner.frozen_original_reconcile_with_payload(reference.occurrence.clone(),
            LocalReconcileOutcome::Rejected, "rollback".into()).await.unwrap_err();
        let result = run(&native, &mut session, LocalReconcileOutcome::Rejected, "rollback".into());
        assert!(matches!(result.cleanup, CleanupRecord::Deferred { .. }));
        let state = result.final_resource.as_ref().unwrap();
        assert_eq!((state.state[5], state.state[7]), (4, 5));
        assert!(!result.actions.iter().any(|a| matches!(a.action, 18 | 19 | 20)));
        let observed = result.business.unwrap_err();
        assert_eq!(format!("{observed:?}"), format!("{expected:?}"));
        // Explicit fixture owner cleanup only, after the original call returned.
        // No rollback/reopen/replay attempt is hidden in the driver.
        let expected_state = session.expected(&session.snapshot().unwrap());
        let disposed = session.dispose_quarantine(&expected_state).unwrap();
        let state = disposed.result.as_ref().unwrap();
        assert_eq!((state.connection_slot_live, state.statement_slot_live, state.physical_slots_known), (0, 0, 1));
        assert_eq!(state.state[7], 5);
        assert!(session.destroy().is_err(), "physical cleanup does not resolve business UNKNOWN");
        reference.store.pool.close().await;
        assert_eq!(snapshot(&native.path).await, before);
        assert_eq!(snapshot(&native.path).await, snapshot(&reference.path).await);
        library.verify_artifacts().unwrap();
        // The safe parent pins the namespace when unknown state prevents
        // destroy; no raw SQLite handle remains after successful disposal.
    }).await;
}

#[tokio::test]
async fn concrete_input_error_precedes_begin_and_database_mutation() {
    with_lease_test_unix_seconds(/*seconds*/ 100, async {
        let native = scenario(/*bound*/ false).await;
        let reference = scenario(/*bound*/ false).await;
        native.store.pool.close().await;
        let library = actual::library();
        let mut session = actual::open(&library, &native.path);
        let before = snapshot(&native.path).await;
        let expected = reference
            .owner
            .frozen_original_reconcile_with_payload(
                "bad\0occurrence".into(),
                LocalReconcileOutcome::Committed,
                "bad\0payload".into(),
            )
            .await
            .unwrap_err();
        let result = run_reconcile_attempt(
            &native.owner,
            &mut session,
            "bad\0occurrence".into(),
            LocalReconcileOutcome::Committed,
            "bad\0payload".into(),
            NonZeroU64::new(/*n*/ 41).unwrap(),
            UnlockNotify::Disabled,
        )
        .unwrap();
        assert_known_cleanup(&result);
        assert_eq!(
            result.actions.iter().map(|a| a.action).collect::<Vec<_>>(),
            [1, 0]
        );
        assert!(result.begin.is_none() && result.queries.is_empty() && result.commit.is_none());
        let observed = result.business.unwrap_err();
        assert_eq!(format!("{observed:?}"), format!("{expected:?}"));
        actual::close(&mut session);
        session.destroy().unwrap();
        reference.store.pool.close().await;
        assert_eq!(snapshot(&native.path).await, before);
        assert_eq!(
            snapshot(&native.path).await,
            snapshot(&reference.path).await
        );
        library.verify_artifacts().unwrap();
    })
    .await;
}

#[tokio::test]
async fn actual_deferred_constraint_commit_failure_preserves_original_error_and_active_rollback() {
    with_lease_test_unix_seconds(/*seconds*/ 100, async {
        let native = scenario(/*bound*/ false).await;
        let reference = scenario(/*bound*/ false).await;
        const DEFERRED: &str = "CREATE TABLE qualification_parent (id INTEGER PRIMARY KEY); CREATE TABLE qualification_child (id INTEGER REFERENCES qualification_parent(id) DEFERRABLE INITIALLY DEFERRED); CREATE TRIGGER qualification_deferred AFTER INSERT ON cognitive_local_events WHEN NEW.event_kind LIKE 'reconcile_%' BEGIN INSERT INTO qualification_child (id) VALUES (1); END;";
        for value in [&native, &reference] {
            sqlx::raw_sql(DEFERRED).execute(&value.store.pool).await.expect("fresh deferred FK fixture");
        }
        let before = snapshot(&native.path).await;
        native.store.pool.close().await;
        let library = actual::library();
        let mut session = actual::open(&library, &native.path);
        let expected = reference.owner.frozen_original_reconcile_with_payload(reference.occurrence.clone(),
            LocalReconcileOutcome::Rejected, "deferred commit".into()).await.unwrap_err();
        let result = run(&native, &mut session, LocalReconcileOutcome::Rejected, "deferred commit".into());
        assert_known_cleanup(&result);
        assert!(result.actions.iter().any(|a| a.action == 18));
        assert!(!result.actions.iter().any(|a| a.action == 20));
        let committed = result.commit.as_ref().expect("real failed COMMIT");
        assert_eq!(committed.disposition, codex_utils_hia_native::sqlite_error_capture::durable::CommitDisposition::FailedStillActive);
        assert_eq!(committed.effect.result.as_ref().unwrap().acknowledgement_event, 19);
        let observed = result.business.unwrap_err();
        assert_eq!(format!("{observed:?}"), format!("{expected:?}"));
        actual::close(&mut session);
        session.destroy().unwrap();
        reference.store.pool.close().await;
        assert_eq!(snapshot(&native.path).await, before);
        assert_eq!(snapshot(&native.path).await, snapshot(&reference.path).await);
        library.verify_artifacts().unwrap();
    }).await;
}
