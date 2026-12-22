//! A protected publication reply and actual SQLite settlement are independent.

use super::*;
use crate::production_writer::owner_publication::CURRENT_ACK_SETTLEMENT_PAUSE;
use pretty_assertions::assert_eq;

#[tokio::test]
async fn current_ack_cancelled_after_protocol_ack_fences_unknown_sql_settlement() {
    let fixture = ManagedFixture::new()
        .await
        .expect("managed checkpoint fixture");
    let before = fixture.store.recovery_anchor().await.unwrap();
    let arrived = Arc::new(Notify::new());
    let release = Arc::new(Notify::new());
    let writer = fixture.writer.clone();
    let task = tokio::spawn(
        CURRENT_ACK_SETTLEMENT_PAUSE.scope((arrived.clone(), release), async move {
            writer.acknowledge_current().await
        }),
    );
    tokio::time::timeout(Duration::from_secs(5), arrived.notified())
        .await
        .unwrap();
    assert_eq!(
        fixture.peer.receipt.lock().unwrap().head.phase,
        CognitiveCheckpointPhase::Current
    );
    assert_eq!(fixture.store.recovery_anchor().await.unwrap(), before);
    assert!(!fixture.writer.checkpoint_fenced());

    // The real protocol returned successfully, but the real SQLite transaction
    // is still owned by this task. Cancelling now queues rollback without an ACK.
    task.abort();
    assert!(task.await.unwrap_err().is_cancelled());
    assert!(fixture.writer.checkpoint_fenced());
    assert!(!fixture.store.commit_gate.commit_allowed());
    assert!(matches!(
        fixture.writer.verify_current_authority().await,
        Err(ProductionWriterError::CheckpointFenced)
    ));
    assert!(
        fixture
            .writer
            .admit("after-cancelled-current-settlement", "test", "{}")
            .await
            .is_err()
    );
    assert_eq!(fixture.store.recovery_anchor().await.unwrap(), before);
}

#[tokio::test]
async fn current_ack_settles_actual_rollback_before_subsequent_guarded_write() {
    let fixture = ManagedFixture::new()
        .await
        .expect("managed checkpoint fixture");
    let before = fixture.store.recovery_anchor().await.unwrap();
    let arrived = Arc::new(Notify::new());
    let release = Arc::new(Notify::new());
    let writer = fixture.writer.clone();
    let task = tokio::spawn(
        CURRENT_ACK_SETTLEMENT_PAUSE.scope((arrived.clone(), release.clone()), async move {
            writer.acknowledge_current().await
        }),
    );
    tokio::time::timeout(Duration::from_secs(5), arrived.notified())
        .await
        .unwrap();
    assert_eq!(
        fixture.peer.receipt.lock().unwrap().head.phase,
        CognitiveCheckpointPhase::Current
    );
    assert!(!fixture.writer.checkpoint_fenced());

    release.notify_one();
    tokio::time::timeout(Duration::from_secs(5), task)
        .await
        .unwrap()
        .unwrap()
        .unwrap();
    assert!(!fixture.writer.checkpoint_fenced());
    assert!(!fixture.store.commit_gate.commit_allowed());
    assert_eq!(fixture.store.recovery_anchor().await.unwrap(), before);
    fixture.writer.verify_current_authority().await.unwrap();
    fixture
        .writer
        .admit("after-settled-current", "test", "{}")
        .await
        .unwrap();
    assert_eq!(
        fixture.peer.receipt.lock().unwrap().head.phase,
        CognitiveCheckpointPhase::Dirty
    );
    assert_ne!(fixture.store.recovery_anchor().await.unwrap(), before);
    assert!(!fixture.writer.checkpoint_fenced());
}
