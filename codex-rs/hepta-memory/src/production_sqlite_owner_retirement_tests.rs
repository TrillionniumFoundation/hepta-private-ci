//! Actual SQLx retirement cases; none substitutes a fake close result.
//! The optimized-close fixtures deliberately enable a nondefault test option
//! so the original safe progress handler can exercise real errors and waits.

use super::*;
use crate::cognitive_test_support::agent_id;
use crate::cognitive_test_support::layout;
use crate::production_writer::ProductionWriterError;
use futures::channel::oneshot;
use pretty_assertions::assert_eq;
use sqlx::Sqlite;
use sqlx::pool::PoolConnection;
use sqlx::sqlite::SqlitePoolOptions;
use std::error::Error;
use std::sync::mpsc::SyncSender;

struct Fixture {
    _directory: tempfile::TempDir,
    store: CognitiveStore,
    guard: Option<Arc<DurableWriterLock>>,
}

impl Fixture {
    async fn new() -> Self {
        let directory = tempfile::tempdir().expect("fresh retirement database");
        let identity = agent_id(/*suffix*/ 229);
        let store = CognitiveStore::open(&layout(&directory, &identity))
            .await
            .expect("original Cognitive schema and pool");
        let guard = DurableWriterLock::acquire(&store, "retirement-lease")
            .expect("original database and lease lock");
        let fixture = Self {
            _directory: directory,
            store,
            guard: Some(guard),
        };
        for mut connection in fixture.capture_setup_slots().await {
            connection.return_to_pool().await;
        }
        fixture
    }

    async fn capture_setup_slots(&self) -> Vec<PoolConnection<Sqlite>> {
        let mut connections = Vec::new();
        for _ in 0..5 {
            connections.push(
                self.store
                    .pool
                    .acquire()
                    .await
                    .expect("explicit fixture prewarm"),
            );
        }
        connections
    }

    #[expect(
        clippy::disallowed_methods,
        reason = "The controlled close fixture rebuilds the original five-slot SQLx pool with optimize_on_close while retaining the same database guard."
    )]
    async fn enable_test_optimize_on_close(&mut self) {
        let options = self
            .store
            .pool
            .connect_options()
            .as_ref()
            .clone()
            .optimize_on_close(/*enabled*/ true, /*analysis_limit*/ None);
        // This is fixture construction, not retirement or a production pool
        // replacement. The same actual database guard remains held throughout.
        self.store.pool.close().await;
        self.store.pool = SqlitePoolOptions::new()
            .max_connections(/*max*/ 5)
            .connect_with(options)
            .await
            .expect("test-only optimized close pool");
    }

    async fn block_actual_close(&mut self) -> CloseBarrier {
        self.enable_test_optimize_on_close().await;
        let mut connections = self.capture_setup_slots().await;
        let (entered, entered_receiver) = oneshot::channel();
        let (release, release_receiver) = std::sync::mpsc::sync_channel(/*bound*/ 1);
        let (left, left_receiver) = oneshot::channel();
        let mut barrier = Some((entered, release_receiver, left));
        {
            let mut handle = connections[0]
                .lock_handle()
                .await
                .expect("actual worker handle");
            handle.set_progress_handler(/*num_ops*/ 1, move || {
                if let Some((entered, release, left)) = barrier.take() {
                    let _ = entered.send(());
                    // No unbounded callback wait, even if a test assertion or
                    // caller cancellation drops the corresponding release.
                    let proceed = release
                        .recv_timeout(Duration::from_secs(/*secs*/ 5))
                        .is_ok();
                    let _ = left.send(());
                    proceed
                } else {
                    true
                }
            });
        }
        for mut connection in connections {
            connection.return_to_pool().await;
        }
        CloseBarrier {
            entered: entered_receiver,
            release,
            left: left_receiver,
        }
    }

    fn assert_writer_busy(&self) {
        assert!(matches!(
            DurableWriterLock::acquire(&self.store, "another-retirement-lease"),
            Err(ProductionWriterError::WriterBusy)
        ));
    }

    fn assert_writer_released(&self) {
        drop(
            DurableWriterLock::acquire(&self.store, "another-retirement-lease")
                .expect("all original closes returned before actual guard release"),
        );
    }
}

struct CloseBarrier {
    entered: oneshot::Receiver<()>,
    release: SyncSender<()>,
    left: oneshot::Receiver<()>,
}

#[tokio::test]
async fn actual_full_capacity_preserves_all_close_results_before_handoff() {
    let mut fixture = Fixture::new().await;
    let retiring = RetiredDatabase::retire(&fixture.store, fixture.guard.take().unwrap());
    let observer = retiring.observer();
    let retired = retiring.await.expect("five actual close acknowledgements");
    observer.inspect(|progress| {
        assert_eq!(
            (
                progress.stage,
                progress.outcome,
                progress.scope_verified,
                progress.capacity,
                progress.captured,
                progress.pool_close_started,
                progress.pool_close_returned,
                progress.guard_retained
            ),
            (
                RetirementStage::Ready,
                RetirementOutcome::Ready,
                true,
                5,
                5,
                true,
                true,
                false
            )
        );
        assert_eq!(
            progress
                .closes
                .iter()
                .map(|close| (close.index, close.result.is_ok()))
                .collect::<Vec<_>>(),
            vec![(0, true), (1, true), (2, true), (3, true), (4, true)]
        );
    });
    fixture.assert_writer_busy();
    assert!(fixture.store.pool.try_acquire().is_none());
    assert!(matches!(
        fixture.store.pool.acquire().await,
        Err(sqlx::Error::PoolClosed)
    ));
    drop(retired);
    fixture.assert_writer_released();
}

#[tokio::test]
async fn actual_partial_capacity_refuses_without_opening_a_replacement() {
    let mut fixture = Fixture::new().await;
    let borrowed = fixture.store.pool.acquire().await.unwrap();
    let budget = RetirementBudget {
        maximum_wait: Duration::from_secs(/*secs*/ 5),
        maximum_capture_polls: 5,
    };
    let retiring =
        RetiredDatabase::retire_with_budget(&fixture.store, fixture.guard.take().unwrap(), budget);
    let observer = retiring.observer();
    let error = retiring
        .await
        .err()
        .expect("partial capture cannot authorize handoff");
    assert_eq!(error.reason, Refusal::CaptureBudgetExhausted);
    observer.inspect(|progress| {
        assert_eq!(
            (
                progress.stage,
                progress.outcome,
                progress.capture_polls,
                progress.captured,
                progress.closes.len(),
                progress.pool_close_started,
                progress.pool_close_returned,
                progress.guard_retained
            ),
            (
                RetirementStage::Capturing,
                RetirementOutcome::Refused(Refusal::CaptureBudgetExhausted),
                5,
                4,
                0,
                false,
                false,
                true
            )
        );
    });
    assert!(!fixture.store.pool.is_closed());
    drop(borrowed);
    fixture.store.pool.close().await;
    fixture.assert_writer_busy();
}

#[tokio::test]
async fn actual_never_polled_retirement_keeps_original_guard() {
    let mut fixture = Fixture::new().await;
    let retiring = RetiredDatabase::retire(&fixture.store, fixture.guard.take().unwrap());
    let observer = retiring.observer();
    drop(retiring);
    observer.inspect(|progress| {
        assert_eq!(
            (
                progress.stage,
                progress.outcome,
                progress.scope_verified,
                progress.capture_polls,
                progress.captured,
                progress.closes.len(),
                progress.pool_close_started,
                progress.guard_retained
            ),
            (
                RetirementStage::Created,
                RetirementOutcome::Cancelled,
                false,
                0,
                0,
                0,
                false,
                true
            )
        );
    });
    assert!(!fixture.store.pool.is_closed());
    fixture.store.pool.close().await;
    fixture.assert_writer_busy();
}

#[tokio::test]
async fn actual_cancelled_partial_capture_keeps_guard_across_connection_drops() {
    let mut fixture = Fixture::new().await;
    let borrowed = fixture.store.pool.acquire().await.unwrap();
    let mut retiring = Box::pin(RetiredDatabase::retire(
        &fixture.store,
        fixture.guard.take().unwrap(),
    ));
    let observer = retiring.observer();
    assert!(futures::poll!(retiring.as_mut()).is_pending());
    drop(retiring);
    observer.inspect(|progress| {
        assert_eq!(
            (
                progress.stage,
                progress.outcome,
                progress.captured,
                progress.closes.len(),
                progress.pool_close_started,
                progress.guard_retained
            ),
            (
                RetirementStage::Capturing,
                RetirementOutcome::Cancelled,
                4,
                0,
                false,
                true
            )
        );
    });
    // Captured PoolConnections also use their original Drop path. Its eventual
    // completion is not a substitute for any missing explicit close result.
    drop(borrowed);
    fixture.store.pool.close().await;
    fixture.assert_writer_busy();
}

#[tokio::test]
async fn actual_concurrent_pool_close_cannot_turn_partial_capture_into_handoff() {
    let mut fixture = Fixture::new().await;
    let borrowed = fixture.store.pool.acquire().await.unwrap();
    let mut retiring = Box::pin(RetiredDatabase::retire(
        &fixture.store,
        fixture.guard.take().unwrap(),
    ));
    let observer = retiring.observer();
    assert!(futures::poll!(retiring.as_mut()).is_pending());
    let externally_closed = fixture.store.pool.close();
    drop(borrowed);
    let error = retiring
        .await
        .err()
        .expect("external close is not a successful capture");
    assert_eq!(error.reason, Refusal::PoolAlreadyClosing);
    externally_closed.await;
    observer.inspect(|progress| {
        assert_eq!(
            (
                progress.outcome,
                progress.captured,
                progress.closes.len(),
                progress.pool_close_started,
                progress.pool_close_returned,
                progress.guard_retained
            ),
            (
                RetirementOutcome::Refused(Refusal::PoolAlreadyClosing),
                4,
                0,
                false,
                false,
                true
            )
        );
    });
    fixture.assert_writer_busy();
}

#[tokio::test]
async fn actual_close_failure_preserves_original_sqlx_error_and_refuses_handoff() {
    let mut fixture = Fixture::new().await;
    fixture.enable_test_optimize_on_close().await;
    let mut connections = fixture.capture_setup_slots().await;
    {
        let mut handle = connections[0]
            .lock_handle()
            .await
            .expect("original safe handle access");
        handle.set_progress_handler(/*num_ops*/ 1, || false);
    }
    for mut connection in connections {
        connection.return_to_pool().await;
    }
    let error = RetiredDatabase::retire(&fixture.store, fixture.guard.take().unwrap())
        .await
        .err()
        .expect("real PRAGMA optimize interrupt must refuse handoff");
    assert_eq!(error.reason, Refusal::CloseFailed);
    error.observer.inspect(|progress| {
        assert_eq!(
            (
                progress.outcome,
                progress.captured,
                progress.closes.len(),
                progress.pool_close_started,
                progress.pool_close_returned,
                progress.guard_retained
            ),
            (
                RetirementOutcome::Refused(Refusal::CloseFailed),
                5,
                5,
                true,
                true,
                true
            )
        );
        assert_eq!(
            progress
                .closes
                .iter()
                .filter(|close| close.result.is_ok())
                .count(),
            4
        );
        let failed = progress
            .closes
            .iter()
            .find(|close| close.result.is_err())
            .unwrap();
        assert!(Arc::ptr_eq(
            &failed.result,
            error.first_close_error.as_ref().unwrap()
        ));
        let original = failed.result.as_ref().as_ref().unwrap_err();
        let source = error
            .source()
            .unwrap()
            .downcast_ref::<sqlx::Error>()
            .unwrap();
        assert!(std::ptr::eq(source, original));
        let database = original
            .as_database_error()
            .expect("original SQLite database error");
        assert_eq!(
            (database.code().as_deref(), database.message()),
            (Some("9"), "interrupted")
        );
    });
    assert!(fixture.store.pool.is_closed());
    fixture.assert_writer_busy();
}

#[tokio::test]
async fn actual_cancelled_inflight_close_does_not_invent_its_missing_result() {
    let mut fixture = Fixture::new().await;
    let mut barrier = fixture.block_actual_close().await;
    let mut retiring = Box::pin(RetiredDatabase::retire(
        &fixture.store,
        fixture.guard.take().unwrap(),
    ));
    let observer = retiring.observer();
    tokio::select! {
        entered = &mut barrier.entered => entered.expect("actual SQLite close callback entered"),
        _ = retiring.as_mut() => panic!("retirement completed before actual close was released"),
    }
    let completed = observer.inspect(|progress| {
        let RetirementStage::Closing { index } = progress.stage else {
            panic!("inflight original close");
        };
        assert_eq!(
            (
                progress.captured,
                progress.closes.len(),
                progress.pool_close_started,
                progress.pool_close_returned
            ),
            (5, index, true, false)
        );
        index
    });
    drop(retiring);
    barrier
        .release
        .send(())
        .expect("release the actual callback after cancellation");
    barrier
        .left
        .await
        .expect("actual callback left its bounded wait");
    fixture.store.pool.close().await;
    observer.inspect(|progress| {
        assert_eq!(
            (
                progress.outcome,
                progress.closes.len(),
                progress.pool_close_returned,
                progress.guard_retained
            ),
            (RetirementOutcome::Cancelled, completed, false, true)
        );
    });
    fixture.assert_writer_busy();
}

#[tokio::test]
async fn actual_total_budget_expires_during_capture_without_releasing_authority() {
    let mut fixture = Fixture::new().await;
    let borrowed = fixture.store.pool.acquire().await.unwrap();
    let budget = RetirementBudget {
        maximum_wait: Duration::from_millis(/*millis*/ 20),
        maximum_capture_polls: 3_000,
    };
    let error =
        RetiredDatabase::retire_with_budget(&fixture.store, fixture.guard.take().unwrap(), budget)
            .await
            .err()
            .expect("borrowed connection cannot be replaced to beat the budget");
    assert_eq!(error.reason, Refusal::TimedOut);
    error.observer.inspect(|progress| {
        assert_eq!(
            (
                progress.stage,
                progress.outcome,
                progress.captured,
                progress.closes.len(),
                progress.pool_close_started,
                progress.guard_retained
            ),
            (
                RetirementStage::Capturing,
                RetirementOutcome::Refused(Refusal::TimedOut),
                4,
                0,
                false,
                true
            )
        );
    });
    drop(borrowed);
    fixture.store.pool.close().await;
    fixture.assert_writer_busy();
}

#[tokio::test]
async fn actual_total_budget_expires_during_close_without_restarting_per_connection() {
    let mut fixture = Fixture::new().await;
    let mut barrier = fixture.block_actual_close().await;
    let budget = RetirementBudget {
        maximum_wait: Duration::from_secs(/*secs*/ 1),
        maximum_capture_polls: 3_000,
    };
    let mut retiring = Box::pin(RetiredDatabase::retire_with_budget(
        &fixture.store,
        fixture.guard.take().unwrap(),
        budget,
    ));
    let observer = retiring.observer();
    tokio::select! {
        entered = &mut barrier.entered => entered.expect("actual SQLite close callback entered"),
        _ = retiring.as_mut() => panic!("retirement completed before actual close was released"),
    }
    let error = retiring
        .await
        .err()
        .expect("one total retirement deadline covers close");
    assert_eq!(error.reason, Refusal::TimedOut);
    observer.inspect(|progress| {
        let RetirementStage::Closing { index } = progress.stage else {
            panic!("actual close was pending");
        };
        assert_eq!(
            (
                progress.outcome,
                progress.captured,
                progress.closes.len(),
                progress.pool_close_started,
                progress.pool_close_returned,
                progress.guard_retained
            ),
            (
                RetirementOutcome::Refused(Refusal::TimedOut),
                5,
                index,
                true,
                false,
                true
            )
        );
    });
    barrier
        .release
        .send(())
        .expect("release the actual callback after timeout");
    barrier
        .left
        .await
        .expect("actual callback left its bounded wait");
    fixture.store.pool.close().await;
    fixture.assert_writer_busy();
}
