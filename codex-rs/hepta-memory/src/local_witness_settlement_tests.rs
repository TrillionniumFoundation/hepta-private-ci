use super::*;

use std::task::Poll;

use pretty_assertions::assert_eq;

#[derive(Clone, Copy, Debug)]
enum LocalWrite {
    Witness,
    CompactIntent,
}

#[tokio::test(flavor = "current_thread")]
async fn cancelled_local_writes_fence_the_original_pool_before_rollback()
-> Result<(), Box<dyn std::error::Error>> {
    for operation in [LocalWrite::Witness, LocalWrite::CompactIntent] {
        let (temp, store, lease, executor, checkpoint) = prepared(/*number*/ 97).await;
        let owner_layout = layout(&temp, store.owner_agent_id());
        let before = store
            .recovery_anchor()
            .await
            .map_err(|error| format!("{operation:?} initial anchor: {error}"))?;
        let current = snapshot(fence());
        let held = store.pool.begin_with("BEGIN IMMEDIATE").await?;
        let mut pending = Box::pin(async {
            match operation {
                LocalWrite::Witness => {
                    store
                        .write_local_rehydration_witness(
                            &lease,
                            &executor,
                            "operation:e16",
                            &checkpoint,
                            /*expected_revision*/ 0,
                        )
                        .await?;
                }
                LocalWrite::CompactIntent => {
                    executor
                        .append_intent("cancelled-intent", &checkpoint, &current)
                        .await?;
                }
            }
            Ok::<(), Box<dyn std::error::Error>>(())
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
        drop(executor);
        drop(lease);
        let database_path = store.path().to_path_buf();
        store.close().await;
        let reopened = CognitiveStore::open(&owner_layout).await.map_err(|error| {
            format!(
                "{operation:?} reopening {database_path:?}: {error}; main={:?}; parent={:?}",
                std::fs::symlink_metadata(&database_path),
                std::fs::symlink_metadata(owner_layout.cognitive_root())
            )
        })?;
        assert_eq!(
            reopened
                .recovery_anchor()
                .await
                .map_err(|error| format!("{operation:?} reopened anchor: {error}"))?,
            before
        );
        reopened.close().await;
    }
    Ok(())
}
