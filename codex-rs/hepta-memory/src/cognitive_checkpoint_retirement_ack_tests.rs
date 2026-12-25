//! Lost target replies and failed original-source ACK COMMITs stay unknown.
use super::*;
use crate::ProductionRetirementAck;
use pretty_assertions::assert_eq;
use std::sync::atomic::AtomicBool;

struct LostAck {
    observer: Arc<Observer>,
    lose_reply: AtomicBool,
}
impl ProductionOutboxTarget for LostAck {
    fn dispatch<'a>(&'a self, request: ProductionDispatchRequest) -> ProductionDispatchFuture<'a> {
        self.observer.dispatch(request)
    }
}
impl FinalUseProductionOutboxTarget for LostAck {
    fn destination_id(&self) -> &str {
        self.observer.destination_id()
    }
    fn observe_terminal<'a>(
        &'a self,
        request: &'a ProductionDispatchRequest,
    ) -> ProductionTerminalObservationFuture<'a> {
        self.observer.observe_terminal(request)
    }
    fn retire_notes_receipt(
        &self,
        permit: &NotesRetirementPermit,
    ) -> Result<ProductionRetirementAck, String> {
        let acknowledgement = self.observer.retire_notes_receipt(permit)?;
        if self.lose_reply.swap(/*val*/ false, Ordering::SeqCst) {
            return Err("explicit fixture lost the target ACK after retirement".into());
        }
        Ok(acknowledgement)
    }
}

#[tokio::test]
async fn lost_target_ack_remains_pending_until_exact_metadata_reack() {
    let fixture = ManagedFixture::new()
        .await
        .expect("original managed fixture");
    let (operation, observer) = prepared_notes(&fixture.writer, fixture.peer.clone())
        .await
        .expect("original prepared Notes operation");
    let target = LostAck {
        observer,
        lose_reply: AtomicBool::new(/*v*/ true),
    };
    assert_eq!(
        fixture
            .writer
            .reconcile_target_batch(&target, /*limit*/ 1)
            .await
            .unwrap(),
        1
    );
    assert_eq!(target.observer.retirements.load(Ordering::SeqCst), 1);
    assert!(
        !fixture
            .writer
            .retained_notes_retirement_ack(&operation)
            .await
            .unwrap()
    );
    assert!(
        fixture
            .writer
            .retained_notes_retirement_ack("not-an-original-operation")
            .await
            .is_err()
    );
    assert!(
        fixture
            .writer
            .retained_calculator_retirement_ack(&operation)
            .await
            .is_err()
    );
    assert!(
        fixture
            .writer
            .retained_notes_retirement_ack("foreign-notes-operation")
            .await
            .is_err()
    );
    let pending: i64 = sqlx::query_scalar(
        "SELECT COUNT(*) FROM cognitive_local_events WHERE event_kind = 'retirement_acknowledged'",
    )
    .fetch_one(fixture.store.observation_pool())
    .await
    .unwrap();
    assert_eq!(pending, 0);

    fixture
        .writer
        .retire_notes_receipt(&target, &operation)
        .await
        .unwrap();
    assert!(
        fixture
            .writer
            .retained_notes_retirement_ack(&operation)
            .await
            .unwrap()
    );
    assert_eq!(
        fixture.writer.status(&operation).await.unwrap(),
        LocalOutcomeState::Committed
    );
    assert_eq!(
        fixture
            .writer
            .retained_notes_terminal_receipt(&operation)
            .await
            .unwrap(),
        Some(target.observer.receipt.clone())
    );
    let protected = fixture.peer.receipt.lock().unwrap().clone();
    let cut = fixture.store.recovery_anchor().await.unwrap();
    fixture
        .writer
        .retire_notes_receipt(&target, &operation)
        .await
        .unwrap();
    assert!(
        fixture
            .writer
            .retained_notes_retirement_ack(&operation)
            .await
            .unwrap()
    );
    assert_eq!(*fixture.peer.receipt.lock().unwrap(), protected);
    assert_eq!(fixture.store.recovery_anchor().await.unwrap(), cut);
    let recorded: i64 = sqlx::query_scalar(
        "SELECT COUNT(*) FROM cognitive_local_events WHERE event_kind = 'retirement_acknowledged'",
    )
    .fetch_one(fixture.store.observation_pool())
    .await
    .unwrap();
    assert_eq!(
        (recorded, target.observer.retirements.load(Ordering::SeqCst)),
        (1, 3)
    );
}

#[tokio::test]
async fn failed_source_ack_commit_cannot_retire_an_older_target_for_recovery() {
    let fixture = ManagedFixture::new()
        .await
        .expect("original managed fixture");
    let (operation, target) = prepared_notes(&fixture.writer, fixture.peer.clone())
        .await
        .expect("original prepared Notes operation");
    sqlx::query("CREATE TRIGGER retirement_ack_fixture_fail BEFORE INSERT ON cognitive_local_events WHEN NEW.event_kind = 'retirement_acknowledged' BEGIN SELECT RAISE(ABORT, 'fixture source ACK COMMIT refused'); END")
        .execute(&fixture.store.pool).await.unwrap();
    assert_eq!(
        fixture
            .writer
            .reconcile_target_batch(target.as_ref(), /*limit*/ 1)
            .await
            .unwrap(),
        1
    );
    assert_eq!(target.retirements.load(Ordering::SeqCst), 1);
    let absent: i64 = sqlx::query_scalar(
        "SELECT COUNT(*) FROM cognitive_local_events WHERE event_kind = 'retirement_acknowledged'",
    )
    .fetch_one(fixture.store.observation_pool())
    .await
    .unwrap();
    assert_eq!(absent, 0);
    assert!(
        fixture
            .writer
            .retained_notes_retirement_ack(&operation)
            .await
            .is_err(),
        "the source is Dirty after a failed guarded ACK write, so even a Pending observation lacks protected Current"
    );

    sqlx::query("DROP TRIGGER retirement_ack_fixture_fail")
        .execute(&fixture.store.pool)
        .await
        .unwrap();
    fixture.writer.acknowledge_current().await.unwrap();
    assert!(
        !fixture
            .writer
            .retained_notes_retirement_ack(&operation)
            .await
            .unwrap()
    );
    fixture
        .writer
        .retire_notes_receipt(target.as_ref(), &operation)
        .await
        .unwrap();
    assert!(
        fixture
            .writer
            .retained_notes_retirement_ack(&operation)
            .await
            .unwrap()
    );
    let recorded: i64 = sqlx::query_scalar(
        "SELECT COUNT(*) FROM cognitive_local_events WHERE event_kind = 'retirement_acknowledged'",
    )
    .fetch_one(fixture.store.observation_pool())
    .await
    .unwrap();
    assert_eq!(
        (recorded, target.retirements.load(Ordering::SeqCst)),
        (1, 2)
    );
}

struct LegacyUnitRetirement {
    observer: Arc<Observer>,
    unit_calls: std::sync::atomic::AtomicUsize,
}
impl ProductionOutboxTarget for LegacyUnitRetirement {
    fn dispatch<'a>(&'a self, request: ProductionDispatchRequest) -> ProductionDispatchFuture<'a> {
        self.observer.dispatch(request)
    }
}
impl FinalUseProductionOutboxTarget for LegacyUnitRetirement {
    fn destination_id(&self) -> &str {
        self.observer.destination_id()
    }
    fn observe_terminal<'a>(
        &'a self,
        request: &'a ProductionDispatchRequest,
    ) -> ProductionTerminalObservationFuture<'a> {
        self.observer.observe_terminal(request)
    }
}

impl LegacyUnitRetirement {
    // This deliberately has no typed-ACK trait implementation. The original
    // trait cannot express a unit-return retirement method in this source tree.
    fn legacy_unit_ack(&self) -> Result<(), String> {
        self.unit_calls.fetch_add(/*val*/ 1, Ordering::SeqCst);
        Ok(())
    }
}

#[tokio::test]
async fn managed_notes_retirement_cannot_turn_legacy_unit_ok_into_a_typed_ack() {
    let fixture = ManagedFixture::new()
        .await
        .expect("managed checkpoint fixture");
    let (operation, observer) = prepared_notes(&fixture.writer, fixture.peer.clone())
        .await
        .expect("original prepared Notes operation");
    let target = LegacyUnitRetirement {
        observer,
        unit_calls: std::sync::atomic::AtomicUsize::new(/*v*/ 0),
    };
    assert_eq!(
        fixture
            .writer
            .reconcile_target_batch(&target, 1)
            .await
            .unwrap(),
        1
    );
    assert_eq!(target.unit_calls.load(Ordering::SeqCst), 0);
    assert_eq!(target.observer.retirements.load(Ordering::SeqCst), 0);
    assert_eq!(
        fixture.writer.status(&operation).await.unwrap(),
        LocalOutcomeState::Committed
    );
    assert!(
        !fixture
            .writer
            .retained_notes_retirement_ack(&operation)
            .await
            .unwrap()
    );
    assert!(!fixture.writer.checkpoint_fenced());

    // The dispatcher never invokes the legacy unit-return method above. A
    // caller invoking it separately still cannot produce a typed target ACK.
    target.legacy_unit_ack().unwrap();
    assert_eq!(target.unit_calls.load(Ordering::SeqCst), 1);
    assert!(
        fixture
            .writer
            .retire_notes_receipt(&target, &operation)
            .await
            .is_err()
    );
    assert_eq!(target.unit_calls.load(Ordering::SeqCst), 1);
    assert_eq!(target.observer.retirements.load(Ordering::SeqCst), 0);
    assert_eq!(
        fixture.writer.status(&operation).await.unwrap(),
        LocalOutcomeState::Committed
    );
    assert!(
        !fixture
            .writer
            .retained_notes_retirement_ack(&operation)
            .await
            .unwrap()
    );
    assert!(!fixture.writer.checkpoint_fenced());
}

#[tokio::test]
async fn cancelled_notes_ack_after_target_validation_fences_unknown_sql_settlement() {
    let fixture = ManagedFixture::new()
        .await
        .expect("managed checkpoint fixture");
    let (operation, target) = prepared_notes(&fixture.writer, fixture.peer.clone())
        .await
        .expect("original prepared Notes operation");
    let request = fixture
        .writer
        .reconciliation_request(&operation, target.destination_id())
        .await
        .unwrap();
    fixture
        .writer
        .settle_notes_terminal(
            &request,
            &target.receipt,
            crate::LocalReconcileOutcome::Committed,
        )
        .await
        .unwrap();
    let arrived = Arc::new(Notify::new());
    let release = Arc::new(Notify::new());
    let writer = fixture.writer.clone();
    let destination = target.clone();
    let op = operation.clone();
    let task = tokio::spawn(
        crate::production_writer::notes_owner::NOTES_RETIREMENT_SQL_SETTLEMENT_PAUSE
            .scope((arrived.clone(), release), async move {
                writer.retire_notes_receipt(destination.as_ref(), &op).await
            }),
    );
    tokio::time::timeout(Duration::from_secs(5), arrived.notified())
        .await
        .unwrap();
    assert_eq!(target.retirements.load(Ordering::SeqCst), 1);
    task.abort();
    assert!(task.await.unwrap_err().is_cancelled());
    assert!(fixture.writer.checkpoint_fenced());
    let recorded: i64 = sqlx::query_scalar(
        "SELECT COUNT(*) FROM cognitive_local_events WHERE event_kind = 'retirement_acknowledged'",
    )
    .fetch_one(fixture.store.observation_pool())
    .await
    .unwrap();
    assert_eq!(recorded, 0);
    assert_eq!(
        fixture.writer.status(&operation).await.unwrap(),
        LocalOutcomeState::Committed
    );
    assert!(
        fixture
            .writer
            .admit("after-notes-cancel", "fixture", "{}")
            .await
            .is_err()
    );
    assert!(
        fixture
            .writer
            .retained_notes_retirement_ack(&operation)
            .await
            .is_err()
    );
}

#[tokio::test]
async fn cancelled_protected_ack_read_fences_before_unknown_barrier_rollback() {
    let fixture = ManagedFixture::new()
        .await
        .expect("managed checkpoint fixture");
    let (operation, target) = prepared_notes(&fixture.writer, fixture.peer.clone())
        .await
        .expect("original prepared Notes operation");
    assert_eq!(
        fixture
            .writer
            .reconcile_target_batch(target.as_ref(), 1)
            .await
            .unwrap(),
        1
    );
    assert!(
        fixture
            .writer
            .retained_notes_retirement_ack(&operation)
            .await
            .unwrap()
    );
    let before = fixture.peer.receipt.lock().unwrap().clone();
    let arrived = Arc::new(Notify::new());
    let release = Arc::new(Notify::new());
    let writer = fixture.writer.clone();
    let op = operation.clone();
    let task = tokio::spawn(
        crate::production_writer::checkpoint_observation::PROTECTED_READ_SETTLEMENT_PAUSE
            .scope((arrived.clone(), release), async move {
                writer.retained_notes_retirement_ack(&op).await
            }),
    );
    tokio::time::timeout(Duration::from_secs(5), arrived.notified())
        .await
        .unwrap();
    task.abort();
    assert!(task.await.unwrap_err().is_cancelled());
    assert!(fixture.writer.checkpoint_fenced());
    assert_eq!(*fixture.peer.receipt.lock().unwrap(), before);
    assert!(
        fixture
            .writer
            .admit("after-notes-read-cancel", "fixture", "{}")
            .await
            .is_err()
    );
    assert!(
        fixture
            .writer
            .observed_current_owner_receipt()
            .await
            .is_err()
    );
}

#[tokio::test]
async fn typed_notes_ack_survives_exact_current_reopen_without_a_new_event() {
    let fixture = ManagedFixture::new()
        .await
        .expect("managed checkpoint fixture");
    let (operation, target) = prepared_notes(&fixture.writer, fixture.peer.clone())
        .await
        .expect("original prepared Notes operation");
    assert_eq!(
        fixture
            .writer
            .reconcile_target_batch(target.as_ref(), 1)
            .await
            .unwrap(),
        1
    );
    assert!(
        fixture
            .writer
            .retained_notes_retirement_ack(&operation)
            .await
            .unwrap()
    );
    let cut = fixture.store.recovery_anchor().await.unwrap();
    let grant = fixture.writer.authority().clone();
    let owner = fixture.writer.owner_agent_id().clone();
    let raw_ack: String = sqlx::query_scalar(
        "SELECT payload_json FROM cognitive_local_events
         WHERE lease_id = ? AND occurrence_key = ? AND event_kind = 'retirement_acknowledged'",
    )
    .bind(fixture.writer.lease_id())
    .bind(&operation)
    .fetch_one(fixture.store.observation_pool())
    .await
    .unwrap();
    let recorded: crate::production_writer::RecordedRetirementAck =
        serde_json::from_str(&raw_ack).unwrap();
    assert_eq!(recorded.lease_id, fixture.writer.lease_id());
    assert_eq!(recorded.operation_id, operation);
    assert_eq!(recorded.destination_id, target.destination);
    assert_eq!(recorded.topic, crate::NOTES_REPLACE_TOPIC_V1);
    assert_eq!(
        recorded.terminal_receipt_sha256,
        Sha256Digest::for_bytes(target.receipt.as_bytes())
    );
    let ManagedFixture {
        store,
        writer,
        checkpoint,
        peer,
        _temp,
    } = fixture;
    drop(writer);
    store.close().await;
    drop(checkpoint);

    let layout = crate::cognitive_test_support::layout(&_temp, &owner);
    let recovered = crate::CognitiveStore::open_with_recovery(
        &layout,
        crate::CognitiveRecoveryRequirement::ExactCurrentCut(&cut),
        &grant,
        peer.verifier.as_ref(),
    )
    .await
    .unwrap();
    let receipt = peer.receipt.lock().unwrap().clone();
    let (recovered, checkpoint) = recovered
        .bind_protected_checkpoint(peer.clone(), receipt, Duration::from_secs(2))
        .await
        .unwrap();
    let writer = ProductionDurableWriter::open_with_live_verifier(
        recovered.clone(),
        grant,
        peer.verifier.clone(),
        LEASE,
        1,
    )
    .await
    .unwrap();
    writer.acknowledge_current().await.unwrap();
    assert!(
        writer
            .retained_notes_retirement_ack(&operation)
            .await
            .unwrap()
    );
    let reread: String = sqlx::query_scalar(
        "SELECT payload_json FROM cognitive_local_events
         WHERE lease_id = ? AND occurrence_key = ? AND event_kind = 'retirement_acknowledged'",
    )
    .bind(writer.lease_id())
    .bind(&operation)
    .fetch_one(recovered.observation_pool())
    .await
    .unwrap();
    assert_eq!(reread, raw_ack);
    assert_eq!(recovered.recovery_anchor().await.unwrap(), cut);
    let before = peer.receipt.lock().unwrap().clone();
    writer
        .retire_notes_receipt(target.as_ref(), &operation)
        .await
        .unwrap();
    assert_eq!(*peer.receipt.lock().unwrap(), before);
    assert_eq!(recovered.recovery_anchor().await.unwrap(), cut);
    drop(writer);
    recovered.close().await;
    drop(checkpoint);
}
