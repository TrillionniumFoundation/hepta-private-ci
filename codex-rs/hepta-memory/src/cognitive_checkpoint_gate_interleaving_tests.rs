//! Real pool admission, a paused durable Dirty ACK, and cancelled SQLite work.
//! The protocol peer is a fixture; these cases do not qualify a protected service.

use super::*;
use pretty_assertions::assert_eq;
use sqlx::SqlSafeStr;

async fn dirty_ack_and_unknown_settlement(ack_before_settlement: bool) {
    let fixture = ManagedFixture::new()
        .await
        .expect("managed checkpoint fixture");
    // Both handles predate publication of Current. One will retain a real
    // unacknowledged SQLite transaction while a new checkout waits for Dirty.
    let mut prior_connection = fixture.store.pool.acquire().await.unwrap();
    let worker_connection = fixture.store.pool.acquire().await.unwrap();
    fixture.writer.acknowledge_current().await.unwrap();
    let before = fixture.store.recovery_anchor().await.unwrap();
    assert!(!fixture.store.commit_gate.commit_allowed());

    let gate = fixture.store.commit_gate.clone();
    let (ready_tx, ready_rx) = tokio::sync::oneshot::channel();
    let owner_work = tokio::spawn(async move {
        let begin_attempt = gate.transition_attempt();
        let mut transaction =
            sqlx::Transaction::begin(worker_connection, Some("BEGIN IMMEDIATE".into_sql_str()))
                .await
                .unwrap();
        // The settlement guard drops before Transaction queues its rollback.
        let _settlement = begin_attempt;
        sqlx::query("CREATE TABLE checkpoint_unsettled_probe (value INTEGER)")
            .execute(&mut *transaction)
            .await
            .unwrap();
        ready_tx.send(()).unwrap();
        std::future::pending::<()>().await;
    });
    ready_rx.await.unwrap();

    fixture
        .peer
        .hold_dirty_reply
        .store(/*val*/ true, Ordering::SeqCst);
    let store = fixture.store.clone();
    let checkout = tokio::spawn(async move { store.pool.acquire().await });
    fixture.peer.dirty_reply_waiting.notified().await;
    assert_eq!(
        fixture.peer.receipt.lock().unwrap().head.phase,
        CognitiveCheckpointPhase::Dirty,
        "the peer has durably processed BeginWrites, but its ACK is held"
    );

    let mut later_connection;
    if ack_before_settlement {
        fixture.peer.release_dirty_reply.notify_one();
        later_connection = checkout.await.unwrap().unwrap();
        assert!(fixture.store.commit_gate.commit_allowed());
        owner_work.abort();
        assert!(owner_work.await.unwrap_err().is_cancelled());
    } else {
        owner_work.abort();
        assert!(owner_work.await.unwrap_err().is_cancelled());
        assert!(fixture.store.commit_gate.is_fenced());
        fixture.peer.release_dirty_reply.notify_one();
        later_connection = checkout.await.unwrap().unwrap();
    }
    assert!(fixture.store.commit_gate.is_managed());
    assert!(fixture.store.commit_gate.is_fenced());
    assert!(!fixture.store.commit_gate.commit_allowed());

    for connection in [&mut prior_connection, &mut later_connection] {
        let error = sqlx::query("CREATE TABLE checkpoint_after_fence_probe (value INTEGER)")
            .execute(&mut **connection)
            .await
            .unwrap_err();
        assert_eq!(
            error.as_database_error().unwrap().code().as_deref(),
            Some("531"),
            "both pre-existing and late-ACK checkouts must retain the commit hook fence"
        );
        let rows: i64 = sqlx::query_scalar(
            "SELECT COUNT(*) FROM sqlite_master WHERE name IN
             ('checkpoint_unsettled_probe', 'checkpoint_after_fence_probe')",
        )
        .fetch_one(&mut **connection)
        .await
        .unwrap();
        assert_eq!(rows, 0);
    }
    assert_eq!(fixture.store.recovery_anchor().await.unwrap(), before);
    let admission = fixture
        .writer
        .admit("after-unknown-settlement", "fixture", "{}")
        .await;
    assert!(
        matches!(&admission, Err(ProductionWriterError::CheckpointFenced)),
        "fenced writer admission must report CheckpointFenced; observed {admission:?}"
    );
    drop(prior_connection);
    drop(later_connection);
    fixture.store.close().await;
}

#[tokio::test(flavor = "current_thread")]
async fn late_dirty_ack_cannot_reopen_after_unknown_sqlite_settlement() {
    dirty_ack_and_unknown_settlement(/*ack_before_settlement*/ false).await;
}

#[tokio::test(flavor = "current_thread")]
async fn acknowledged_dirty_cannot_survive_later_unknown_sqlite_settlement() {
    dirty_ack_and_unknown_settlement(/*ack_before_settlement*/ true).await;
}

#[tokio::test]
async fn managed_read_only_adapter_cannot_reopen_or_fence_its_owner() {
    let fixture = ManagedFixture::new()
        .await
        .expect("managed checkpoint fixture");
    fixture.writer.acknowledge_current().await.unwrap();
    let before = fixture.peer.receipt.lock().unwrap().clone();
    let view = crate::CognitiveStore::from_read_only_pool(
        fixture.store.observation_pool().clone(),
        fixture.store.owner_agent_id().clone(),
        fixture.store.path().to_path_buf(),
    );
    assert!(matches!(
        view.begin_write_transaction().await,
        Err(crate::CognitiveStoreError::Unavailable(_))
    ));
    let _: i64 = sqlx::query_scalar("SELECT COUNT(*) FROM cognitive_meta")
        .fetch_one(&view.pool)
        .await
        .unwrap();
    assert_eq!(*fixture.peer.receipt.lock().unwrap(), before);
    assert!(!fixture.store.commit_gate.is_fenced());
    assert!(!fixture.store.commit_gate.commit_allowed());
    drop(view);
    fixture
        .writer
        .admit("managed-owner-still-live", "fixture", "{}")
        .await
        .unwrap();
    assert_eq!(
        fixture.peer.receipt.lock().unwrap().head.phase,
        CognitiveCheckpointPhase::Dirty
    );
    assert!(!fixture.store.commit_gate.is_fenced());
}
