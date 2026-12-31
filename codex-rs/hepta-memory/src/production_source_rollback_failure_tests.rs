use super::*;
use pretty_assertions::assert_eq;

#[derive(Clone, Copy, Debug)]
enum SourceEntry {
    Append,
    Outbox,
}

#[tokio::test]
async fn source_writers_retain_original_errors_when_rollback_is_not_acknowledged()
-> Result<(), Box<dyn std::error::Error>> {
    for entry in [SourceEntry::Append, SourceEntry::Outbox] {
        let temp = TempDir::new()?;
        let store = store(&temp).await;
        let owner = store.owner_agent_id().clone();
        // SQLite rolls the transaction back before returning the original
        // insert error. The subsequent explicit rollback cannot be an ACK.
        sqlx::query(
            "CREATE TRIGGER source_force_rollback BEFORE INSERT ON source_ledger
             BEGIN SELECT RAISE(ROLLBACK, 'source rollback probe'); END",
        )
        .execute(&store.pool)
        .await?;
        let operation_id = "operation:source-rollback-failure";
        let (draft, payload) = source_payload(operation_id, b"must not publish");
        let access = CognitiveAccess::agent_private(owner.clone());
        let reason = match entry {
            SourceEntry::Append => match store.append_source(&access, &draft).await {
                Err(CognitiveStoreError::Unavailable(reason)) => reason,
                outcome => return Err(format!("unexpected append outcome: {outcome:?}").into()),
            },
            SourceEntry::Outbox => {
                let target = CognitiveSourceOutboxTarget::new(store.clone(), access.clone())?;
                let intent = operation(
                    &owner,
                    operation_id,
                    &payload,
                    &draft,
                    /*predecessor*/ None,
                );
                match target.dispatch(direct_request(&intent, payload)).await {
                    ProductionTargetOutcome::Indeterminate { reason } => reason,
                    outcome => {
                        return Err(format!("unexpected dispatch outcome: {outcome:?}").into());
                    }
                }
            }
        };
        assert!(
            reason.contains("source rollback probe"),
            "{entry:?} lost the original operation error: {reason}"
        );
        assert!(
            reason.contains("cannot rollback - no transaction is active"),
            "{entry:?} lost the rollback error: {reason}"
        );
        assert!(!store.commit_gate.commit_allowed());
        let source_rows: i64 = sqlx::query_scalar("SELECT COUNT(*) FROM source_ledger")
            .fetch_one(&store.pool)
            .await?;
        assert_eq!(source_rows, 0);
        assert!(matches!(
            store.append_source(&access, &draft).await,
            Err(CognitiveStoreError::Unavailable(_))
        ));
        store.close().await;
    }
    Ok(())
}
