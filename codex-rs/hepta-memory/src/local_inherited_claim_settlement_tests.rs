use super::*;

use std::task::Poll;

use pretty_assertions::assert_eq;

#[tokio::test(flavor = "current_thread")]
async fn inherited_claim_rejection_settles_and_cancellation_preserves_the_queued_cut()
-> Result<(), Box<dyn std::error::Error>> {
    let temp = TempDir::new()?;
    let owner = agent_id(/*suffix*/ 164);
    let owner_layout = layout(&temp, &owner);
    let store = CognitiveStore::open(&owner_layout).await?;
    let lease_id = "lease:inherited-settlement";
    let occurrence = "operation:inherited-settlement";
    let payload = "queued before owner handoff";
    let expiry = unix_seconds() + 600;
    let old = acquired(
        store
            .acquire_host_bound_lease(
                lease_id,
                /*authority_epoch*/ 1,
                /*owner_epoch*/ 1,
                /*generation*/ 1,
                "fence:old",
                expiry,
            )
            .await?,
    );
    let operation = durable_operation_v1(&owner, occurrence, "destination:memory", payload);
    let semantic = Sha256Digest::parse(operation.semantic_digest().to_string())?;
    let predecessor = operation
        .expected_predecessor()
        .map(|digest| Sha256Digest::parse(digest.to_string()))
        .transpose()?;
    old.admit_operation(operation, "memory.write", payload)
        .await?;
    let terminal = old.expire_lease_at_unix_seconds(expiry).await?;
    drop(old);
    let successor = acquired(
        store
            .acquire_host_bound_lease_after_head(
                lease_id,
                terminal,
                /*authority_epoch*/ 2,
                /*owner_epoch*/ 2,
                /*generation*/ 2,
                "fence:new",
                expiry + 600,
            )
            .await?,
    );
    let inherited = successor
        .inherited_queued_receipt(occurrence)
        .await?
        .ok_or("the terminal predecessor must retain its queued receipt")?;
    let grant = Sha256Digest::for_bytes(b"current-grant");
    let digest = crate::local_lease_outbox::dispatch_operation_digest(
        &grant,
        lease_id,
        occurrence,
        &inherited.topic,
        &inherited.payload_sha256,
        &semantic,
        predecessor.as_ref(),
    );
    let before = store.recovery_anchor().await?;
    assert!(matches!(
        successor
            .claim_inherited_dispatch(
                occurrence,
                &inherited.event_id,
                &inherited.outbox_id,
                inherited.source_generation,
                &inherited.topic,
                &inherited.payload_json,
                &inherited.payload_sha256,
                &grant,
                &Sha256Digest::for_bytes(b"wrong-operation"),
            )
            .await,
        Err(LocalLeaseOutboxError::StaleFence(_))
    ));
    assert!(store.commit_gate.commit_allowed());
    assert_eq!(store.recovery_anchor().await?, before);

    let held = store.pool.begin_with("BEGIN IMMEDIATE").await?;
    let mut pending = Box::pin(successor.claim_inherited_dispatch(
        occurrence,
        &inherited.event_id,
        &inherited.outbox_id,
        inherited.source_generation,
        &inherited.topic,
        &inherited.payload_json,
        &inherited.payload_sha256,
        &grant,
        &digest,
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
    drop(successor);
    store.close().await;
    let reopened = CognitiveStore::open(&owner_layout).await?;
    assert_eq!(reopened.recovery_anchor().await?, before);
    reopened.close().await;
    Ok(())
}
