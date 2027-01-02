//! Calculator metadata retirement through a real managed SQLite owner.
//! The application and checkpoint peers here are explicit fixtures, not native
//! application or protected-service qualification.

use super::*;
use crate::CalculatorRetirementPermit;
use crate::CalculatorTargetIdentity;
use crate::CalculatorValueState;
use crate::FinalUseProductionOutboxTarget;
use crate::LocalOutcomeState;
use crate::ProductionDispatchFuture;
use crate::ProductionDispatchRequest;
use crate::ProductionOutboxTarget;
use crate::ProductionTerminalObservation;
use crate::ProductionTerminalObservationFuture;
use crate::calculator_operation_intent;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;
use std::sync::atomic::AtomicUsize;

pub(super) fn fixture_data() -> (CalculatorTargetIdentity, String, String) {
    let identity = CalculatorTargetIdentity {
        session_instance: "1".repeat(32),
        task_id: 2,
        incarnation: "2".repeat(32),
    };
    let payload = serde_json::json!({
        "schema_version":1,"action":"evaluate","operation_id":"managed-calculator-operation",
        "destination_id":identity.destination_id(),"target":identity,"expected_revision":0,
        "left":"12","operator":"add","right":"30"
    })
    .to_string();
    let state = CalculatorValueState {
        left: "12".into(),
        operator: Some(crate::CalculatorOperator::Add),
        right: "30".into(),
        result: "42".into(),
    };
    let receipt = serde_json::json!({
        "schema_version":1,"target":identity,"operation_id":"managed-calculator-operation",
        "payload_sha256":Sha256Digest::for_bytes(payload.as_bytes()).as_str(),
        "result":{"status":"applied","previous_revision":0,"revision":1,
            "state":state,"state_sha256":state.digest().unwrap().as_str()}
    })
    .to_string();
    (identity, payload, receipt)
}

struct Observer {
    destination: String,
    receipt: String,
    peer: Arc<ProtocolPeer>,
    retirements: AtomicUsize,
    retired_head: Mutex<Option<CognitiveCheckpointReceipt>>,
}
impl ProductionOutboxTarget for Observer {
    fn dispatch<'a>(&'a self, _: ProductionDispatchRequest) -> ProductionDispatchFuture<'a> {
        panic!("receipt reconciliation must never redispatch an effect")
    }
}
impl FinalUseProductionOutboxTarget for Observer {
    fn destination_id(&self) -> &str {
        &self.destination
    }
    fn observe_terminal<'a>(
        &'a self,
        _: &'a ProductionDispatchRequest,
    ) -> ProductionTerminalObservationFuture<'a> {
        Box::pin(async {
            ProductionTerminalObservation::Applied {
                receipt: self.receipt.clone(),
            }
        })
    }
    fn retire_calculator_receipt(
        &self,
        permit: &CalculatorRetirementPermit,
    ) -> Result<crate::ProductionRetirementAck, String> {
        assert_eq!(permit.receipt(), self.receipt);
        assert_eq!(permit.request().operation_destination_id, self.destination);
        *self.retired_head.lock().unwrap() = Some(self.peer.receipt.lock().unwrap().clone());
        self.retirements.fetch_add(1, Ordering::SeqCst);
        crate::ProductionRetirementAck::from_validated_target(permit.request(), permit.receipt())
    }
}

async fn prepared_calculator(fixture: &ManagedFixture) -> (String, Arc<Observer>) {
    let (identity, payload, receipt) = fixture_data();
    let intent = calculator_operation_intent(
        &identity,
        &payload,
        StableId::new(fixture.writer.owner_agent_id().as_str()).unwrap(),
        Generation::new(1).unwrap(),
    )
    .unwrap();
    let queued = fixture
        .writer
        .prepare_operation(intent, crate::CALCULATOR_EVALUATE_TOPIC_V1, payload)
        .await
        .unwrap();
    fixture
        .writer
        .mark_indeterminate(
            &queued.occurrence_key,
            "fixture application applied; effect reply lost",
        )
        .await
        .unwrap();
    (
        queued.occurrence_key,
        Arc::new(Observer {
            destination: identity.destination_id(),
            receipt,
            peer: fixture.peer.clone(),
            retirements: AtomicUsize::new(0),
            retired_head: Mutex::new(None),
        }),
    )
}

#[tokio::test]
async fn calculator_retirement_records_exact_typed_ack_under_managed_current() {
    let fixture = ManagedFixture::new()
        .await
        .expect("managed checkpoint fixture");
    let (operation, target) = prepared_calculator(&fixture).await;
    assert_eq!(
        fixture
            .writer
            .reconcile_target_batch(target.as_ref(), 1)
            .await
            .unwrap(),
        1
    );
    assert_eq!(
        fixture.writer.status(&operation).await.unwrap(),
        LocalOutcomeState::Committed
    );
    let at_target = target.retired_head.lock().unwrap().clone().unwrap();
    assert_eq!(at_target.head.phase, CognitiveCheckpointPhase::Current);
    let recorded = fixture.peer.receipt.lock().unwrap().clone();
    assert_eq!(recorded.head.phase, CognitiveCheckpointPhase::Current);
    assert_eq!(
        recorded.head.last_current,
        fixture.store.recovery_anchor().await.unwrap()
    );
    assert_ne!(at_target.head.last_current, recorded.head.last_current);
    assert!(
        fixture
            .writer
            .retained_calculator_retirement_ack(&operation)
            .await
            .unwrap()
    );
    assert_eq!(target.retirements.load(Ordering::SeqCst), 1);
    let (count, raw): (i64, String) = sqlx::query_as(
        "SELECT COUNT(*), payload_json FROM cognitive_local_events
         WHERE lease_id = ? AND occurrence_key = ? AND event_kind = 'retirement_acknowledged'",
    )
    .bind(fixture.writer.lease_id())
    .bind(&operation)
    .fetch_one(fixture.store.observation_pool())
    .await
    .unwrap();
    assert_eq!(count, 1);
    let ack: serde_json::Value = serde_json::from_str(&raw).unwrap();
    assert_eq!(ack["topic"], crate::CALCULATOR_EVALUATE_TOPIC_V1);
    assert_eq!(
        ack["terminal_receipt_sha256"],
        Sha256Digest::for_bytes(target.receipt.as_bytes()).as_str()
    );
    fixture
        .writer
        .retire_calculator_receipt(target.as_ref(), &operation)
        .await
        .unwrap();
    assert_eq!(
        fixture
            .writer
            .reconcile_target_batch(target.as_ref(), 1)
            .await
            .unwrap(),
        0
    );
    assert_eq!(*fixture.peer.receipt.lock().unwrap(), recorded);
    assert_eq!(target.retirements.load(Ordering::SeqCst), 3);
    assert!(!fixture.store.commit_gate.is_fenced());
}

#[tokio::test]
async fn calculator_retirement_lost_current_ack_never_retires_application_receipt() {
    let fixture = ManagedFixture::new()
        .await
        .expect("managed checkpoint fixture");
    let (operation, target) = prepared_calculator(&fixture).await;
    fixture
        .peer
        .hold_current_reply
        .store(true, Ordering::SeqCst);
    assert_eq!(
        fixture
            .writer
            .reconcile_target_batch(target.as_ref(), 1)
            .await
            .unwrap(),
        1
    );
    assert_eq!(
        fixture.writer.status(&operation).await.unwrap(),
        LocalOutcomeState::Committed
    );
    assert_eq!(target.retirements.load(Ordering::SeqCst), 0);
    assert!(fixture.store.commit_gate.is_fenced());
    let count: i64 = sqlx::query_scalar(
        "SELECT COUNT(*) FROM cognitive_local_events WHERE event_kind = 'retirement_acknowledged'",
    )
    .fetch_one(fixture.store.observation_pool())
    .await
    .unwrap();
    assert_eq!(count, 0);
}

#[tokio::test]
async fn calculator_retirement_cancel_after_target_ack_fences_before_sqlite_rollback() {
    let fixture = ManagedFixture::new()
        .await
        .expect("managed checkpoint fixture");
    let (operation, target) = prepared_calculator(&fixture).await;
    let mut prior_connection = fixture.store.pool.acquire().await.unwrap();
    let arrived = Arc::new(Notify::new());
    let release = Arc::new(Notify::new());
    let writer = fixture.writer.clone();
    let destination = target.clone();
    let pause = (arrived.clone(), release);
    let task = tokio::spawn(async move {
        crate::production_writer::calculator_owner::CALCULATOR_RETIREMENT_SQL_SETTLEMENT_PAUSE
            .scope(
                pause,
                writer.reconcile_target_batch(destination.as_ref(), 1),
            )
            .await
    });
    tokio::time::timeout(Duration::from_secs(5), arrived.notified())
        .await
        .unwrap();
    assert_eq!(target.retirements.load(Ordering::SeqCst), 1);
    task.abort();
    assert!(task.await.unwrap_err().is_cancelled());
    assert!(fixture.store.commit_gate.is_fenced());
    assert!(!fixture.store.commit_gate.commit_allowed());
    assert_eq!(
        fixture.writer.status(&operation).await.unwrap(),
        LocalOutcomeState::Committed
    );
    let (terminal, acknowledgements): (i64, i64) = sqlx::query_as(
        "SELECT SUM(event_kind = 'reconcile_committed'), SUM(event_kind = 'retirement_acknowledged')
         FROM cognitive_local_events WHERE occurrence_key = ?",
    ).bind(&operation).fetch_one(fixture.store.observation_pool()).await.unwrap();
    assert_eq!((terminal, acknowledgements), (1, 0));
    // Await the real queued rollback before attributing later write failures
    // to the permanent gate rather than an unreleased SQLite writer lock.
    let drained = fixture
        .store
        .pool
        .begin_with("BEGIN IMMEDIATE")
        .await
        .unwrap();
    drained.rollback().await.unwrap();
    fixture.store.commit_gate.allow_dirty_commits();
    assert!(fixture.store.commit_gate.is_fenced());
    assert!(!fixture.store.commit_gate.commit_allowed());
    let clone = fixture.store.clone();
    let mut later_connection = clone.pool.acquire().await.unwrap();
    for connection in [&mut prior_connection, &mut later_connection] {
        assert!(
            sqlx::query("CREATE TABLE calculator_unknown_settlement_probe (value INTEGER)")
                .execute(&mut **connection)
                .await
                .is_err()
        );
    }
    assert!(
        fixture
            .writer
            .admit("calculator-after-cancel", "fixture", "{}")
            .await
            .is_err()
    );
}
