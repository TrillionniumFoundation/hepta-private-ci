//! Actual SQLite locking for the same managed owner; no protected-host fixture
//! claim is used as evidence that SQLite excluded a competing transaction.

use super::*;
use pretty_assertions::assert_eq;

#[tokio::test]
async fn protected_checkpoint_barrier_excludes_writers_without_dirtying_current() {
    let fixture = ManagedFixture::new()
        .await
        .expect("original fixture initialization");
    fixture
        .sender()
        .expect("original sender capability")
        .acknowledge_owner_cut()
        .await
        .unwrap();
    let before = fixture.peer.receipt.lock().unwrap().clone();
    let mut barrier = fixture.store.begin_checkpoint_barrier().await.unwrap();
    assert_eq!(
        crate::cognitive_store::capture_recovery_anchor(
            &mut barrier,
            fixture.writer.owner_agent_id()
        )
        .await
        .unwrap(),
        before.head.last_current
    );
    for statement in [
        "CREATE TABLE checkpoint_forbidden_write(v INTEGER)",
        "DELETE FROM cognitive_meta",
    ] {
        let error = sqlx::query(statement)
            .execute(&mut *barrier)
            .await
            .unwrap_err();
        assert_eq!(
            error.as_database_error().unwrap().code().as_deref(),
            Some("8"),
            "lock-only observations must reject write statements"
        );
    }
    assert_eq!(*fixture.peer.receipt.lock().unwrap(), before);

    // A normal original-owner checkout may now mark Dirty. With zero SQLite
    // busy timeout this proves real exclusion, not merely slow task scheduling.
    let mut competitor = fixture.store.pool.acquire().await.unwrap();
    competitor.close_on_drop();
    sqlx::query("PRAGMA busy_timeout=0")
        .execute(&mut *competitor)
        .await
        .unwrap();
    let error = sqlx::query("BEGIN IMMEDIATE")
        .execute(&mut *competitor)
        .await
        .unwrap_err();
    assert_eq!(
        error.as_database_error().unwrap().code().as_deref(),
        Some("5"),
        "the actual writer lock must return SQLITE_BUSY before barrier release"
    );
    barrier.rollback().await.unwrap();
    sqlx::query("BEGIN IMMEDIATE")
        .execute(&mut *competitor)
        .await
        .unwrap();
    sqlx::query("ROLLBACK")
        .execute(&mut *competitor)
        .await
        .unwrap();
    assert_eq!(
        fixture.store.recovery_anchor().await.unwrap(),
        before.head.last_current
    );
}

#[tokio::test]
async fn protected_checkpoint_barrier_cancelled_acquisition_cannot_return_write_mode() {
    let fixture = ManagedFixture::new()
        .await
        .expect("original fixture initialization");
    let blocking = fixture
        .store
        .pool
        .begin_with("BEGIN IMMEDIATE")
        .await
        .unwrap();
    let store = fixture.store.clone();
    let mut acquiring = tokio::spawn(async move { store.begin_checkpoint_barrier().await });
    assert!(
        tokio::time::timeout(Duration::from_millis(/*millis*/ 20), &mut acquiring)
            .await
            .is_err()
    );
    acquiring.abort();
    assert!(acquiring.await.unwrap_err().is_cancelled());
    blocking.rollback().await.unwrap();
    let mut barrier = tokio::time::timeout(
        Duration::from_secs(/*secs*/ 5),
        fixture.store.begin_checkpoint_barrier(),
    )
    .await
    .unwrap()
    .unwrap();
    let query_only: i64 = sqlx::query_scalar("PRAGMA query_only")
        .fetch_one(&mut *barrier)
        .await
        .unwrap();
    assert_eq!(query_only, 1);
    let error = sqlx::query("CREATE TABLE checkpoint_cancelled_write(v INTEGER)")
        .execute(&mut *barrier)
        .await
        .unwrap_err();
    assert_eq!(
        error.as_database_error().unwrap().code().as_deref(),
        Some("8")
    );
    barrier.rollback().await.unwrap();
    assert!(!fixture.store.commit_gate.is_fenced());
}

#[tokio::test]
async fn protected_checkpoint_barrier_never_commits_even_if_query_only_is_disabled() {
    let fixture = ManagedFixture::new()
        .await
        .expect("original fixture initialization");
    let before = fixture.store.recovery_anchor().await.unwrap();
    let mut barrier = fixture.store.begin_checkpoint_barrier().await.unwrap();
    sqlx::query("PRAGMA query_only=OFF")
        .execute(&mut *barrier)
        .await
        .unwrap();
    sqlx::query("CREATE TABLE checkpoint_forbidden_commit(v INTEGER)")
        .execute(&mut *barrier)
        .await
        .unwrap();
    let error = barrier.commit().await.unwrap_err();
    assert_eq!(
        error.as_database_error().unwrap().code().as_deref(),
        Some("531"),
        "per-connection commit rejection must be independent of owner Dirty permission"
    );
    let count: i64 = sqlx::query_scalar(
        "SELECT count(*) FROM sqlite_schema WHERE name='checkpoint_forbidden_commit'",
    )
    .fetch_one(fixture.store.observation_pool())
    .await
    .unwrap();
    assert_eq!(count, 0);
    assert_eq!(fixture.store.recovery_anchor().await.unwrap(), before);
}

#[tokio::test]
async fn queued_owner_write_refreshes_dirty_after_an_intervening_current_publication() {
    let fixture = ManagedFixture::new()
        .await
        .expect("original fixture initialization");
    let mut barrier = fixture.store.begin_checkpoint_barrier().await.unwrap();
    fixture
        .writer
        .acknowledge_bound_owner_transaction(&mut barrier)
        .await
        .unwrap();
    let before = fixture.peer.receipt.lock().unwrap().clone();

    // Observe the real checkout protocol before republishing Current. The
    // original SQLite barrier keeps this writer's BEGIN IMMEDIATE queued.
    let began_writes = fixture.peer.began_writes.notified();
    tokio::pin!(began_writes);
    began_writes.as_mut().enable();
    let writer = fixture.writer.clone();
    let mutation = tokio::spawn(async move {
        writer
            .admit("queued-after-publication", "fixture", "{}")
            .await
    });
    tokio::time::timeout(Duration::from_secs(/*secs*/ 5), began_writes)
        .await
        .unwrap();
    fixture
        .writer
        .acknowledge_bound_owner_transaction(&mut barrier)
        .await
        .unwrap();
    let published = fixture.peer.receipt.lock().unwrap().clone();
    assert_eq!(published.head.phase, CognitiveCheckpointPhase::Current);
    assert_eq!(published.head.last_current, before.head.last_current);
    assert!(!fixture.store.commit_gate.commit_allowed());
    assert!(!mutation.is_finished());
    barrier.rollback().await.unwrap();

    let admitted = tokio::time::timeout(Duration::from_secs(/*secs*/ 5), mutation)
        .await
        .unwrap()
        .unwrap()
        .unwrap();
    assert!(!admitted.external_effect);
    assert_eq!(
        fixture
            .writer
            .status("queued-after-publication")
            .await
            .unwrap(),
        crate::LocalOutcomeState::Queued
    );
    let dirty = fixture.peer.receipt.lock().unwrap().clone();
    assert_eq!(dirty.head.phase, CognitiveCheckpointPhase::Dirty);
    assert_eq!(dirty.head.last_current, published.head.last_current);
    assert_ne!(
        fixture.store.recovery_anchor().await.unwrap(),
        dirty.head.last_current
    );
    assert!(!fixture.writer.checkpoint_fenced());
}

#[tokio::test]
async fn queued_owner_write_cannot_reopen_after_an_intervening_lost_publication_ack() {
    let fixture = ManagedFixture::new()
        .await
        .expect("original fixture initialization");
    let mut barrier = fixture.store.begin_checkpoint_barrier().await.unwrap();
    fixture
        .writer
        .acknowledge_bound_owner_transaction(&mut barrier)
        .await
        .unwrap();
    let before = fixture.peer.receipt.lock().unwrap().clone();
    let began_writes = fixture.peer.began_writes.notified();
    tokio::pin!(began_writes);
    began_writes.as_mut().enable();
    let writer = fixture.writer.clone();
    let mutation =
        tokio::spawn(async move { writer.admit("queued-after-lost-ack", "fixture", "{}").await });
    tokio::time::timeout(Duration::from_secs(/*secs*/ 5), began_writes)
        .await
        .unwrap();
    fixture
        .peer
        .hold_current_reply
        .store(/*val*/ true, Ordering::SeqCst);
    assert!(
        fixture
            .writer
            .acknowledge_bound_owner_transaction(&mut barrier)
            .await
            .is_err()
    );
    assert!(fixture.writer.checkpoint_fenced());
    barrier.rollback().await.unwrap();
    assert!(
        tokio::time::timeout(Duration::from_secs(/*secs*/ 5), mutation)
            .await
            .unwrap()
            .unwrap()
            .is_err()
    );
    assert_eq!(
        fixture.store.recovery_anchor().await.unwrap(),
        before.head.last_current
    );
    assert!(!fixture.store.commit_gate.commit_allowed());
    assert!(fixture.writer.checkpoint_fenced());
}

#[tokio::test]
async fn queued_objective_retention_refreshes_dirty_after_an_intervening_current_publication() {
    let fixture = ManagedFixture::new()
        .await
        .expect("original fixture initialization");
    let mut barrier = fixture.store.begin_checkpoint_barrier().await.unwrap();
    fixture
        .writer
        .acknowledge_bound_owner_transaction(&mut barrier)
        .await
        .unwrap();
    let before = fixture.peer.receipt.lock().unwrap().clone();
    let began_writes = fixture.peer.began_writes.notified();
    tokio::pin!(began_writes);
    began_writes.as_mut().enable();
    let sender = fixture.sender().expect("original sender capability");
    let retention = tokio::spawn(async move {
        sender
            .retain_before_send(request().expect("valid original fixture input"))
            .await
    });
    tokio::time::timeout(Duration::from_secs(/*secs*/ 5), began_writes)
        .await
        .unwrap();
    fixture
        .writer
        .acknowledge_bound_owner_transaction(&mut barrier)
        .await
        .unwrap();
    assert!(!fixture.store.commit_gate.commit_allowed());
    assert!(!retention.is_finished());
    barrier.rollback().await.unwrap();

    let ticket = tokio::time::timeout(Duration::from_secs(/*secs*/ 5), retention)
        .await
        .unwrap()
        .unwrap()
        .unwrap();
    assert!(ticket.request() == &request().expect("valid original fixture input"));
    let count: i64 = sqlx::query_scalar("SELECT COUNT(*) FROM cognitive_objective_sender_requests")
        .fetch_one(fixture.store.observation_pool())
        .await
        .unwrap();
    assert_eq!(count, 1);
    let retained = fixture.peer.receipt.lock().unwrap().clone();
    assert_eq!(retained.head.phase, CognitiveCheckpointPhase::Current);
    assert_ne!(retained.head.last_current, before.head.last_current);
    assert_eq!(
        fixture.store.recovery_anchor().await.unwrap(),
        retained.head.last_current
    );
    assert!(!fixture.writer.checkpoint_fenced());
}

#[tokio::test]
async fn protected_checkpoint_publication_excludes_queued_checkout_until_both_acks() {
    let fixture = ManagedFixture::new()
        .await
        .expect("original fixture initialization");
    fixture
        .peer
        .hold_prepare_reply
        .store(/*val*/ true, Ordering::SeqCst);
    let sender = fixture.sender().expect("original sender capability");
    let sending = tokio::spawn(async move {
        sender
            .retain_before_send(request().expect("valid original fixture input"))
            .await
    });
    tokio::time::timeout(
        Duration::from_secs(/*secs*/ 2),
        fixture.peer.prepared.notified(),
    )
    .await
    .expect("publication reached the protected Prepare ACK barrier");
    let preparing = fixture.peer.receipt.lock().unwrap().clone();
    assert_eq!(preparing.head.phase, CognitiveCheckpointPhase::Publishing);
    assert!(!fixture.store.commit_gate.commit_allowed());

    // Poll a real coordinator admission to Pending, then cancel it while it
    // is queued. This must not fence the active publication or release its
    // admission interval. No state/transport mutation belongs to this waiter.
    {
        let waiting = fixture.checkpoint.before_checkout();
        tokio::pin!(waiting);
        assert!(futures::poll!(&mut waiting).is_pending());
    }
    assert!(!fixture.store.commit_gate.is_fenced());

    // Exercise the actual SQLite pool's checkout hook as a second waiter.
    let checkout = fixture.store.pool.acquire();
    tokio::pin!(checkout);
    assert!(
        tokio::time::timeout(Duration::from_millis(/*millis*/ 20), &mut checkout)
            .await
            .is_err()
    );
    assert_eq!(
        fixture.peer.commands.lock().unwrap().as_slice(),
        &[
            CognitiveCheckpointCommand::ReadHead,
            CognitiveCheckpointCommand::BeginWrites,
            CognitiveCheckpointCommand::PreparePublication,
        ],
        "no competing BeginWrites or read may interleave the two publication ACKs",
    );

    fixture
        .peer
        .hold_prepare_reply
        .store(/*val*/ false, Ordering::SeqCst);
    fixture.peer.resume_prepare.notify_one();
    let _ticket = tokio::time::timeout(Duration::from_secs(/*secs*/ 2), sending)
        .await
        .unwrap()
        .unwrap()
        .expect("original publication completes");
    let current = fixture.peer.receipt.lock().unwrap().clone();
    assert_eq!(current.head.phase, CognitiveCheckpointPhase::Current);
    assert_eq!(current.head.counter, preparing.head.counter + 1);
    assert!(!fixture.store.commit_gate.commit_allowed());

    let connection = tokio::time::timeout(Duration::from_secs(/*secs*/ 2), &mut checkout)
        .await
        .unwrap()
        .expect("queued original-owner checkout resumes");
    let dirty = fixture.peer.receipt.lock().unwrap().clone();
    assert_eq!(dirty.head.phase, CognitiveCheckpointPhase::Dirty);
    assert_eq!(dirty.head.counter, current.head.counter + 1);
    assert_eq!(dirty.head.last_current, current.head.last_current);
    assert!(fixture.store.commit_gate.commit_allowed());
    assert!(!fixture.store.commit_gate.is_fenced());
    assert_eq!(
        fixture.peer.commands.lock().unwrap().as_slice(),
        &[
            CognitiveCheckpointCommand::ReadHead,
            CognitiveCheckpointCommand::BeginWrites,
            CognitiveCheckpointCommand::PreparePublication,
            CognitiveCheckpointCommand::CommitPublication,
            CognitiveCheckpointCommand::BeginWrites,
        ],
    );
    drop(connection);
}

#[tokio::test]
async fn protected_checkpoint_cancelled_publication_fences_before_queued_checkout_enters() {
    let fixture = ManagedFixture::new()
        .await
        .expect("original fixture initialization");
    fixture
        .peer
        .hold_prepare_reply
        .store(/*val*/ true, Ordering::SeqCst);
    let sender = fixture.sender().expect("original sender capability");
    let sending = tokio::spawn(async move {
        sender
            .retain_before_send(request().expect("valid original fixture input"))
            .await
    });
    tokio::time::timeout(
        Duration::from_secs(/*secs*/ 2),
        fixture.peer.prepared.notified(),
    )
    .await
    .expect("protected Prepare transition reached");
    let checkout = fixture.store.pool.acquire();
    tokio::pin!(checkout);
    assert!(
        tokio::time::timeout(Duration::from_millis(/*millis*/ 20), &mut checkout)
            .await
            .is_err()
    );
    sending.abort();
    assert!(matches!(sending.await, Err(error) if error.is_cancelled()));
    let mut connection = tokio::time::timeout(Duration::from_secs(/*secs*/ 2), &mut checkout)
        .await
        .unwrap()
        .expect("fenced owner still permits inspection");
    assert!(fixture.store.commit_gate.is_fenced());
    assert!(!fixture.store.commit_gate.commit_allowed());
    assert!(
        sqlx::query("CREATE TABLE cancelled_prepare_bypass(v INTEGER)")
            .execute(&mut *connection)
            .await
            .is_err()
    );
    assert_eq!(
        fixture.peer.commands.lock().unwrap().as_slice(),
        &[
            CognitiveCheckpointCommand::ReadHead,
            CognitiveCheckpointCommand::BeginWrites,
            CognitiveCheckpointCommand::PreparePublication,
        ],
        "cancellation must not let the queued checkout begin a fresh transition",
    );
    assert_eq!(
        fixture.peer.receipt.lock().unwrap().head.phase,
        CognitiveCheckpointPhase::Publishing
    );
}
