//! Additional process-exit cuts around the real durable owner boundaries.
//!
//! These are process-loss observations, not a machine power-loss guarantee.
//! A missing local marker never authorizes retry after durable dispatch admission.

use std::path::PathBuf;
use std::process::Child;
use std::process::Command;
use std::time::Duration;
use std::time::Instant;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

use super::*;
use pretty_assertions::assert_eq;

struct CrashChild(Child);

impl Drop for CrashChild {
    fn drop(&mut self) {
        let _ = self.0.kill();
        let _ = self.0.wait();
    }
}

fn crash_child(scenario: &str, expected_code: i32) -> (tempfile::TempDir, PathBuf, PathBuf) {
    let directory = tempfile::tempdir().expect("tempdir");
    let path = directory.path().join("operations.sqlite3");
    let marker = directory.path().join("external-effect.marker");
    let mut child = CrashChild(
        Command::new(std::env::current_exe().expect("current test executable"))
            .arg("--exact")
            .arg("fault_tests::additional_process_cuts::child_process_additional_crash_boundary_helper")
            .arg("--nocapture")
            .env(CRASH_SCENARIO_ENV, scenario)
            .env(CRASH_PATH_ENV, &path)
            .env(CRASH_EFFECT_MARKER_ENV, &marker)
            .spawn()
            .expect("spawn crash child"),
    );
    let deadline = Instant::now() + Duration::from_secs(30);
    let status = loop {
        if let Some(status) = child.0.try_wait().expect("crash child status") {
            break status;
        }
        assert!(
            Instant::now() < deadline,
            "crash child did not exit within its bound at {scenario}"
        );
        std::thread::sleep(Duration::from_millis(5));
    };
    assert_eq!(
        status.code(),
        Some(expected_code),
        "unexpected child exit at {scenario}"
    );
    (directory, path, marker)
}

#[tokio::test]
async fn child_process_additional_crash_boundary_helper() {
    let Ok(scenario) = std::env::var(CRASH_SCENARIO_ENV) else {
        return;
    };
    assert!(
        matches!(
            scenario.as_str(),
            "before-intent-commit" | "after-claim" | "before-provider-entry"
        ),
        "bounded additional crash scenario"
    );
    let path = PathBuf::from(std::env::var_os(CRASH_PATH_ENV).expect("crash database path"));
    let store = StandaloneSqliteOperationStore::open(&path)
        .await
        .expect("child open");
    let operation = crash_intent();

    // The actual store is open, but prepare has not started or committed.
    if scenario == "before-intent-commit" {
        std::process::exit(80);
    }
    store
        .prepare_intent(&operation)
        .await
        .expect("child prepare");
    let lease = if scenario == "after-claim" {
        Duration::from_secs(1)
    } else {
        Duration::from_secs(30)
    };
    let claim = store
        .claim_next(
            &operation.destination,
            &id("worker:additional-crash"),
            generation(/*value*/ 1),
            lease,
        )
        .await
        .expect("child claim")
        .expect("child claim row");
    if scenario == "after-claim" {
        std::process::exit(88);
    }

    let (authority, signed) = crash_authority(
        &claim.intent,
        path.parent().expect("crash database parent"),
        /*nonce*/ 23,
    );
    let _authorized = store
        .authorize_dispatch(&authority, &signed, &claim)
        .await
        .expect("child durable authorization");
    // authorize_dispatch has committed Dispatching. No provider callback has
    // entered, but no destination-owned NotDispatched proof exists either.
    std::process::exit(89);
}

#[tokio::test]
async fn before_intent_commit_has_no_rows_and_can_prepare_exact_intent() {
    let (_directory, path, marker) = crash_child("before-intent-commit", /*expected_code*/ 80);
    let store = StandaloneSqliteOperationStore::open(&path)
        .await
        .expect("parent reopen");
    let operation = crash_intent();
    assert!(
        store
            .operation(&operation.scope_id, &operation.operation_id)
            .await
            .expect("operation lookup")
            .is_none()
    );
    assert!(
        store
            .outbox_status(
                &operation.destination,
                &operation.scope_id,
                &operation.operation_id,
            )
            .await
            .expect("outbox lookup")
            .is_none()
    );
    assert!(!marker.exists());
    store
        .prepare_intent(&operation)
        .await
        .expect("same exact identity can first be prepared");
    let record = store
        .operation(&operation.scope_id, &operation.operation_id)
        .await
        .expect("prepared lookup")
        .expect("prepared row");
    let outbox = store
        .outbox_status(
            &operation.destination,
            &operation.scope_id,
            &operation.operation_id,
        )
        .await
        .expect("prepared outbox")
        .expect("prepared outbox row");
    assert_eq!(record.intent, operation);
    assert_eq!(record.state, DurableOperationState::Prepared);
    assert_eq!(outbox.state, DurableOutboxState::Queued);
    let claim = store
        .claim_next(
            &operation.destination,
            &id("worker:first-after-precommit"),
            generation(/*value*/ 1),
            Duration::from_secs(30),
        )
        .await
        .expect("first ordinary claim")
        .expect("claim exact prepared identity");
    assert_eq!(claim.intent, operation);
    assert_eq!(claim.attempts, 1);
    assert!(!marker.exists());
    store.close().await;
}

#[tokio::test]
async fn after_claim_requeues_only_after_real_expiry_and_fences_successor() {
    let (_directory, path, marker) = crash_child("after-claim", /*expected_code*/ 88);
    let store = StandaloneSqliteOperationStore::open(&path)
        .await
        .expect("parent reopen");
    let operation = crash_intent();
    let record = store
        .operation(&operation.scope_id, &operation.operation_id)
        .await
        .expect("operation lookup")
        .expect("prepared row");
    let outbox = store
        .outbox_status(
            &operation.destination,
            &operation.scope_id,
            &operation.operation_id,
        )
        .await
        .expect("outbox lookup")
        .expect("leased outbox row");
    assert_eq!(record.intent, operation);
    assert_eq!(record.state, DurableOperationState::Prepared);
    assert_eq!(outbox.state, DurableOutboxState::Leased);
    assert!(!marker.exists());
    let original_expiry: i64 = sqlx::query_scalar(
        "SELECT lease_until_ms FROM cross_owner_outbox
         WHERE destination = ? AND scope_id = ? AND operation_id = ?",
    )
    .bind(operation.destination.as_str())
    .bind(operation.scope_id.as_str())
    .bind(operation.operation_id.as_str())
    .fetch_one(&store.pool)
    .await
    .expect("read actual committed lease deadline");
    let successor_worker = id("worker:successor-after-unused-claim");

    // Observe real wall-clock expiry through the production claim/recovery
    // transaction. Neither the clock nor the persisted lease is rewritten.
    let successor = tokio::time::timeout(Duration::from_secs(30), async {
        loop {
            if let Some(claim) = store
                .claim_next(
                    &operation.destination,
                    &successor_worker,
                    generation(/*value*/ 2),
                    Duration::from_secs(30),
                )
                .await
                .expect("safe pre-dispatch successor query")
            {
                break claim;
            }
            tokio::time::sleep(Duration::from_millis(10)).await;
        }
    })
    .await
    .expect("genuine one-second lease must expire within the observation bound");
    let observed_now = i64::try_from(
        SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .expect("clock")
            .as_millis(),
    )
    .expect("bounded wall time");
    assert!(
        observed_now >= original_expiry,
        "no successor may be claimed before the committed lease deadline"
    );
    let expected_intent = OperationIntentV1 {
        owner_generation: generation(/*value*/ 2),
        ..crash_intent()
    };
    assert_eq!(successor.intent, expected_intent);
    assert_eq!(successor.owner_generation, generation(/*value*/ 2));
    assert_eq!(successor.worker_id, successor_worker);
    assert_eq!(successor.attempts, 2);
    assert!(successor.fence > outbox.fence);
    let reclaimed_record = store
        .operation(&operation.scope_id, &operation.operation_id)
        .await
        .expect("reclaimed operation")
        .expect("reclaimed row");
    let reclaimed_outbox = store
        .outbox_status(
            &operation.destination,
            &operation.scope_id,
            &operation.operation_id,
        )
        .await
        .expect("reclaimed outbox")
        .expect("reclaimed outbox row");
    assert_eq!(reclaimed_record.intent, expected_intent);
    assert_eq!(reclaimed_record.state, DurableOperationState::Prepared);
    assert_eq!(reclaimed_record.writer_fence, successor.fence);
    assert!(reclaimed_record.revision > record.revision);
    assert_eq!(reclaimed_outbox.state, DurableOutboxState::Leased);
    assert_eq!(reclaimed_outbox.fence, successor.fence);
    assert!(!marker.exists());
    store.close().await;
}

#[tokio::test]
async fn before_provider_entry_remains_indeterminate_without_marker() {
    let (_directory, path, marker) =
        crash_child("before-provider-entry", /*expected_code*/ 89);
    let store = StandaloneSqliteOperationStore::open(&path)
        .await
        .expect("parent reopen");
    let operation = crash_intent();
    let record = store
        .operation(&operation.scope_id, &operation.operation_id)
        .await
        .expect("operation lookup")
        .expect("authorized row");
    let outbox = store
        .outbox_status(
            &operation.destination,
            &operation.scope_id,
            &operation.operation_id,
        )
        .await
        .expect("outbox lookup")
        .expect("leased outbox row");
    assert_eq!(record.intent, operation);
    assert_eq!(record.state, DurableOperationState::Dispatching);
    assert_eq!(outbox.state, DurableOutboxState::Leased);
    assert!(!marker.exists(), "provider callback has not entered");
    let adopted = store
        .adopt_unsettled_generation(
            &operation.scope_id,
            &operation.operation_id,
            generation(/*value*/ 2),
        )
        .await
        .expect("adopt admitted but unresolved dispatch");
    let expected_intent = OperationIntentV1 {
        owner_generation: generation(/*value*/ 2),
        ..crash_intent()
    };
    assert_eq!(adopted.intent, expected_intent);
    assert_eq!(adopted.state, DurableOperationState::Indeterminate);
    assert!(adopted.writer_fence > record.writer_fence);
    assert!(adopted.writer_fence > outbox.fence);
    assert!(adopted.revision > record.revision);
    store.close().await;

    let reopened = StandaloneSqliteOperationStore::open(&path)
        .await
        .expect("reopen adopted durable unknown state");
    let persisted = reopened
        .operation(&operation.scope_id, &operation.operation_id)
        .await
        .expect("reopened operation lookup")
        .expect("reopened operation row");
    assert_eq!(persisted, adopted);
    let settled_outbox = reopened
        .outbox_status(
            &operation.destination,
            &operation.scope_id,
            &operation.operation_id,
        )
        .await
        .expect("reopened outbox lookup")
        .expect("reopened outbox row");
    assert_eq!(settled_outbox.state, DurableOutboxState::Indeterminate);
    assert_eq!(settled_outbox.fence, adopted.writer_fence);
    assert!(
        reopened
            .claim_next(
                &operation.destination,
                &id("worker:must-not-retry-admitted-effect"),
                generation(/*value*/ 2),
                Duration::from_secs(30),
            )
            .await
            .expect("successor claim query")
            .is_none(),
        "absence of the local marker is not destination-owned NotDispatched evidence"
    );
    assert!(!marker.exists());
    reopened.close().await;
}
