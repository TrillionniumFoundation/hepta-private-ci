use super::*;

use std::task::Poll;

use pretty_assertions::assert_eq;

#[derive(Clone, Copy, Debug)]
enum OutboxWrite {
    Admission,
    Outcome,
    Finalization,
}

#[tokio::test(flavor = "current_thread")]
async fn cancelled_outbox_writes_preserve_the_complete_prior_cut()
-> Result<(), Box<dyn std::error::Error>> {
    for operation in [
        OutboxWrite::Admission,
        OutboxWrite::Outcome,
        OutboxWrite::Finalization,
    ] {
        let temp = TempDir::new()?;
        let owner = agent_id(/*suffix*/ 101);
        let owner_layout = layout(&temp, &owner);
        let store = CognitiveStore::open(&owner_layout).await?;
        let lease = acquired(
            store
                .acquire_local_lease(
                    "lease:settlement",
                    /*generation*/ 1,
                    "fence:settlement",
                )
                .await?,
        );
        match operation {
            OutboxWrite::Admission => {}
            OutboxWrite::Outcome | OutboxWrite::Finalization => {
                lease.admit("occurrence:settlement", "topic", "{}").await?;
            }
        }
        if let OutboxWrite::Finalization = operation {
            lease
                .rollback_occurrence("occurrence:settlement", "known rollback")
                .await?;
        }
        let before = store.recovery_anchor().await?;
        let held = store.pool.begin_with("BEGIN IMMEDIATE").await?;
        let mut pending = Box::pin(async {
            match operation {
                OutboxWrite::Admission => lease
                    .admit("occurrence:settlement", "topic", "{}")
                    .await
                    .map(|_| ()),
                OutboxWrite::Outcome => lease
                    .rollback_occurrence("occurrence:settlement", "known rollback")
                    .await
                    .map(|_| ()),
                OutboxWrite::Finalization => lease
                    .finalize_replayed_occurrence("occurrence:settlement")
                    .await
                    .map(|_| ()),
            }
        });
        std::future::poll_fn(|context| {
            assert!(pending.as_mut().poll(context).is_pending());
            Poll::Ready(())
        })
        .await;
        drop(pending);
        assert!(
            !store.commit_gate.commit_allowed(),
            "unsettled {operation:?}"
        );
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
        assert_eq!(
            reopened.recovery_anchor().await?,
            before,
            "unsettled {operation:?}"
        );
        reopened.close().await;
    }
    Ok(())
}
