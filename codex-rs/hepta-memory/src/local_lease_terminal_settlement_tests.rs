use super::*;

use std::task::Poll;

use pretty_assertions::assert_eq;

#[derive(Clone, Copy)]
enum TerminalWrite {
    Release,
    Rollback,
    Expire,
}

#[tokio::test(flavor = "current_thread")]
async fn cancelled_terminal_writes_fence_without_appending_a_terminal_head()
-> Result<(), Box<dyn std::error::Error>> {
    for operation in [
        TerminalWrite::Release,
        TerminalWrite::Rollback,
        TerminalWrite::Expire,
    ] {
        let temp = TempDir::new()?;
        let owner = agent_id(/*suffix*/ 100);
        let owner_layout = layout(&temp, &owner);
        let store = CognitiveStore::open(&owner_layout).await?;
        let expires_at = match operation {
            TerminalWrite::Expire => 1,
            TerminalWrite::Release | TerminalWrite::Rollback => unix_seconds() + 3600,
        };
        let lease = acquired(
            store
                .acquire_local_lease_bound(
                    "lease:settlement",
                    /*authority_epoch*/ 7,
                    /*owner_epoch*/ 11,
                    /*generation*/ 1,
                    "fence:settlement",
                    expires_at,
                )
                .await?,
        );
        let before = store.recovery_anchor().await?;
        let held = store.pool.begin_with("BEGIN IMMEDIATE").await?;
        let mut pending = Box::pin(async {
            match operation {
                TerminalWrite::Release => lease.release().await,
                TerminalWrite::Rollback => lease.rollback_lease().await,
                TerminalWrite::Expire => lease.expire_lease_at_unix_seconds(/*now*/ 2).await,
            }
        });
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
        drop(lease);
        store.close().await;
        let reopened = CognitiveStore::open(&owner_layout).await?;
        assert_eq!(reopened.recovery_anchor().await?, before);
        reopened.close().await;
    }
    Ok(())
}
