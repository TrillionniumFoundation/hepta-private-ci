//! Objective observation and send admission retain the original complete owner audit.

use super::test_support::*;
use super::*;
use crate::LocalLeaseOutboxError;
use pretty_assertions::assert_eq;

#[tokio::test]
async fn corrupt_local_child_chain_cannot_supply_objective_observation_or_send_permission()
-> Result<(), Box<dyn std::error::Error + Send + Sync>> {
    for (remove_guard, corrupt_payload) in [
        (
            "DROP TRIGGER cognitive_local_events_no_update",
            "UPDATE cognitive_local_events SET payload_json = ? WHERE lease_id = ?",
        ),
        (
            "DROP TRIGGER cognitive_local_outbox_no_update",
            "UPDATE cognitive_local_outbox SET payload_json = ? WHERE lease_id = ?",
        ),
    ] {
        let fixture = Fixture::new().await;
        fixture
            .writer
            .admit("objective-owner-ledger", "fixture", "{\"original\":true}")
            .await?;
        let sender = fixture.sender();
        let original = request();
        let ticket = sender.retain_before_send(original.clone()).await?;
        assert!(sender.retained_owner_requests().await? == vec![original.clone()]);
        assert!(sender.snapshot(&ticket).await?.observations.is_empty());

        let counts_sql = "SELECT
            (SELECT COUNT(*) FROM cognitive_local_leases),
            (SELECT COUNT(*) FROM cognitive_local_events),
            (SELECT COUNT(*) FROM cognitive_local_outbox),
            (SELECT COUNT(*) FROM cognitive_objective_sender_requests),
            (SELECT COUNT(*) FROM cognitive_objective_sender_events)";
        let before: (i64, i64, i64, i64, i64) = sqlx::query_as(counts_sql)
            .fetch_one(&fixture.store.pool)
            .await?;
        let acknowledged = fixture
            .checkpoint
            .seen
            .lock()
            .map_err(|_| std::io::Error::other("checkpoint record lock poisoned"))?
            .len();

        // Use the existing local-journal corruption fixture mechanism on the
        // real SQLite file. Production immutable guards are not changed.
        sqlx::query(remove_guard)
            .execute(&fixture.store.pool)
            .await?;
        let changed = sqlx::query(corrupt_payload)
            .bind("{\"corrupted\":true}")
            .bind(LEASE)
            .execute(&fixture.store.pool)
            .await?;
        assert_eq!(changed.rows_affected(), 1);

        // The lease is still active and authentic. Its hot path does not
        // replace the complete child-ledger audit in the observation snapshot.
        fixture.writer.verify_current_authority().await?;
        assert!(!fixture.writer.checkpoint_fenced());
        assert!(matches!(
            sender.retained_owner_requests().await,
            Err(ObjectiveSenderError::Writer(ProductionWriterError::Local(
                LocalLeaseOutboxError::Corrupt(_)
            )))
        ));
        assert!(matches!(
            sender.recover_pending(original.clone()).await,
            Err(ObjectiveSenderError::Writer(ProductionWriterError::Local(
                LocalLeaseOutboxError::Corrupt(_)
            )))
        ));
        assert!(matches!(
            sender
                .retained_page(ObjectiveSenderRetainedPosition::Beginning)
                .await,
            Err(ObjectiveSenderError::Writer(ProductionWriterError::Local(
                LocalLeaseOutboxError::Corrupt(_)
            )))
        ));
        assert!(matches!(
            sender
                .retained_request_for_run(&original.identity().run_id)
                .await,
            Err(ObjectiveSenderError::Writer(ProductionWriterError::Local(
                LocalLeaseOutboxError::Corrupt(_)
            )))
        ));
        assert!(matches!(
            sender.snapshot(&ticket).await,
            Err(ObjectiveSenderError::Writer(ProductionWriterError::Local(
                LocalLeaseOutboxError::Corrupt(_)
            )))
        ));
        assert!(matches!(
            sender.mark_send_started(&ticket).await,
            Err(ObjectiveSenderError::Writer(ProductionWriterError::Local(
                LocalLeaseOutboxError::Corrupt(_)
            )))
        ));
        assert!(matches!(
            sender.mark_send_started(&ticket).await,
            Err(ObjectiveSenderError::SendPermissionUnavailable)
        ));

        // The current checkpoint helper must validate the same complete
        // owner before it invokes the independent acknowledgement callback.
        assert!(matches!(
            sender.snapshot_acknowledged(&ticket).await,
            Err(ObjectiveSenderError::Writer(ProductionWriterError::Local(
                LocalLeaseOutboxError::Corrupt(_)
            )))
        ));
        assert!(fixture.writer.checkpoint_fenced());
        let after: (i64, i64, i64, i64, i64) = sqlx::query_as(counts_sql)
            .fetch_one(fixture.store.observation_pool())
            .await?;
        assert_eq!(after, before);
        assert_eq!(
            fixture
                .checkpoint
                .seen
                .lock()
                .map_err(|_| std::io::Error::other("checkpoint record lock poisoned"))?
                .len(),
            acknowledged
        );
        drop(ticket);
        drop(sender);
        fixture.store.clone().close().await;
    }
    Ok(())
}
