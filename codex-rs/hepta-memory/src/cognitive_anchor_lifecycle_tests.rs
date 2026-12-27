use std::task::Poll;

use pretty_assertions::assert_eq;
use tempfile::TempDir;

use super::CognitiveStore;
use crate::CognitiveAccess;
use crate::CognitiveScope;
use crate::cognitive_test_support::agent_id;
use crate::cognitive_test_support::layout;
use crate::cognitive_test_support::source;

#[cfg(target_os = "linux")]
#[path = "cognitive_anchor_close_tests.rs"]
mod close_tests;

#[tokio::test]
async fn anchor_read_does_not_require_or_grant_writer_admission()
-> Result<(), Box<dyn std::error::Error>> {
    let temp = TempDir::new()?;
    let owner = agent_id(/*suffix*/ 171);
    let store = CognitiveStore::open(&layout(&temp, &owner)).await?;
    let expected = store.recovery_anchor().await?;
    let view =
        CognitiveStore::from_read_only_pool(store.pool.clone(), owner.clone(), store.path.clone());
    assert!(!view.commit_gate.commit_allowed());
    assert_eq!(view.recovery_anchor().await?, expected);
    assert!(!view.commit_gate.commit_allowed());
    assert!(store.commit_gate.commit_allowed());
    drop(view);
    store
        .append_source(
            &CognitiveAccess::agent_private(owner),
            &source(CognitiveScope::AgentPrivate, "after-view", "owner write"),
        )
        .await?;
    store.close().await;
    Ok(())
}

#[tokio::test(flavor = "current_thread")]
async fn cancelled_anchor_read_preserves_the_original_writer_gate()
-> Result<(), Box<dyn std::error::Error>> {
    let temp = TempDir::new()?;
    let owner = agent_id(/*suffix*/ 172);
    let owner_layout = layout(&temp, &owner);
    let store = CognitiveStore::open(&owner_layout).await?;
    let held = store.pool.begin_with("BEGIN IMMEDIATE").await?;
    let mut pending = Box::pin(store.recovery_anchor());
    std::future::poll_fn(|context| {
        assert!(pending.as_mut().poll(context).is_pending());
        Poll::Ready(())
    })
    .await;
    drop(pending);
    assert!(store.commit_gate.commit_allowed());
    held.rollback().await?;
    store
        .append_source(
            &CognitiveAccess::agent_private(owner),
            &source(
                CognitiveScope::AgentPrivate,
                "after-reader-cancel",
                "owner remains writable",
            ),
        )
        .await?;
    assert!(store.commit_gate.commit_allowed());
    let expected = store.recovery_anchor().await?;
    store.close().await;
    let reopened = CognitiveStore::open(&owner_layout).await?;
    assert_eq!(reopened.recovery_anchor().await?, expected);
    reopened.close().await;
    Ok(())
}
