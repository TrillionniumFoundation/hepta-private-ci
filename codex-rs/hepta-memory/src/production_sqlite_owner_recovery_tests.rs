//! Recovery must keep the original store fence throughout native ownership.

use super::*;
use crate::cognitive_store::CognitiveStoreError;
use crate::cognitive_store::CognitiveStoreOpenGuard;
use std::path::Path;

enum StoreRelease {
    Close,
    Drop,
}

fn recovery_is_fenced(root: &Path) -> bool {
    match CognitiveStoreOpenGuard::acquire_exclusive(root) {
        Ok(guard) => {
            drop(guard);
            false
        }
        Err(CognitiveStoreError::Unavailable(_)) => true,
        Err(error) => panic!("unexpected recovery fence failure: {error}"),
    }
}

async fn retire_with_acknowledgements(fixture: &mut Fixture) -> RetiredDatabase {
    let retired = fixture.retire().await;
    retired.retirement.inspect(|progress| {
        assert_eq!(
            (
                progress.outcome,
                progress.capacity,
                progress.captured,
                progress.closes.len(),
                progress.pool_close_returned,
            ),
            (retirement::RetirementOutcome::Ready, 5, 5, 5, true)
        );
        assert!(
            progress
                .closes
                .iter()
                .enumerate()
                .all(|(index, close)| close.index == index && close.result.is_ok())
        );
    });
    retired
}

fn assert_closed_then_recovery_allowed(observer: &ExitObserver, root: &Path) {
    let counts = released(observer);
    assert_eq!(counts.close_requests, 1);
    observer.inspect(|joined| {
        let owner = joined.owner.as_ref().expect("joined actual owner");
        assert_effect(
            owner.cleanup[2].as_ref().expect("actual CLOSE result"),
            /*request*/ 23,
            /*acknowledgement*/ 24,
            /*sqlite_rc*/ 0,
        );
    });
    drop(
        CognitiveStoreOpenGuard::acquire_exclusive(root)
            .expect("actual native CLOSE acknowledgement permits recovery"),
    );
}

async fn live_owner_fence(release: StoreRelease) {
    let mut fixture = Fixture::new().await;
    let root = fixture.store.path().parent().unwrap().to_path_buf();
    let retired = retire_with_acknowledgements(&mut fixture).await;
    let mut worker = Worker::start(settings(/*queue_capacity*/ 1), retired)
        .expect("actual owner thread")
        .await
        .expect("actual native OPEN acknowledgement");
    match release {
        StoreRelease::Close => fixture.store.close().await,
        StoreRelease::Drop => drop(fixture.store),
    }
    let snapshot = resource(&worker.snapshot().await.expect("live native snapshot"));
    assert_eq!(
        (
            snapshot.state[5],
            snapshot.state[7],
            snapshot.connection_slot_live,
            snapshot.statement_slot_live,
        ),
        (2, 0, 1, 0)
    );
    let fenced_while_native_alive = recovery_is_fenced(&root);
    // Complete the real native shutdown even on the old, unfenced implementation.
    let observer = worker.join();
    assert_closed_then_recovery_allowed(&observer, &root);
    assert!(
        fenced_while_native_alive,
        "a live native owner must retain the original store recovery fence"
    );
}

#[tokio::test]
async fn actual_native_owner_keeps_recovery_fence_after_store_close() {
    live_owner_fence(StoreRelease::Close).await;
}

#[tokio::test]
async fn actual_native_owner_keeps_recovery_fence_after_store_drop() {
    live_owner_fence(StoreRelease::Drop).await;
}

#[tokio::test]
async fn actual_lost_startup_releases_recovery_fence_only_after_cleanup() {
    let mut fixture = Fixture::new().await;
    let root = fixture.store.path().parent().unwrap().to_path_buf();
    let retired = retire_with_acknowledgements(&mut fixture).await;
    let mut starting =
        Worker::start(settings(/*queue_capacity*/ 1), retired).expect("actual owner thread");
    let observer = starting.observer();
    assert!(
        starting
            .offer()
            .await
            .expect("offered native OPEN")
            .opened()
    );
    fixture.store.close().await;
    let fenced_before_cancel = recovery_is_fenced(&root);
    drop(starting);
    assert_closed_then_recovery_allowed(&observer, &root);
    assert!(
        fenced_before_cancel,
        "unaccepted native startup must retain the original store recovery fence"
    );
}

#[tokio::test]
async fn actual_unresolved_owner_keeps_recovery_fence_after_store_close() {
    let mut fixture = Fixture::new().await;
    sqlx::raw_sql("CREATE TRIGGER recovery_force_rollback BEFORE INSERT ON cognitive_local_events BEGIN SELECT RAISE(ROLLBACK, 'recovery owner qualification rollback'); END;")
        .execute(&fixture.store.pool).await.unwrap();
    let root = fixture.store.path().parent().unwrap().to_path_buf();
    let mut worker = fixture.start(/*queue_capacity*/ 1).await;
    fixture.store.close().await;
    let mut transaction = worker.begin().await.unwrap();
    transaction
        .prepare(Statement::InsertEvent, bindings())
        .await
        .unwrap();
    let unknown = resource(&transaction.step().await.unwrap());
    assert_eq!((unknown.acknowledgement_event, unknown.state[7]), (25, 5));
    let disposed = resource(&transaction.dispose_quarantine().await.unwrap());
    assert_eq!(
        (
            disposed.acknowledgement_event,
            disposed.state[7],
            disposed.connection_slot_live,
            disposed.statement_slot_live,
        ),
        (26, 5, 0, 0)
    );
    drop(transaction);
    let observer = worker.join();
    observer.inspect(|joined| {
        assert!(joined.joined);
        let owner = joined.owner.as_ref().unwrap();
        assert_eq!(
            owner.disposition,
            ExitDisposition::Retained(RetainedReason::UnresolvedTransaction)
        );
        assert_eq!(owner.final_state.as_ref().unwrap().state[7], 5);
    });
    assert!(
        recovery_is_fenced(&root),
        "an unresolved native outcome must retain the original store recovery fence"
    );
}

#[tokio::test]
async fn actual_owner_unwind_keeps_recovery_fence_after_store_close() {
    let mut fixture = Fixture::new().await;
    let root = fixture.store.path().parent().unwrap().to_path_buf();
    let worker = fixture.start(/*queue_capacity*/ 1).await;
    fixture.store.close().await;
    let request = worker.request(Action::PanicAfterOpen {
        payload: "exact-recovery-owner-panic",
    });
    assert!(matches!(
        Pending::new(request).await,
        Err(DeliveryError::OwnerExited)
    ));
    let observer = worker.join();
    observer.inspect(|joined| {
        assert!(joined.joined);
        assert_eq!(
            joined
                .panic_payload
                .as_ref()
                .unwrap()
                .downcast_ref::<&'static str>(),
            Some(&"exact-recovery-owner-panic")
        );
        assert_eq!(
            joined.owner.as_ref().unwrap().disposition,
            ExitDisposition::Retained(RetainedReason::Unwind)
        );
    });
    assert!(
        recovery_is_fenced(&root),
        "an unwound native owner must retain the original store recovery fence"
    );
}

#[tokio::test]
async fn actual_never_polled_retirement_keeps_recovery_fence_after_store_close() {
    let mut fixture = Fixture::new().await;
    let root = fixture.store.path().parent().unwrap().to_path_buf();
    let retiring = RetiredDatabase::retire(&fixture.store, fixture.guard.take().unwrap());
    drop(retiring);
    fixture.store.close().await;
    assert!(
        recovery_is_fenced(&root),
        "an unpolled retirement must retain the original store recovery fence"
    );
}
