//! Actual signed Replay dispatch, pool checkout cancellation, and cold readback.
use super::super::PreparedReplayGrantV1;
use super::super::ProductionFinalUseOutboxDispatcher;
use super::super::ReplayGrantPreparationV1;
use super::super::ReplayGrantReadbackV1;
use super::super::target::ReplayCheckoutPause;
use super::super::target::ReplayGrantTarget;
use super::Fixture;
use super::new_ticket;
use crate::LocalOutcomeState;
use codex_hepta_contracts::Sha256Digest;
use pretty_assertions::assert_eq;
use std::sync::Arc;

#[tokio::test]
async fn cancelled_replay_checkout_fences_shared_pool_and_keeps_consumed_nonce() {
    let mut fixture = Fixture::new(209).await;
    let capability = fixture.capability();
    let proposal = capability.propose(&fixture.request, 0).await.unwrap();
    let operation_id = proposal.operation_id().unwrap();
    let ticket = new_ticket(capability.prepare(&proposal).await.unwrap());
    let signed = fixture.signed(ticket.binding(), "cancelled-replay-checkout");
    let PreparedReplayGrantV1 {
        binding, queued, ..
    } = ticket;
    let pause = Arc::new(ReplayCheckoutPause {
        verified: tokio::sync::Notify::new(),
        release: tokio::sync::Notify::new(),
        pending: tokio::sync::Notify::new(),
    });
    let writer = Arc::clone(fixture.writer.as_ref().unwrap());
    let target = Arc::new(ReplayGrantTarget {
        writer: Arc::clone(&writer),
        final_use_grant_sha256: Sha256Digest::for_bytes(&serde_json::to_vec(&signed).unwrap()),
        checkout_pause: Some(Arc::clone(&pause)),
    });
    let dispatcher = ProductionFinalUseOutboxDispatcher::attach(
        fixture.final_use.as_ref().unwrap().clone(),
        target,
    );
    let task = tokio::spawn(async move {
        dispatcher
            .dispatch(&writer, &signed, &binding, queued)
            .await
    });

    // The actual dispatcher has durably entered and consumed this signed nonce;
    // the actual target has completed its source-owner verification reads.
    pause.verified.notified().await;
    assert_eq!(
        fixture
            .final_use
            .as_ref()
            .unwrap()
            .capacity()
            .unwrap()
            .used_nonces,
        1
    );
    assert!(fixture.store.commit_gate.commit_allowed());
    let mut held = Vec::new();
    for _ in 0..fixture.store.pool.options().get_max_connections() {
        held.push(fixture.store.pool.acquire().await.unwrap());
    }
    assert_eq!(fixture.store.pool.num_idle(), 0);
    pause.release.notify_one();

    // This signal comes only from polling the real begin_write_transaction
    // future after its attempt exists. No connection can be checked out while
    // this test retains every real connection from that same pool.
    pause.pending.notified().await;
    task.abort();
    assert!(matches!(task.await, Err(error) if error.is_cancelled()));
    assert!(!fixture.store.commit_gate.commit_allowed());

    // Even a connection borrowed before cancellation keeps the original commit
    // hook. No replacement hook, fabricated receipt, or permission is supplied.
    let error = sqlx::query("CREATE TABLE replay_checkout_cancel_probe (value INTEGER NOT NULL)")
        .execute(&mut **held.first_mut().unwrap())
        .await
        .unwrap_err();
    assert_eq!(
        error
            .as_database_error()
            .and_then(sqlx::error::DatabaseError::code)
            .as_deref(),
        Some("531")
    );
    let counts: (i64, i64, i64) = sqlx::query_as(
        "SELECT (SELECT COUNT(*) FROM replay_grant_effect_v1), \
         (SELECT COUNT(*) FROM shared_experience_use_events), \
         (SELECT COUNT(*) FROM sqlite_schema WHERE name='replay_checkout_cancel_probe')",
    )
    .fetch_one(&mut **held.first_mut().unwrap())
    .await
    .unwrap();
    assert_eq!(counts, (0, 0, 0));
    assert!(
        fixture
            .writer
            .as_ref()
            .unwrap()
            .verify_current_authority()
            .await
            .is_err()
    );
    drop(held);
    drop(capability);

    // Reopen the real unchanged authority/generation, SQLite file and FinalUse
    // journal. An entered operation has no replacement ticket or nonce refund.
    fixture.restart_pending().await;
    let recovered = fixture.capability();
    assert_eq!(
        recovered.readback(&operation_id).await.unwrap(),
        ReplayGrantReadbackV1::Unconfirmed {
            operation_id,
            journal_state: LocalOutcomeState::Indeterminate,
        }
    );
    assert!(matches!(
        recovered.prepare(&proposal).await.unwrap(),
        ReplayGrantPreparationV1::Existing(ReplayGrantReadbackV1::Unconfirmed {
            journal_state: LocalOutcomeState::Indeterminate,
            ..
        })
    ));
    assert_eq!(
        fixture
            .final_use
            .as_ref()
            .unwrap()
            .capacity()
            .unwrap()
            .used_nonces,
        1
    );
}
