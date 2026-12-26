//! Original complete-ledger checks at publication and retirement boundaries.
//! The protocol peer is the existing fixture; all source writes use real SQLite.

use super::*;
use crate::LocalLeaseOutboxError;
use pretty_assertions::assert_eq;
use pretty_assertions::assert_ne;

type TestResult = Result<(), Box<dyn std::error::Error>>;

#[tokio::test]
async fn retirement_ack_revalidates_the_complete_ledger_before_source_commit() -> TestResult {
    let fixture = ManagedFixture::new().await;
    let (operation, target) = prepared_notes(&fixture.writer, fixture.peer.clone()).await;
    let request = fixture
        .writer
        .reconciliation_request(&operation, target.destination_id())
        .await?;
    fixture
        .writer
        .settle_notes_terminal(
            &request,
            &target.receipt,
            crate::LocalReconcileOutcome::Committed,
        )
        .await?;
    // A real AFTER INSERT trigger appends a physically valid but logically
    // invalid journal row inside the same source ACK transaction.
    sqlx::query(
        "CREATE TRIGGER retirement_ack_complete_ledger_probe
         AFTER INSERT ON cognitive_local_events
         WHEN NEW.event_kind = 'retirement_acknowledged'
         BEGIN
           INSERT INTO cognitive_local_events (
             lease_id, event_sequence, event_id, occurrence_key, owner_agent_id,
             generation, fencing_token, event_kind, payload_json, payload_sha256,
             previous_sha256, event_sha256, recorded_at_unix_seconds
           ) VALUES (
             NEW.lease_id, NEW.event_sequence + 1, NEW.event_id || '-late',
             NEW.occurrence_key, NEW.owner_agent_id, NEW.generation,
             NEW.fencing_token, 'reconcile_still_indeterminate',
             NEW.payload_json, NEW.payload_sha256, NEW.event_sha256,
             NEW.event_sha256, NEW.recorded_at_unix_seconds
           );
         END",
    )
    .execute(&fixture.store.pool)
    .await?;
    fixture.writer.acknowledge_current().await?;
    let before = fixture.store.recovery_anchor().await?;
    let before_count: i64 =
        sqlx::query_scalar("SELECT COUNT(*) FROM cognitive_local_events WHERE lease_id = ?")
            .bind(fixture.writer.lease_id())
            .fetch_one(fixture.store.observation_pool())
            .await?;

    let rejected = fixture
        .writer
        .retire_notes_receipt(target.as_ref(), &operation)
        .await;
    assert!(matches!(
        rejected,
        Err(ProductionWriterError::Local(
            LocalLeaseOutboxError::Corrupt(_)
        ))
    ));
    assert_eq!(target.retirements.load(Ordering::SeqCst), 1);
    let after_count: i64 =
        sqlx::query_scalar("SELECT COUNT(*) FROM cognitive_local_events WHERE lease_id = ?")
            .bind(fixture.writer.lease_id())
            .fetch_one(fixture.store.observation_pool())
            .await?;
    assert_eq!(after_count, before_count);
    let recorded: i64 = sqlx::query_scalar(
        "SELECT COUNT(*) FROM cognitive_local_events
         WHERE lease_id = ? AND event_kind = 'retirement_acknowledged'",
    )
    .bind(fixture.writer.lease_id())
    .fetch_one(fixture.store.observation_pool())
    .await?;
    assert_eq!(recorded, 0);
    assert_eq!(fixture.store.recovery_anchor().await?, before);
    assert!(
        fixture
            .writer
            .retained_notes_retirement_ack(&operation)
            .await
            .is_err()
    );

    // The rollback removed both rows. Acknowledge the real unchanged cut,
    // then remove only this fault trigger and retry the same metadata receipt.
    fixture.writer.acknowledge_current().await?;
    assert!(
        !fixture
            .writer
            .retained_notes_retirement_ack(&operation)
            .await?
    );
    sqlx::query("DROP TRIGGER retirement_ack_complete_ledger_probe")
        .execute(&fixture.store.pool)
        .await?;
    fixture
        .writer
        .retire_notes_receipt(target.as_ref(), &operation)
        .await?;
    assert!(
        fixture
            .writer
            .retained_notes_retirement_ack(&operation)
            .await?
    );
    assert_eq!(target.retirements.load(Ordering::SeqCst), 2);
    assert_eq!(
        fixture.writer.status(&operation).await?,
        LocalOutcomeState::Committed
    );
    let recorded: i64 = sqlx::query_scalar(
        "SELECT COUNT(*) FROM cognitive_local_events
         WHERE lease_id = ? AND event_kind = 'retirement_acknowledged'",
    )
    .bind(fixture.writer.lease_id())
    .fetch_one(fixture.store.observation_pool())
    .await?;
    assert_eq!(recorded, 1);
    Ok(())
}

#[tokio::test]
async fn current_publication_rejects_a_physically_readable_invalid_ledger() -> TestResult {
    let fixture = ManagedFixture::new().await;
    let (operation, _target) = prepared_notes(&fixture.writer, fixture.peer.clone()).await;
    let valid = fixture.store.recovery_anchor().await?;
    let inserted = sqlx::query(
        "INSERT INTO cognitive_local_events (
           lease_id, event_sequence, event_id, occurrence_key, owner_agent_id,
           generation, fencing_token, event_kind, payload_json, payload_sha256,
           previous_sha256, event_sha256, recorded_at_unix_seconds
         )
         SELECT lease_id, event_sequence + 1, event_id || '-invalid',
                occurrence_key, owner_agent_id, generation, fencing_token,
                'reconcile_still_indeterminate', payload_json, payload_sha256,
                event_sha256, event_sha256, recorded_at_unix_seconds
         FROM cognitive_local_events
         WHERE lease_id = ? AND occurrence_key = ?
         ORDER BY event_sequence DESC LIMIT 1",
    )
    .bind(fixture.writer.lease_id())
    .bind(&operation)
    .execute(&fixture.store.pool)
    .await?;
    assert_eq!(inserted.rows_affected(), 1);
    // Capturing bytes and validating the current lease are not substitutes for
    // checking the complete event/outbox/operation chains in the locked cut.
    fixture.writer.verify_authority().await?;
    let captured = fixture.store.recovery_anchor().await?;
    assert_ne!(captured, valid);
    let before_receipt = fixture.peer.receipt.lock().unwrap().clone();
    let before_commands = fixture.peer.commands.lock().unwrap().clone();

    assert!(matches!(
        fixture.writer.acknowledge_current().await,
        Err(ProductionWriterError::Local(
            LocalLeaseOutboxError::Corrupt(_)
        ))
    ));
    assert_eq!(*fixture.peer.receipt.lock().unwrap(), before_receipt);
    assert_eq!(*fixture.peer.commands.lock().unwrap(), before_commands);
    assert_eq!(fixture.store.recovery_anchor().await?, captured);
    Ok(())
}

#[tokio::test]
async fn protected_reads_recheck_a_pool_fence_after_the_actual_rollback_window() -> TestResult {
    for read_ack in [false, true] {
        let fixture = ManagedFixture::new().await;
        let (operation, target) = prepared_notes(&fixture.writer, fixture.peer.clone()).await;
        assert_eq!(
            fixture
                .writer
                .reconcile_target_batch(target.as_ref(), /*limit*/ 1)
                .await?,
            1
        );
        assert!(
            fixture
                .writer
                .retained_notes_retirement_ack(&operation)
                .await?
        );
        let before = fixture.peer.receipt.lock().unwrap().clone();
        let cut = fixture.store.recovery_anchor().await?;
        let arrived = Arc::new(Notify::new());
        let release = Arc::new(Notify::new());
        let writer = fixture.writer.clone();
        let task = tokio::spawn(
            crate::production_writer::checkpoint_observation::PROTECTED_READ_SETTLEMENT_PAUSE
                .scope((arrived.clone(), release.clone()), async move {
                    if read_ack {
                        writer
                            .retained_notes_retirement_ack(&operation)
                            .await
                            .map(|_| ())
                    } else {
                        writer.observed_current_owner_receipt().await.map(|_| ())
                    }
                }),
        );
        tokio::time::timeout(Duration::from_secs(5), arrived.notified()).await?;
        // The public read has already observed Current under the actual SQLite
        // barrier. An unacknowledged protocol attempt fences this same pool
        // while the read still has to await its real rollback acknowledgement.
        drop(fixture.store.commit_gate.checkpoint_attempt());
        assert!(fixture.writer.checkpoint_fenced());
        release.notify_one();
        let result = tokio::time::timeout(Duration::from_secs(5), task).await??;
        assert!(matches!(
            result,
            Err(ProductionWriterError::CheckpointFenced)
        ));
        assert_eq!(*fixture.peer.receipt.lock().unwrap(), before);
        assert_eq!(fixture.store.recovery_anchor().await?, cut);
        assert!(
            fixture
                .writer
                .admit("after-protected-read-fence", "fixture", "{}")
                .await
                .is_err()
        );
    }
    Ok(())
}
