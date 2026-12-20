use super::*;

use std::task::Poll;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

use codex_hepta_operations::OperationIntentV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;
use tempfile::TempDir;

use crate::LocalLeaseAcquire;
use crate::LocalLeaseOutbox;
use crate::cognitive_test_support::agent_id;
use crate::cognitive_test_support::layout;

const OPERATION: &str = "operation:claim-settlement";
const FENCE: &str = "fence:claim-settlement";

async fn fixture() -> Result<(TempDir, CognitiveStore, LocalLeaseOutbox), Box<dyn std::error::Error>>
{
    let temp = TempDir::new()?;
    let owner = agent_id(/*suffix*/ 168);
    let store = CognitiveStore::open(&layout(&temp, &owner)).await?;
    let expiry = SystemTime::now().duration_since(UNIX_EPOCH)?.as_secs() + 600;
    let acquired = store
        .acquire_host_bound_lease(
            "lease:claim-settlement",
            /*authority_epoch*/ 1,
            /*owner_epoch*/ 1,
            /*generation*/ 1,
            FENCE,
            expiry,
        )
        .await?;
    let lease = match acquired {
        LocalLeaseAcquire::Acquired(lease) | LocalLeaseAcquire::Replay(lease) => lease,
    };
    let payload = "claim-settlement-payload";
    let operation = OperationIntentV1::new(
        StableId::new(OPERATION)?,
        StableId::new(owner.as_str())?,
        StableId::new("destination:memory")?,
        Digest32::of_bytes(payload.as_bytes()),
        Digest32::of_bytes(b"scope:claim-settlement"),
        Generation::new(/*value*/ 1)?,
        /*expected_predecessor*/ None,
    )?;
    lease
        .admit_operation(operation, "memory.write", payload)
        .await?;
    Ok((temp, store, lease))
}

#[tokio::test]
async fn claim_rejection_acknowledges_rollback_before_claim_and_replay()
-> Result<(), Box<dyn std::error::Error>> {
    let (_temp, store, lease) = fixture().await?;
    let before = store.recovery_anchor().await?;
    assert!(matches!(
        claim(
            &store,
            OPERATION,
            /*owner_generation*/ 1,
            "wrong-fence",
            /*now_unix_ms*/ 1000,
            /*lease_duration_ms*/ 100,
        )
        .await,
        Err(LocalLeaseOutboxError::StaleFence(_))
    ));
    assert!(store.commit_gate.commit_allowed());
    assert_eq!(store.recovery_anchor().await?, before);
    let first = claim(
        &store, OPERATION, /*owner_generation*/ 1, FENCE, /*now_unix_ms*/ 1000,
        /*lease_duration_ms*/ 100,
    )
    .await?;
    let replay = claim(
        &store, OPERATION, /*owner_generation*/ 1, FENCE, /*now_unix_ms*/ 1000,
        /*lease_duration_ms*/ 100,
    )
    .await?;
    assert_eq!(first, replay);
    assert!(store.commit_gate.commit_allowed());
    drop(lease);
    store.close().await;
    Ok(())
}

#[tokio::test(flavor = "current_thread")]
async fn cancelled_dispatch_claim_fences_without_appending_a_claim_row()
-> Result<(), Box<dyn std::error::Error>> {
    let (temp, store, lease) = fixture().await?;
    let owner_layout = layout(&temp, store.owner_agent_id());
    let before = store.recovery_anchor().await?;
    let held = store.pool.begin_with("BEGIN IMMEDIATE").await?;
    let mut pending = Box::pin(claim(
        &store, OPERATION, /*owner_generation*/ 1, FENCE, /*now_unix_ms*/ 1000,
        /*lease_duration_ms*/ 100,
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
                &crate::CognitiveAccess::agent_private(store.owner_agent_id().clone()),
                &crate::cognitive_test_support::source(
                    crate::CognitiveScope::AgentPrivate,
                    "after-cancel",
                    "must stay unpublished",
                ),
            )
            .await,
        Err(crate::CognitiveStoreError::Unavailable(_))
    ));
    drop(lease);
    store.close().await;
    let reopened = CognitiveStore::open(&owner_layout).await?;
    assert_eq!(reopened.recovery_anchor().await?, before);
    let claim_rows: Vec<String> = sqlx::query_scalar(
        "SELECT claim_sha256 FROM cognitive_operation_dispatch_claims WHERE operation_id = ? ORDER BY claim_sequence",
    ).bind(OPERATION).fetch_all(&reopened.pool).await?;
    assert_eq!(claim_rows, Vec::<String>::new());
    reopened.close().await;
    Ok(())
}
