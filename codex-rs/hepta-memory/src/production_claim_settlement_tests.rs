//! Exercise settlement failures against the original SQLite operation/claim
//! journals. Each competing connection is held before settlement, so its next
//! BEGIN IMMEDIATE proves the failed helper has released the actual write lock.
use super::*;
use crate::ProductionEffectObservation;
use pretty_assertions::assert_eq;

type Claims = Vec<(i64, i64, i64, String, String, i64, i64, String, String, i64)>;
type Events = Vec<(i64, String, String, String)>;

async fn journal_snapshot(
    connection: &mut sqlx::SqliteConnection,
    operation_id: &str,
) -> FixtureResult<(Claims, Events)> {
    let claims = sqlx::query_as(
        "SELECT claim_sequence, attempt, owner_generation, fencing_token,
                claim_state, lease_expires_at_unix_ms, next_eligible_at_unix_ms,
                previous_sha256, claim_sha256, recorded_at_unix_ms
         FROM cognitive_operation_dispatch_claims
         WHERE operation_id = ? ORDER BY claim_sequence",
    )
    .bind(operation_id)
    .fetch_all(&mut *connection)
    .await?;
    let events = sqlx::query_as(
        "SELECT event_sequence, event_id, event_kind, payload_json
         FROM cognitive_local_events
         WHERE occurrence_key = ? ORDER BY event_sequence",
    )
    .bind(operation_id)
    .fetch_all(&mut *connection)
    .await?;
    Ok((claims, events))
}

async fn original_entered_claim(
    fixture: &Fixture,
    operation_id: &str,
) -> FixtureResult<ProductionEffectObservation> {
    let (queued, binding) = fixture.queued(operation_id).await?;
    let signed = fixture.grant(&binding, &format!("grant:{operation_id}"))?;
    let (entry, observation) = fixture
        .writer
        .begin_effect_entry(
            &fixture.final_use,
            &signed,
            &binding,
            "destination:fixture:model",
            queued,
        )
        .await?;
    let current = FixtureCurrentness {
        allowed: true,
        entered: AtomicUsize::new(0),
    };
    drop(entry.revalidate().await?.enter(&current)?);
    assert!(observation.started());
    assert_eq!(current.entered.load(Ordering::SeqCst), 1);
    assert_eq!(fixture.final_use.capacity()?.used_nonces, 1);
    Ok(observation)
}

async fn require_write_lock_released(connection: &mut sqlx::SqliteConnection) -> FixtureResult<()> {
    sqlx::query("BEGIN IMMEDIATE")
        .execute(&mut *connection)
        .await?;
    sqlx::query("ROLLBACK").execute(&mut *connection).await?;
    Ok(())
}

#[tokio::test]
async fn claim_settlement_fence_error_preserves_journals_and_releases_sqlite_lock()
-> FixtureResult<()> {
    let fixture = Fixture::new().await?;
    let operation_id = "settlement:fence-error";
    let _observation = original_entered_claim(&fixture, operation_id).await?;
    let mut competitor = fixture.writer.store.pool.acquire().await?;
    competitor.close_on_drop();
    sqlx::query("PRAGMA busy_timeout=0")
        .execute(&mut *competitor)
        .await?;
    let before = journal_snapshot(&mut competitor, operation_id).await?;
    let error = crate::operation_claims::settle_reconciled(
        &fixture.writer.store,
        operation_id,
        fixture.writer.generation(),
        "fixture:not-the-current-owner-fence",
        now_unix_ms()?,
    )
    .await
    .expect_err("the original owner fence must be rejected");
    assert!(
        matches!(&error, LocalLeaseOutboxError::StaleFence(reason)
        if reason == "durable dispatch claim does not match the current active owner fence"),
        "{error:?}"
    );
    require_write_lock_released(&mut competitor).await?;
    assert_eq!(
        journal_snapshot(&mut competitor, operation_id).await?,
        before
    );
    assert_eq!(
        fixture.writer.status(operation_id).await?,
        LocalOutcomeState::Indeterminate
    );
    Ok(())
}

#[tokio::test]
async fn claim_settlement_without_terminal_preserves_illegal_transition_and_releases_sqlite_lock()
-> FixtureResult<()> {
    let fixture = Fixture::new().await?;
    let operation_id = "settlement:missing-terminal";
    let _observation = original_entered_claim(&fixture, operation_id).await?;
    let mut competitor = fixture.writer.store.pool.acquire().await?;
    competitor.close_on_drop();
    sqlx::query("PRAGMA busy_timeout=0")
        .execute(&mut *competitor)
        .await?;
    let before = journal_snapshot(&mut competitor, operation_id).await?;
    let error = crate::operation_claims::settle_reconciled(
        &fixture.writer.store,
        operation_id,
        fixture.writer.generation(),
        fixture.writer.lease.fencing_token(),
        now_unix_ms()?,
    )
    .await
    .expect_err("an Entered claim is not a durable terminal outcome");
    assert!(
        matches!(&error, LocalLeaseOutboxError::IllegalTransition(reason)
        if reason == "observer claim settlement requires an original durable terminal outcome"),
        "{error:?}"
    );
    require_write_lock_released(&mut competitor).await?;
    assert_eq!(
        journal_snapshot(&mut competitor, operation_id).await?,
        before
    );
    assert_eq!(
        fixture.writer.status(operation_id).await?,
        LocalOutcomeState::Indeterminate
    );
    Ok(())
}

#[tokio::test]
async fn claim_settlement_latest_claim_error_preserves_terminal_and_releases_sqlite_lock()
-> FixtureResult<()> {
    let fixture = Fixture::new().await?;
    let operation_id = "settlement:damaged-latest-claim";
    let _observation = original_entered_claim(&fixture, operation_id).await?;
    let original = fixture
        .writer
        .lease
        .reconcile_with_terminal_receipt(
            operation_id,
            crate::LocalReconcileOutcome::Committed,
            "fixture independently observed original terminal before claim settlement",
        )
        .await?;
    let mut competitor = fixture.writer.store.pool.acquire().await?;
    competitor.close_on_drop();
    sqlx::query("PRAGMA busy_timeout=0")
        .execute(&mut *competitor)
        .await?;

    // Deliberate damage to this isolated database, after the real terminal
    // event was committed. Restore CHECK enforcement on this same connection
    // before calling production settlement; no production constraint is changed.
    sqlx::query("PRAGMA ignore_check_constraints=ON")
        .execute(&mut *competitor)
        .await?;
    sqlx::query("DROP TRIGGER cognitive_operation_dispatch_claims_no_update")
        .execute(&mut *competitor)
        .await?;
    let damaged = sqlx::query(
        "UPDATE cognitive_operation_dispatch_claims SET claim_state = 'damaged'
         WHERE operation_id = ? AND claim_sequence = (
             SELECT MAX(claim_sequence) FROM cognitive_operation_dispatch_claims
             WHERE operation_id = ?
         )",
    )
    .bind(operation_id)
    .bind(operation_id)
    .execute(&mut *competitor)
    .await?;
    assert_eq!(damaged.rows_affected(), 1);
    sqlx::query("PRAGMA ignore_check_constraints=OFF")
        .execute(&mut *competitor)
        .await?;
    let before = journal_snapshot(&mut competitor, operation_id).await?;
    let error = crate::operation_claims::settle_reconciled(
        &fixture.writer.store,
        operation_id,
        fixture.writer.generation(),
        fixture.writer.lease.fencing_token(),
        now_unix_ms()?,
    )
    .await
    .expect_err("the damaged original claim must not be settled");
    assert!(
        matches!(&error, LocalLeaseOutboxError::Corrupt(reason)
        if reason == "unknown durable dispatch claim state \"damaged\""),
        "{error:?}"
    );
    require_write_lock_released(&mut competitor).await?;
    assert_eq!(
        journal_snapshot(&mut competitor, operation_id).await?,
        before
    );
    assert_eq!(
        fixture.writer.status(operation_id).await?,
        LocalOutcomeState::Committed
    );
    let terminal: (String, String) = sqlx::query_as(
        "SELECT event_id, payload_json FROM cognitive_local_events
         WHERE occurrence_key = ? AND event_kind = 'reconcile_committed'",
    )
    .bind(operation_id)
    .fetch_one(&mut *competitor)
    .await?;
    assert_eq!(
        terminal,
        (
            original.event_id,
            "fixture independently observed original terminal before claim settlement".to_owned(),
        )
    );
    Ok(())
}
