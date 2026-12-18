//! Real managed SQLite settlement with the existing protocol-only checkpoint
//! fixture. The Notes response below is an explicit fixture, not an application
//! or protected-service qualification.

use super::*;
use crate::FinalUseProductionOutboxTarget;
use crate::LocalLeaseOutboxError;
use crate::LocalOutcomeState;
use crate::LocalReconcileOutcome;
use crate::NotesTargetIdentity;
use crate::ProductionDispatchFuture;
use crate::ProductionDispatchRequest;
use crate::ProductionOutboxTarget;
use crate::ProductionTerminalObservation;
use crate::ProductionTerminalObservationFuture;
use crate::notes_operation_intent;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;

// The current writer keeps its settlement helpers private. Enter through the
// typed observer API so this fixture reaches the unchanged Notes validation
// and original SQLite settlement without widening production visibility.
struct CancellationObserver {
    destination: String,
    operation: String,
    receipt: String,
}

impl ProductionOutboxTarget for CancellationObserver {
    fn dispatch<'a>(&'a self, _request: ProductionDispatchRequest) -> ProductionDispatchFuture<'a> {
        panic!("Notes recovery must never dispatch an effect")
    }
}

impl FinalUseProductionOutboxTarget for CancellationObserver {
    fn destination_id(&self) -> &str {
        &self.destination
    }

    fn observe_terminal<'a>(
        &'a self,
        request: &'a ProductionDispatchRequest,
    ) -> ProductionTerminalObservationFuture<'a> {
        Box::pin(async move {
            if request.occurrence_key == self.operation {
                assert_eq!(request.topic, crate::NOTES_FENCE_TOPIC_V1);
                ProductionTerminalObservation::Applied {
                    receipt: self.receipt.clone(),
                }
            } else {
                // The original replacement remains unknown until the separate
                // committed fence is explicitly used to settle it below.
                ProductionTerminalObservation::Unavailable {
                    reason: "fixture only observes its exact cancellation".to_string(),
                }
            }
        })
    }
}

async fn reconcile_cancellation(
    writer: &ProductionDurableWriter,
    cancellation: &str,
    destination: &str,
    receipt: &str,
) -> Result<usize, crate::ProductionWriterError> {
    let observer = CancellationObserver {
        destination: destination.to_owned(),
        operation: cancellation.to_owned(),
        receipt: receipt.to_owned(),
    };
    // The destination has exactly the original and its cancellation. Metadata
    // retirement retains the trait's unavailable default; no target ACK is made.
    writer.reconcile_target_batch(&observer, /*limit*/ 2).await
}

struct Cancellation {
    original: String,
    cancellation: String,
    identity: NotesTargetIdentity,
    original_payload: String,
    cancellation_payload: String,
    receipt: String,
}

async fn prepared_cancellation(writer: &ProductionDurableWriter) -> Cancellation {
    let golden: serde_json::Value =
        serde_json::from_str(include_str!("../tests/fixtures/notes-target-v1.json")).unwrap();
    let payload = golden["request_utf8"].as_str().unwrap().to_owned();
    let request: serde_json::Value = serde_json::from_str(&payload).unwrap();
    let identity: NotesTargetIdentity = serde_json::from_value(request["target"].clone()).unwrap();
    let intent = notes_operation_intent(
        &identity,
        &payload,
        StableId::new(writer.owner_agent_id().as_str()).unwrap(),
        Generation::new(1).unwrap(),
    )
    .unwrap();
    let original = writer
        .prepare_operation(intent, crate::NOTES_REPLACE_TOPIC_V1, payload.clone())
        .await
        .unwrap()
        .occurrence_key;
    writer
        .mark_indeterminate(&original, "fixture original reply lost")
        .await
        .unwrap();
    let cancellation = writer
        .prepare_notes_cancellation(&original, "managed-notes-cancel")
        .await
        .unwrap()
        .occurrence_key;
    let retained = writer
        .retained_operation(&cancellation)
        .await
        .unwrap()
        .unwrap();
    assert_eq!(retained.topic, crate::NOTES_FENCE_TOPIC_V1);
    let revision = request["expected_revision"].as_u64().unwrap();
    let receipt = serde_json::json!({
        "schema_version": 1,
        "target": identity,
        "operation_id": cancellation,
        "payload_sha256": Sha256Digest::for_bytes(retained.payload_json.as_bytes()).as_str(),
        "result": {
            "status": "fenced",
            "original_operation_id": original,
            "original_payload_sha256": Sha256Digest::for_bytes(payload.as_bytes()).as_str(),
            "previous_revision": revision,
            "revision": revision + 1,
            "text_sha256": Sha256Digest::for_bytes(b"").as_str()
        }
    })
    .to_string();
    Cancellation {
        original,
        cancellation,
        identity,
        original_payload: payload,
        cancellation_payload: retained.payload_json,
        receipt,
    }
}

#[tokio::test]
async fn managed_notes_fence_requires_exact_committed_cancellation_before_source_settlement() {
    let fixture = ManagedFixture::new()
        .await
        .expect("managed checkpoint fixture");
    let prepared = prepared_cancellation(&fixture.writer).await;
    let rejected = fixture
        .writer
        .settle_notes_original_from_fence(&prepared.original, &prepared.cancellation)
        .await
        .expect_err("an uncommitted cancellation must not settle the original");
    assert!(
        matches!(
            &rejected,
            ProductionWriterError::Local(LocalLeaseOutboxError::IllegalTransition(reason))
                if reason == "Notes fence source states do not permit original settlement"
        ),
        "actual pre-commit rejection: {rejected:?}"
    );
    fixture
        .writer
        .mark_indeterminate(&prepared.cancellation, "fixture fence reply lost")
        .await
        .unwrap();

    for outcome in [
        LocalReconcileOutcome::Committed,
        LocalReconcileOutcome::Rejected,
    ] {
        assert!(matches!(
            fixture.writer.reconcile(&prepared.cancellation, outcome).await,
            Err(ProductionWriterError::Local(LocalLeaseOutboxError::AccessDenied(reason)))
                if reason == "Notes terminal settlement requires the original observation owner"
        ));
        assert!(
            !fixture.store.commit_gate.is_fenced(),
            "a known denial must await actual SQLite rollback and acknowledge that settlement"
        );
        assert_eq!(
            fixture.writer.status(&prepared.cancellation).await.unwrap(),
            LocalOutcomeState::Indeterminate
        );
    }
    let mut wrong: serde_json::Value = serde_json::from_str(&prepared.receipt).unwrap();
    wrong["result"]["original_payload_sha256"] = serde_json::Value::String(
        Sha256Digest::for_bytes(b"wrong original")
            .as_str()
            .to_string(),
    );
    assert!(matches!(
        reconcile_cancellation(
            &fixture.writer,
            &prepared.cancellation,
            &prepared.identity.destination_id(),
            &wrong.to_string(),
        )
        .await,
        Err(ProductionWriterError::Invalid(_))
    ));
    assert_eq!(
        fixture.writer.status(&prepared.cancellation).await.unwrap(),
        LocalOutcomeState::Indeterminate
    );

    assert_eq!(
        reconcile_cancellation(
            &fixture.writer,
            &prepared.cancellation,
            &prepared.identity.destination_id(),
            &prepared.receipt,
        )
        .await
        .unwrap(),
        1
    );
    let terminal: (String, String, i64) = sqlx::query_as(
        "SELECT event_id, event_sha256, event_sequence FROM cognitive_local_events
         WHERE lease_id = ? AND occurrence_key = ? AND event_kind = 'reconcile_committed'",
    )
    .bind(fixture.writer.lease_id())
    .bind(&prepared.cancellation)
    .fetch_one(fixture.store.observation_pool())
    .await
    .unwrap();
    let settled = fixture
        .writer
        .settle_notes_original_from_fence(&prepared.original, &prepared.cancellation)
        .await
        .unwrap();
    assert_eq!(settled.state, LocalOutcomeState::Rejected);
    assert!(!settled.external_effect);
    assert_eq!(
        fixture
            .writer
            .retained_notes_terminal_receipt(&prepared.original)
            .await
            .unwrap(),
        None,
        "source exclusion is not an invented application receipt"
    );
    let source: (String, i64) = sqlx::query_as(
        "SELECT payload_json, event_sequence FROM cognitive_local_events
         WHERE lease_id = ? AND occurrence_key = ? AND event_kind = 'notes_fence_excluded'",
    )
    .bind(fixture.writer.lease_id())
    .bind(&prepared.original)
    .fetch_one(fixture.store.observation_pool())
    .await
    .unwrap();
    let source_json: serde_json::Value = serde_json::from_str(&source.0).unwrap();
    assert_eq!(source_json["cancellation_terminal_event_id"], terminal.0);
    assert_eq!(
        source_json["cancellation_terminal_event_sha256"],
        terminal.1
    );
    assert_eq!(
        source_json["original_payload_sha256"],
        Sha256Digest::for_bytes(prepared.original_payload.as_bytes()).as_str()
    );
    assert_eq!(
        source_json["cancellation_payload_sha256"],
        Sha256Digest::for_bytes(prepared.cancellation_payload.as_bytes()).as_str()
    );
    assert!(terminal.2 < source.1);
    assert!(source_json.get("status").is_none());
    assert!(!fixture.store.commit_gate.is_fenced());
}

#[tokio::test]
async fn managed_notes_reconciliation_cancelled_before_commit_fences_every_clone() {
    let fixture = ManagedFixture::new()
        .await
        .expect("managed checkpoint fixture");
    let prepared = prepared_cancellation(&fixture.writer).await;
    fixture
        .writer
        .mark_indeterminate(&prepared.cancellation, "fixture fence reply lost")
        .await
        .unwrap();
    let mut prior_connection = fixture.store.pool.acquire().await.unwrap();
    let arrived = Arc::new(Notify::new());
    let release = Arc::new(Notify::new());
    let writer = fixture.writer.clone();
    let cancellation = prepared.cancellation.clone();
    let destination = prepared.identity.destination_id();
    let receipt = prepared.receipt.clone();
    let pause = (arrived.clone(), release);
    let task = tokio::spawn(async move {
        crate::local_lease_outbox::NOTES_RECONCILIATION_SQL_SETTLEMENT_PAUSE
            .scope(pause, async move {
                reconcile_cancellation(&writer, &cancellation, &destination, &receipt).await
            })
            .await
    });
    tokio::time::timeout(Duration::from_secs(5), arrived.notified())
        .await
        .unwrap();
    // This is the actual SQLite transaction after INSERT and before COMMIT.
    // The cancellation must fence before SQLx drops its owned transaction.
    task.abort();
    assert!(task.await.unwrap_err().is_cancelled());
    assert!(fixture.store.commit_gate.is_fenced());
    assert!(!fixture.store.commit_gate.commit_allowed());
    let retained: i64 = sqlx::query_scalar(
        "SELECT COUNT(*) FROM cognitive_local_events
         WHERE occurrence_key = ? AND event_kind = 'reconcile_committed'",
    )
    .bind(&prepared.cancellation)
    .fetch_one(fixture.store.observation_pool())
    .await
    .unwrap();
    assert_eq!(retained, 0);
    assert_eq!(
        fixture.writer.status(&prepared.cancellation).await.unwrap(),
        LocalOutcomeState::Indeterminate
    );

    // Wait for real queued rollback to release the writer lock, so the next
    // write failures cannot be explained by an outstanding writer transaction.
    let drained = fixture
        .store
        .pool
        .begin_with("BEGIN IMMEDIATE")
        .await
        .unwrap();
    drained.rollback().await.unwrap();

    // A delayed coordinator permission update cannot reset the irreversible fence.
    fixture.store.commit_gate.allow_dirty_commits();
    assert!(fixture.store.commit_gate.is_fenced());
    assert!(!fixture.store.commit_gate.commit_allowed());
    let clone = fixture.store.clone();
    let mut later_connection = clone.pool.acquire().await.unwrap();
    for connection in [&mut prior_connection, &mut later_connection] {
        assert!(
            sqlx::query("CREATE TABLE notes_cancel_unknown_probe (value INTEGER)")
                .execute(&mut **connection)
                .await
                .is_err()
        );
    }
    assert!(
        fixture
            .writer
            .admit("after-notes-cancel", "test", "{}")
            .await
            .is_err()
    );
    assert!(
        fixture
            .writer
            .settle_notes_original_from_fence(&prepared.original, &prepared.cancellation,)
            .await
            .is_err()
    );
}
