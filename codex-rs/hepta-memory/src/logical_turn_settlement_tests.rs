use super::*;

use std::task::Poll;

use pretty_assertions::assert_eq;

#[tokio::test]
async fn rollback_conflict_preserves_the_cut_and_allows_a_fresh_reservation()
-> Result<(), Box<dyn std::error::Error>> {
    let temp = TempDir::new()?;
    let owner = agent_id(/*suffix*/ 166);
    let store = CognitiveStore::open(&layout(&temp, &owner)).await?;
    let physical = attempt("first", "first", /*generation*/ 1, now() + 600);
    let first = store
        .reserve_or_replay_logical_turn(logical_request(), physical.clone())
        .await?;
    assert!(matches!(first, LogicalTurnReservation::Acquired { .. }));
    let before = store.recovery_anchor().await?;
    let other = LogicalTurnRequest::new(
        "logical-turn:other",
        "scope:test",
        Sha256Digest::for_bytes(b"other-binding"),
    )?;
    let rejected = store
        .reserve_or_replay_logical_turn(other.clone(), physical)
        .await?;
    assert!(matches!(rejected, LogicalTurnReservation::Conflict { .. }));
    assert!(store.commit_gate.commit_allowed());
    assert_eq!(store.recovery_anchor().await?, before);
    let fresh = store
        .reserve_or_replay_logical_turn(
            other,
            attempt("fresh", "fresh", /*generation*/ 1, now() + 600),
        )
        .await?;
    assert!(matches!(fresh, LogicalTurnReservation::Acquired { .. }));
    assert!(store.commit_gate.commit_allowed());
    store.close().await;
    Ok(())
}

#[tokio::test(flavor = "current_thread")]
async fn cancelled_logical_reservation_fences_before_any_identity_is_published()
-> Result<(), Box<dyn std::error::Error>> {
    let temp = TempDir::new()?;
    let owner = agent_id(/*suffix*/ 167);
    let owner_layout = layout(&temp, &owner);
    let store = CognitiveStore::open(&owner_layout).await?;
    let before = store.recovery_anchor().await?;
    let held = store.pool.begin_with("BEGIN IMMEDIATE").await?;
    let mut pending = Box::pin(store.reserve_or_replay_logical_turn(
        logical_request(),
        attempt("cancelled", "cancelled", /*generation*/ 1, now() + 600),
    ));
    std::future::poll_fn(|context| {
        assert!(pending.as_mut().poll(context).is_pending());
        Poll::Ready(())
    })
    .await;
    drop(pending);
    assert!(!store.commit_gate.commit_allowed());
    held.rollback().await?;
    assert!(matches!(
        store
            .append_source(
                &crate::CognitiveAccess::agent_private(owner),
                &crate::cognitive_test_support::source(
                    crate::CognitiveScope::AgentPrivate,
                    "after-cancel",
                    "must stay unpublished",
                ),
            )
            .await,
        Err(crate::CognitiveStoreError::Unavailable(_))
    ));
    store.close().await;
    let reopened = CognitiveStore::open(&owner_layout).await?;
    assert_eq!(reopened.recovery_anchor().await?, before);
    reopened.close().await;
    Ok(())
}
