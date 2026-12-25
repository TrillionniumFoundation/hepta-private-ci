//! Original Source16d synchronous-entry and read-only claim-validation cases.
//! These supplement the unchanged Current strict Dirty-refresh and physical
//! barrier cases; the protocol peer remains an explicit test double.

use super::*;
use pretty_assertions::assert_eq;

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn managed_effect_entry_holds_exact_entered_cut_through_synchronous_channel_entry() {
    let fixture = ManagedFixture::new()
        .await
        .expect("managed checkpoint fixture");
    let entry = prepared_entry(&fixture).await;
    let channel = entry.channel.clone();
    let (release, receive) = std::sync::mpsc::channel();
    *channel.release.lock().unwrap() = Some(receive);
    // Acquire the original writer connection before entry. A zero-timeout
    // BEGIN below must observe an actual SQLite lock, not scheduler delay.
    let mut lock_competitor = fixture.store.pool.acquire().await.unwrap();
    lock_competitor.close_on_drop();
    sqlx::query("PRAGMA busy_timeout=0")
        .execute(&mut *lock_competitor)
        .await
        .unwrap();
    let writer = fixture.writer.clone();
    let dispatching = tokio::spawn(async move {
        entry
            .dispatcher
            .dispatch(&writer, &entry.signed, &entry.binding, entry.queued)
            .await
    });
    tokio::time::timeout(Duration::from_secs(5), channel.entered.notified())
        .await
        .unwrap();
    let acknowledged = channel.entry_head.lock().unwrap().clone().unwrap();
    assert_eq!(acknowledged.head.phase, CognitiveCheckpointPhase::Current);
    // A WAL read observes the same committed cut while the entry barrier holds
    // BEGIN IMMEDIATE. Taking a second writer lock here would self-deadlock.
    let mut observation = fixture.store.observation_pool().begin().await.unwrap();
    let cut = crate::cognitive_store::capture_recovery_anchor(
        &mut observation,
        fixture.writer.owner_agent_id(),
    )
    .await
    .unwrap();
    assert_eq!(acknowledged.head.last_current, cut);
    let claim_state: String = sqlx::query_scalar("SELECT claim_state FROM cognitive_operation_dispatch_claims ORDER BY claim_sequence DESC LIMIT 1")
        .fetch_one(&mut *observation).await.unwrap();
    assert_eq!(claim_state, "entered");
    observation.rollback().await.unwrap();
    let error = sqlx::query("BEGIN IMMEDIATE")
        .execute(&mut *lock_competitor)
        .await
        .unwrap_err();
    assert_eq!(
        error.as_database_error().unwrap().code().as_deref(),
        Some("5"),
        "synchronous Notes entry must still own the physical SQLite barrier"
    );
    let writer = fixture.writer.clone();
    let mut competitor = tokio::spawn(async move {
        writer
            .admit("effect-entry-competitor", "fixture", "{}")
            .await
    });
    assert!(
        tokio::time::timeout(Duration::from_millis(100), &mut competitor)
            .await
            .is_err()
    );
    release.send(()).unwrap();
    let receipt = tokio::time::timeout(Duration::from_secs(5), dispatching)
        .await
        .unwrap()
        .unwrap()
        .unwrap();
    assert_eq!(receipt.state, LocalOutcomeState::Committed);
    let admission = tokio::time::timeout(Duration::from_secs(5), competitor)
        .await
        .unwrap()
        .unwrap();
    if let Err(error) = admission {
        // A connection checked out before another Current publication can
        // lose Dirty commit permission. This is an explicit rolled-back
        // SQLite commit, not evidence of an admitted or replayable effect.
        assert!(
            matches!(
                &error,
                ProductionWriterError::Local(crate::LocalLeaseOutboxError::Store(
                    crate::CognitiveStoreError::Unavailable(reason)
                )) if reason.contains("(code: 531)")
            ),
            "unexpected competing admission failure: {error:?}"
        );
        let retained: i64 = sqlx::query_scalar(
            "SELECT COUNT(*) FROM cognitive_local_events WHERE occurrence_key = ?",
        )
        .bind("effect-entry-competitor")
        .fetch_one(fixture.store.observation_pool())
        .await
        .unwrap();
        assert_eq!(retained, 0);
        assert!(!fixture.store.commit_gate.is_fenced());
        fixture
            .writer
            .admit("effect-entry-competitor", "fixture", "{}")
            .await
            .unwrap();
    }
    assert_eq!(
        fixture
            .writer
            .status("effect-entry-competitor")
            .await
            .unwrap(),
        LocalOutcomeState::Queued
    );
    sqlx::query("BEGIN IMMEDIATE")
        .execute(&mut *lock_competitor)
        .await
        .unwrap();
    sqlx::query("ROLLBACK")
        .execute(&mut *lock_competitor)
        .await
        .unwrap();
    assert_eq!(channel.calls.load(Ordering::SeqCst), 1);
    assert!(!fixture.store.commit_gate.is_fenced());
}

#[tokio::test]
async fn managed_effect_entry_revalidates_original_claim_chain_and_current_dispatch_event() {
    let fixture = ManagedFixture::new()
        .await
        .expect("managed checkpoint fixture");
    let entry = prepared_entry(&fixture).await;
    let claim = fixture
        .writer
        .claim_dispatch_lease(&entry.queued, 10_000)
        .await
        .unwrap();
    let head = fixture
        .store
        .inspect_local_lease_head(LEASE)
        .await
        .unwrap()
        .head
        .unwrap();
    let authority = fixture.writer.authority();
    let lease = fixture
        .store
        .reopen_host_bound_lease(
            head,
            authority.authority_epoch,
            authority.owner_epoch,
            authority.lease_expires_at_unix_seconds,
        )
        .await
        .unwrap();
    let digest = Sha256Digest::from_sha256_output(entry.binding.request_sha256.into());
    let dispatched = lease
        .claim_dispatch(&claim.operation_id, &authority.grant_digest, &digest)
        .await
        .unwrap();
    let now = std::time::SystemTime::now()
        .duration_since(std::time::UNIX_EPOCH)
        .unwrap()
        .as_millis() as u64;
    let entered = crate::operation_claims::mark_entered(&fixture.store, &claim, now)
        .await
        .unwrap();
    let mut transaction = fixture
        .store
        .observation_pool()
        .begin_with("BEGIN IMMEDIATE")
        .await
        .unwrap();
    crate::operation_claims::require_entered_transaction(
        &mut transaction,
        &fixture.store,
        &entered,
    )
    .await
    .unwrap();
    lease
        .require_dispatch_entry_transaction(
            &mut transaction,
            &claim.operation_id,
            &dispatched.event_id,
            &digest,
        )
        .await
        .unwrap();
    let mut different = entered.clone();
    different.lease_expires_at_unix_ms += 1;
    assert!(
        crate::operation_claims::require_entered_transaction(
            &mut transaction,
            &fixture.store,
            &different
        )
        .await
        .is_err()
    );
    transaction.rollback().await.unwrap();

    // Original observation can append another indeterminate event without
    // altering the Entered claim. It must invalidate this exact entry event.
    fixture
        .writer
        .reconcile(
            &claim.operation_id,
            crate::LocalReconcileOutcome::StillIndeterminate,
        )
        .await
        .unwrap();
    let mut transaction = fixture
        .store
        .observation_pool()
        .begin_with("BEGIN IMMEDIATE")
        .await
        .unwrap();
    crate::operation_claims::require_entered_transaction(
        &mut transaction,
        &fixture.store,
        &entered,
    )
    .await
    .unwrap();
    assert!(
        lease
            .require_dispatch_entry_transaction(
                &mut transaction,
                &claim.operation_id,
                &dispatched.event_id,
                &digest
            )
            .await
            .is_err()
    );
    transaction.rollback().await.unwrap();

    // Explicit corrupt-storage fixture: changing an earlier immutable claim
    // while leaving the complete latest receipt unchanged must be detected.
    sqlx::query("DROP TRIGGER cognitive_operation_dispatch_claims_no_update")
        .execute(&fixture.store.pool)
        .await
        .unwrap();
    sqlx::query("UPDATE cognitive_operation_dispatch_claims SET lease_expires_at_unix_ms = lease_expires_at_unix_ms + 1 WHERE claim_sequence = 1")
        .execute(&fixture.store.pool).await.unwrap();
    let mut transaction = fixture
        .store
        .observation_pool()
        .begin_with("BEGIN IMMEDIATE")
        .await
        .unwrap();
    assert!(
        crate::operation_claims::require_entered_transaction(
            &mut transaction,
            &fixture.store,
            &entered
        )
        .await
        .is_err()
    );
    transaction.rollback().await.unwrap();
    assert_eq!(entry.channel.calls.load(Ordering::SeqCst), 0);
}
