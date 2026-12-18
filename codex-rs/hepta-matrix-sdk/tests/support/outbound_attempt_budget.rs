use super::*;
use pretty_assertions::assert_eq;

#[tokio::test]
async fn crashed_last_attempt_is_parked_after_reclaim_without_another_network_request() -> TestResult
{
    let temp = TempDir::new()?;
    let agent_id = agent(FIRST_AGENT)?;
    let agent_layout = layout(&temp, &agent_id)?;
    let store = prepared_store(&agent_layout).await?;
    let original = enqueue_final(&store, &agent_id, /*created_at_ms*/ 10).await?;
    let last_attempt = store
        .claim_outbox(/*now_ms*/ 10, /*lease_ms*/ 20, /*limit*/ 1)
        .await?;
    assert_eq!(last_attempt.len(), 1);
    store.close().await;
    let reopened = MatrixDurableStore::open(&agent_layout, MatrixDurableConfig::default()).await?;
    let transport = FakeTransport::new([Ok(event("$forbidden-extra-put")?)]);
    let authorizer = TestAuthorizer::new()?;
    let config = OutboxDispatchConfig {
        max_attempts: 1,
        claim_limit: 1,
        ..OutboxDispatchConfig::default()
    };
    let stats = dispatch_outbox_once(
        &reopened,
        &transport,
        &authorizer,
        &config,
        &CancellationToken::new(),
        /*now_ms*/ 31,
    )
    .await?;
    assert_eq!(
        (
            stats.claimed,
            stats.indeterminate,
            stats.sent,
            stats.permanent_failure
        ),
        (1, 1, 0, 0)
    );
    assert!(transport.txn_ids()?.is_empty());
    assert_eq!(authorizer.sequence.load(Ordering::SeqCst), 0);
    let unresolved = reopened.pending_outbox(/*limit*/ 10).await?;
    assert_eq!(unresolved.len(), 1);
    assert_eq!(
        (unresolved[0].stable_txn_id.clone(), unresolved[0].attempts),
        (original.stable_txn_id, 2)
    );
    assert_eq!(unresolved[0].state, OutboxState::RetryScheduled);
    assert_eq!(unresolved[0].next_attempt_at_ms, i64::MAX as u64);
    assert!(
        reopened
            .claim_outbox(
                /*now_ms*/ 100_000, /*lease_ms*/ 20, /*limit*/ 1
            )
            .await?
            .is_empty()
    );
    reopened.close().await;
    Ok(())
}
