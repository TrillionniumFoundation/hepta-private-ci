use super::*;
use pretty_assertions::assert_eq;

#[tokio::test]
async fn crashed_last_attempt_is_parked_after_reclaim_without_another_network_request() -> TestResult
{
    let authorizer = TestAuthorizer::new()?;
    let temp = TempDir::new()?;
    let agent_id = agent(FIRST_AGENT)?;
    let agent_layout = layout(&temp, &agent_id)?;
    let store = prepared_store(&agent_layout).await?;
    let original = enqueue_final(&store, &agent_id, /*created_at_ms*/ 10).await?;
    let last_attempt = store
        .claim_outbox_fenced(/*now_ms*/ 10, /*lease_ms*/ 20, /*limit*/ 1)
        .await?;
    assert_eq!(last_attempt.len(), 1);
    store.close().await;
    let reopened = MatrixDurableStore::open(&agent_layout, MatrixDurableConfig::default()).await?;
    let transport = FakeTransport::new([Ok(event("$forbidden-extra-put")?)]);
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
    let unresolved = reopened
        .snapshot(/*now_ms*/ 100_000, /*queue_limit*/ 10)
        .await?
        .pending_outbox;
    assert_eq!(unresolved.len(), 1);
    assert_eq!(
        (unresolved[0].state, unresolved[0].next_attempt_at_ms),
        (OutboxState::RetryScheduled, i64::MAX as u64)
    );
    assert_eq!(
        (unresolved[0].stable_txn_id.clone(), unresolved[0].attempts),
        (original.stable_txn_id, 2)
    );
    assert!(
        reopened
            .claim_outbox(
                /*now_ms*/ 100_000, /*lease_ms*/ 20, /*limit*/ 1
            )
            .await?
            .is_empty()
    );
    assert_eq!(
        reopened
            .release_outbox_claim_canceled(&last_attempt[0], /*recorded_at_ms*/ 100_001)
            .await,
        Err(codex_hepta_matrix_store::MatrixDurableError::Conflict)
    );
    reopened.close().await;
    let reopened_again =
        MatrixDurableStore::open(&agent_layout, MatrixDurableConfig::default()).await?;
    assert_eq!(
        reopened_again
            .snapshot(/*now_ms*/ 100_001, /*queue_limit*/ 10)
            .await?
            .pending_outbox,
        unresolved
    );
    assert!(
        reopened_again
            .claim_outbox_fenced(
                /*now_ms*/ 100_001, /*lease_ms*/ 20, /*limit*/ 1
            )
            .await?
            .is_empty()
    );
    reopened_again.close().await;
    Ok(())
}

#[tokio::test]
async fn exhausted_reclaim_preserves_prior_terminal_before_enforcing_budget() -> TestResult {
    let authorizer = TestAuthorizer::new()?;
    let temp = TempDir::new()?;
    let agent_id = agent(FIRST_AGENT)?;
    let agent_layout = layout(&temp, &agent_id)?;
    let store = prepared_store(&agent_layout).await?;
    let original = enqueue_final(&store, &agent_id, /*created_at_ms*/ 10).await?;
    let first = store
        .claim_outbox_fenced(/*now_ms*/ 10, /*lease_ms*/ 20, /*limit*/ 1)
        .await?;
    let first = first.first().ok_or("missing first claim")?;
    store
        .prepare_outbox_dispatch(first.record(), /*now_ms*/ 10)
        .await?;
    // This is the real two-transaction crash boundary: the observed rejection
    // commits before finish_outbox_permanently_rejected settles the queue row.
    let terminal = store
        .record_outbox_transport_rejected(
            &original.stable_txn_id,
            /*expected_attempt*/ 1,
            /*now_ms*/ 11,
        )
        .await?;
    assert_eq!(terminal.state, MatrixDispatchState::Failed);
    store.close().await;

    let reopened = MatrixDurableStore::open(&agent_layout, MatrixDurableConfig::default()).await?;
    let reclaimed = reopened
        .claim_outbox_fenced(/*now_ms*/ 31, /*lease_ms*/ 20, /*limit*/ 1)
        .await?;
    let reclaimed = reclaimed.first().ok_or("missing reclaimed claim")?;
    assert_eq!(reclaimed.record().attempts, 2);
    let before = reopened
        .outbox_for_txn(&original.stable_txn_id)
        .await?
        .ok_or("reclaimed outbox disappeared")?;
    let events_before = reopened
        .dispatch_attempt_events(&original.stable_txn_id)
        .await?;
    assert_eq!(
        reopened
            .park_exhausted_outbox_claim(
                reclaimed, /*max_attempts*/ 1, /*recorded_at_ms*/ 32,
            )
            .await,
        Err(codex_hepta_matrix_store::MatrixDurableError::Conflict)
    );
    assert_eq!(
        reopened.outbox_for_txn(&original.stable_txn_id).await?,
        Some(before)
    );
    assert_eq!(
        reopened
            .dispatch_attempt_events(&original.stable_txn_id)
            .await?,
        events_before
    );
    reopened
        .release_outbox_claim_canceled(reclaimed, /*recorded_at_ms*/ 32)
        .await?;
    let transport = FakeTransport::new([Ok(event("$forbidden-terminal-retry")?)]);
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
        /*now_ms*/ 33,
    )
    .await?;
    assert_eq!(
        (stats.claimed, stats.indeterminate, stats.permanent_failure),
        (1, 0, 1)
    );
    assert!(transport.txn_ids()?.is_empty());
    assert_eq!(authorizer.sequence.load(Ordering::SeqCst), 0);
    assert_eq!(
        reopened.dispatch_for_txn(&original.stable_txn_id).await?,
        Some(terminal.clone())
    );
    let events = reopened
        .dispatch_attempt_events(&original.stable_txn_id)
        .await?;
    assert!(events.iter().any(|entry| {
        entry.attempt == 3
            && entry.event_kind
                == codex_hepta_matrix_store::MatrixDispatchAttemptEventKind::PermanentlyRejected
    }));
    assert!(!events.iter().any(|entry| {
        entry.event_kind == codex_hepta_matrix_store::MatrixDispatchAttemptEventKind::Indeterminate
    }));
    reopened.close().await;
    let final_store =
        MatrixDurableStore::open(&agent_layout, MatrixDurableConfig::default()).await?;
    assert_eq!(
        final_store
            .dispatch_for_txn(&original.stable_txn_id)
            .await?,
        Some(terminal)
    );
    final_store.close().await;
    Ok(())
}
