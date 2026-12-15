//! Real owner/read-only SQLite and subprocess regressions. Protected receipt
//! bytes are explicit test-host fixtures, not a root-service qualification.

use super::*;
use pretty_assertions::assert_eq;

#[tokio::test]
async fn observed_current_receipt_reads_the_peer_without_mutating_or_reopening_writes() {
    let fixture = ManagedFixture::new().await;
    fixture
        .sender()
        .retain_before_send(request())
        .await
        .unwrap();
    let expected = fixture.peer.receipt.lock().unwrap().clone();
    let commands = fixture.peer.commands.lock().unwrap().len();
    let anchor = fixture.writer.recovery_anchor().await.unwrap();
    assert_eq!(expected.head.phase, CognitiveCheckpointPhase::Current);
    assert_eq!(
        fixture.checkpoint.observed_current_receipt().await.unwrap(),
        expected
    );
    assert_eq!(*fixture.peer.receipt.lock().unwrap(), expected);
    assert_eq!(fixture.peer.commands.lock().unwrap().len(), commands + 1);
    assert_eq!(
        fixture.peer.commands.lock().unwrap().last(),
        Some(&CognitiveCheckpointCommand::ReadHead)
    );
    assert_eq!(fixture.writer.recovery_anchor().await.unwrap(), anchor);
    assert!(!fixture.store.commit_gate.commit_allowed());
    assert!(!fixture.writer.checkpoint_fenced());

    // Normal writer entry changes the original peer to Dirty. A cached prior
    // Current must not be exposed as a new authenticated observation.
    fixture
        .writer
        .admit("observed-current-dirty", "fixture", "{}")
        .await
        .unwrap();
    assert_eq!(
        fixture.peer.receipt.lock().unwrap().head.phase,
        CognitiveCheckpointPhase::Dirty
    );
    let commands = fixture.peer.commands.lock().unwrap().len();
    assert!(fixture.checkpoint.observed_current_receipt().await.is_err());
    assert_eq!(fixture.peer.commands.lock().unwrap().len(), commands);
}

#[tokio::test]
async fn observed_current_receipt_rejects_an_actual_changed_head_and_keeps_its_coordinator() {
    let fixture = ManagedFixture::new().await;
    fixture
        .sender()
        .retain_before_send(request())
        .await
        .unwrap();
    let expected = fixture.peer.receipt.lock().unwrap().clone();
    {
        let mut peer = fixture.peer.receipt.lock().unwrap();
        peer.head.counter += 1;
        peer.token = token_for(&peer.head);
    }
    let commands = fixture.peer.commands.lock().unwrap().len();
    assert!(fixture.checkpoint.observed_current_receipt().await.is_err());
    assert_eq!(
        fixture.peer.commands.lock().unwrap().len(),
        commands + 1,
        "must read the actual peer instead of returning the cached receipt"
    );
    *fixture.peer.receipt.lock().unwrap() = expected.clone();
    assert_eq!(
        fixture.checkpoint.observed_current_receipt().await.unwrap(),
        expected,
        "a changed response must not replace the original coordinator receipt"
    );
    assert!(!fixture.store.commit_gate.commit_allowed());
}

async fn poll_without_mutating_current(fixture: &ManagedFixture, ticket: &ObjectiveSenderTicket) {
    let sender = fixture.sender();
    let before = fixture.peer.receipt.lock().unwrap().clone();
    assert_eq!(before.head.phase, CognitiveCheckpointPhase::Current);
    for _ in 0..3 {
        assert!(
            sender
                .retained_page(ObjectiveSenderRetainedPosition::Beginning)
                .await
                .is_ok()
        );
        assert!(sender.snapshot(ticket).await.is_ok());
        assert!(sender.snapshot_acknowledged(ticket).await.is_ok());
        assert!(sender.recover_pending(request()).await.is_ok());
        assert!(fixture.writer.status("observation-status").await.is_ok());
        assert!(
            fixture
                .writer
                .retained_operation("missing-operation")
                .await
                .unwrap()
                .is_none()
        );
        assert_eq!(
            fixture.store.recovery_anchor().await.unwrap(),
            before.head.last_current
        );
    }
    assert_eq!(*fixture.peer.receipt.lock().unwrap(), before);
    assert!(!fixture.store.commit_gate.commit_allowed());
    assert!(!fixture.writer.checkpoint_fenced());
}

#[tokio::test]
async fn protected_checkpoint_read_only_polling_preserves_current_and_rejects_writes() {
    let fixture = ManagedFixture::new().await;
    fixture
        .writer
        .admit("observation-status", "test", "{}")
        .await
        .unwrap();
    let sender = fixture.sender();
    let ticket = sender.retain_before_send(request()).await.unwrap();
    poll_without_mutating_current(&fixture, &ticket).await;
    let before = fixture.peer.receipt.lock().unwrap().clone();
    let mut connections = Vec::new();
    for _ in 0..5 {
        connections.push(fixture.store.observation_pool().acquire().await.unwrap());
    }
    for mut connection in connections {
        // READONLY is an open flag, not a caller promise or mutable PRAGMA.
        sqlx::query("PRAGMA query_only=OFF")
            .execute(&mut *connection)
            .await
            .unwrap();
        sqlx::query("BEGIN IMMEDIATE")
            .execute(&mut *connection)
            .await
            .unwrap();
        assert!(
            sqlx::query("CREATE TABLE observer_write_probe (v INTEGER)")
                .execute(&mut *connection)
                .await
                .is_err()
        );
        sqlx::query("ROLLBACK")
            .execute(&mut *connection)
            .await
            .unwrap();
        connection.close().await.unwrap();
    }
    // Force a replacement; its physical open flags and rejecting commit hook
    // must be installed again before returning it to any observer.
    assert!(
        sqlx::query("CREATE TABLE observer_replacement_probe (v INTEGER)")
            .execute(fixture.store.observation_pool())
            .await
            .is_err()
    );
    assert_eq!(*fixture.peer.receipt.lock().unwrap(), before);
    assert_eq!(
        fixture.store.recovery_anchor().await.unwrap(),
        before.head.last_current
    );
}

#[cfg(unix)]
#[path = "cognitive_checkpoint_observation_crash_tests.rs"]
mod crash;
