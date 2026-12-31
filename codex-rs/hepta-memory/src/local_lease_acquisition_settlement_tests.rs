use super::*;

use std::task::Poll;

use pretty_assertions::assert_eq;

#[derive(Clone, Copy)]
enum LeaseAcquisition {
    Initial,
    ExactHeadSuccessor,
}

#[tokio::test(flavor = "current_thread")]
async fn cancelled_acquisitions_fence_before_returning_a_writable_handle()
-> Result<(), Box<dyn std::error::Error>> {
    for operation in [
        LeaseAcquisition::Initial,
        LeaseAcquisition::ExactHeadSuccessor,
    ] {
        let temp = TempDir::new()?;
        let owner = agent_id(/*suffix*/ 99);
        let owner_layout = layout(&temp, &owner);
        let store = CognitiveStore::open(&owner_layout).await?;
        let expected_head = match operation {
            LeaseAcquisition::Initial => None,
            LeaseAcquisition::ExactHeadSuccessor => {
                let lease = acquired(
                    store
                        .acquire_local_lease(
                            "lease:settlement",
                            /*generation*/ 1,
                            "fence:first",
                        )
                        .await?,
                );
                Some(lease.release().await?)
            }
        };
        let before = store.recovery_anchor().await?;
        let held = store.pool.begin_with("BEGIN IMMEDIATE").await?;
        let mut pending = Box::pin(async {
            match expected_head {
                Some(head) => {
                    store
                        .acquire_local_lease_after_head(
                            "lease:settlement",
                            head,
                            /*generation*/ 2,
                            "fence:successor",
                        )
                        .await
                }
                None => {
                    store
                        .acquire_local_lease(
                            "lease:settlement",
                            /*generation*/ 1,
                            "fence:first",
                        )
                        .await
                }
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
        store.close().await;
        let reopened = CognitiveStore::open(&owner_layout).await?;
        assert_eq!(reopened.recovery_anchor().await?, before);
        reopened.close().await;
    }
    Ok(())
}
