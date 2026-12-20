use super::*;

use std::task::Poll;

use pretty_assertions::assert_eq;

#[tokio::test(flavor = "current_thread")]
async fn cancelled_reconciliation_keeps_unknown_effects_and_fences_the_original_owner()
-> Result<(), Box<dyn std::error::Error>> {
    for outcome in [
        LocalReconcileOutcome::Committed,
        LocalReconcileOutcome::Rejected,
        LocalReconcileOutcome::StillIndeterminate,
    ] {
        let temp = TempDir::new()?;
        let owner = agent_id(/*suffix*/ 165);
        let owner_layout = layout(&temp, &owner);
        let store = CognitiveStore::open(&owner_layout).await?;
        let occurrence = "occurrence:reconcile-settlement";
        let lease = acquired(
            store
                .acquire_local_lease(
                    "lease:reconcile-settlement",
                    /*generation*/ 1,
                    "fence:1",
                )
                .await?,
        );
        lease
            .admit(occurrence, "memory.write", "immutable intent")
            .await?;
        lease
            .mark_indeterminate(occurrence, "unknown external outcome")
            .await?;
        if matches!(outcome, LocalReconcileOutcome::StillIndeterminate) {
            let first = lease.reconcile(occurrence, outcome).await?;
            assert_eq!(lease.reconcile(occurrence, outcome).await?, first);
            let cut = store.recovery_anchor().await?;
            assert!(matches!(
                lease
                    .reconcile_with_payload(
                        occurrence.to_string(),
                        outcome,
                        "changed observation".to_string(),
                    )
                    .await,
                Err(LocalLeaseOutboxError::CasConflict(_))
            ));
            assert!(store.commit_gate.commit_allowed());
            assert_eq!(store.recovery_anchor().await?, cut);
        }
        let before = store.recovery_anchor().await?;
        let held = store.pool.begin_with("BEGIN IMMEDIATE").await?;
        let mut pending = Box::pin(lease.reconcile(occurrence, outcome));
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
