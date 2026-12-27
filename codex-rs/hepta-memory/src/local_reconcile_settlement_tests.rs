//! Exercise settlement through the actual HIA reconciliation route.

use std::sync::mpsc;
use std::task::Poll;
use std::time::Duration;

use codex_state::SqliteConfig;
use codex_utils_absolute_path::AbsolutePathBuf;
use pretty_assertions::assert_eq;
use tokio::sync::oneshot;

use super::CognitiveStore;
use super::LocalLeaseOutboxError;
use super::LocalOutcomeState;
use super::LocalReconcileOutcome;
use super::layout;
use super::scenario;
use super::snapshot;
use crate::CognitiveStoreError;

const DEADLINE: Duration = Duration::from_secs(/*secs*/ 2);

struct ReleaseOnDrop(mpsc::Sender<()>);

impl Drop for ReleaseOnDrop {
    fn drop(&mut self) {
        let _ = self.0.send(());
    }
}

#[tokio::test]
async fn native_reconciliation_retains_both_errors_when_rollback_is_unacknowledged()
-> Result<(), Box<dyn std::error::Error>> {
    let actual = scenario().await;
    sqlx::query(
        "CREATE TRIGGER reconcile_force_rollback BEFORE INSERT ON cognitive_local_events
         WHEN NEW.event_kind LIKE 'reconcile_%'
         BEGIN SELECT RAISE(ROLLBACK, 'native reconciliation rollback probe'); END",
    )
    .execute(&actual.store.pool)
    .await?;
    let before = snapshot(&actual.store).await;
    let error = actual
        .owner
        .reconcile(actual.occurrence.clone(), LocalReconcileOutcome::Rejected)
        .await
        .expect_err("the original insertion and explicit rollback both fail");
    let LocalLeaseOutboxError::Store(CognitiveStoreError::Unavailable(reason)) = error else {
        return Err(format!("unexpected native reconciliation error: {error:?}").into());
    };
    assert!(
        reason.contains("native reconciliation rollback probe"),
        "{reason}"
    );
    assert!(
        reason.contains("cannot rollback - no transaction is active"),
        "{reason}"
    );
    assert!(!actual.store.commit_gate.commit_allowed());
    assert_eq!(snapshot(&actual.store).await, before);
    assert_eq!(
        actual.owner.status(actual.occurrence.clone()).await?,
        LocalOutcomeState::Indeterminate
    );
    assert!(matches!(
        actual
            .owner
            .reconcile(actual.occurrence, LocalReconcileOutcome::Rejected)
            .await,
        Err(LocalLeaseOutboxError::Store(
            CognitiveStoreError::Unavailable(_)
        ))
    ));
    drop(actual.owner);
    actual.store.close().await;
    Ok(())
}

#[tokio::test(flavor = "current_thread")]
async fn cancelled_native_commit_keeps_settlement_owned_until_sqlite_ack()
-> Result<(), Box<dyn std::error::Error>> {
    let actual = scenario().await;
    let owner_layout = layout(&actual._temp, actual.store.owner_agent_id());
    let before = snapshot(&actual.store).await;
    // The fifth physical connection is the only one reconciliation can acquire.
    let mut held = Vec::new();
    for _ in 0..4 {
        held.push(actual.store.pool.acquire().await?);
    }
    let mut connection = actual.store.pool.acquire().await?;
    let (entered_tx, entered) = oneshot::channel();
    let (release, release_rx) = mpsc::channel();
    let _release_on_failure = ReleaseOnDrop(release.clone());
    let gate = actual.store.commit_gate.clone();
    let mut entered_tx = Some(entered_tx);
    connection.lock_handle().await?.set_commit_hook(move || {
        if let Some(entered_tx) = entered_tx.take() {
            let _ = entered_tx.send(());
        }
        let _ = release_rx.recv_timeout(DEADLINE);
        // Preserve the production gate decision after the controlled pause.
        gate.commit_allowed()
    });
    connection.return_to_pool().await;
    drop(connection);
    let mut pending = Box::pin(
        actual
            .owner
            .reconcile(actual.occurrence.clone(), LocalReconcileOutcome::Committed),
    );
    tokio::time::timeout(DEADLINE, async {
        tokio::select! {
            result = &mut pending => {
                panic!("native reconciliation completed before commit pause: {result:?}")
            }
            result = entered => result,
        }
    })
    .await??;
    drop(pending);
    assert!(!actual.store.commit_gate.commit_allowed());
    drop(held);
    drop(actual.owner);
    let mut closing = Box::pin(actual.store.close());
    std::future::poll_fn(|context| {
        assert!(closing.as_mut().poll(context).is_pending());
        Poll::Ready(())
    })
    .await;
    release.send(())?;
    tokio::time::timeout(DEADLINE, closing).await?;
    let reopened = CognitiveStore::open(&owner_layout).await?;
    assert_eq!(snapshot(&reopened).await, before);
    reopened.close().await;
    Ok(())
}

#[tokio::test]
async fn native_reconciliation_respects_read_barrier_and_acknowledged_busy()
-> Result<(), Box<dyn std::error::Error>> {
    let actual = scenario().await;
    let before = snapshot(&actual.store).await;
    let root = actual
        .store
        .path()
        .parent()
        .ok_or("database parent missing")?;
    let config = SqliteConfig::from_sqlite_home(AbsolutePathBuf::try_from(root.to_path_buf())?);
    let barrier = config
        .open_durable_read_barrier(actual.store.path())
        .await?;
    let mut observation = barrier.begin().await?;
    let observed: i64 = sqlx::query_scalar("SELECT COUNT(*) FROM cognitive_local_events")
        .fetch_one(&mut *observation)
        .await?;
    assert_eq!(observed as usize, before.events.len());
    let mut connections = Vec::new();
    for _ in 0..5 {
        let mut connection = actual.store.pool.acquire().await?;
        sqlx::query("PRAGMA busy_timeout=0")
            .execute(&mut *connection)
            .await?;
        connections.push(connection);
    }
    for mut connection in connections {
        connection.return_to_pool().await;
    }
    assert!(matches!(
        actual
            .owner
            .reconcile(actual.occurrence.clone(), LocalReconcileOutcome::Rejected)
            .await,
        Err(LocalLeaseOutboxError::Store(CognitiveStoreError::Unavailable(ref reason)))
            if reason.contains("(code: 5)")
    ));
    assert!(actual.store.commit_gate.commit_allowed());
    assert_eq!(snapshot(&actual.store).await, before);
    observation.rollback().await?;
    barrier.close().await;
    let receipt = actual
        .owner
        .reconcile(actual.occurrence.clone(), LocalReconcileOutcome::Rejected)
        .await?;
    assert_eq!(receipt.state, LocalOutcomeState::Rejected);
    assert!(actual.store.commit_gate.commit_allowed());
    drop(actual.owner);
    actual.store.close().await;
    Ok(())
}
