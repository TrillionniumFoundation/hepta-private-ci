//! Original protected readback cannot turn a fenced live cut into new Current.

use super::*;
use pretty_assertions::assert_eq;

type TestError = Box<dyn std::error::Error + Send + Sync>;
type TestResult<T> = std::result::Result<T, TestError>;

#[tokio::test]
async fn fenced_sender_retry_reads_the_exact_independent_current_without_republishing()
-> TestResult<()> {
    let fixture = ManagedFixture::new().await;
    let sender = fixture.sender();
    let ticket = sender.retain_before_send(request()).await?;
    sender.mark_send_started(&ticket).await?;
    let observed = observation(
        ObjectiveSenderObservationKind::History,
        "{\"retained\":true}",
    );
    fixture
        .peer
        .hold_current_reply
        .store(/*val*/ true, Ordering::SeqCst);
    {
        let retaining = sender.retain_observation(&ticket, &observed);
        tokio::pin!(retaining);
        tokio::select! {
            _ = fixture.peer.published.notified() => {}
            outcome = &mut retaining => {
                return Err(std::io::Error::other(format!(
                    "observation completed before the held Current reply: {outcome:?}"
                )).into());
            }
        }
        // Cancel this same public call after real CommitPublication, before ACK.
        // Its checkpoint guard fences before its SQLite barrier is released.
    }
    assert!(fixture.writer.checkpoint_fenced());
    let cut = fixture.store.recovery_anchor().await?;
    let current = fixture
        .peer
        .receipt
        .lock()
        .map_err(|_| std::io::Error::other("peer receipt lock poisoned"))?
        .clone();
    assert_eq!(current.head.phase, CognitiveCheckpointPhase::Current);
    assert_eq!(current.head.last_current, cut);
    fixture
        .peer
        .hold_current_reply
        .store(/*val*/ false, Ordering::SeqCst);
    fixture
        .peer
        .commands
        .lock()
        .map_err(|_| std::io::Error::other("peer command lock poisoned"))?
        .clear();

    sender.retain_observation(&ticket, &observed).await?;
    assert_eq!(
        fixture
            .peer
            .commands
            .lock()
            .map_err(|_| std::io::Error::other("peer command lock poisoned"))?
            .as_slice(),
        &[CognitiveCheckpointCommand::ReadHead]
    );
    assert_eq!(
        *fixture
            .peer
            .receipt
            .lock()
            .map_err(|_| std::io::Error::other("peer receipt lock poisoned"))?,
        current
    );
    assert_eq!(fixture.store.recovery_anchor().await?, cut);
    assert!(fixture.writer.checkpoint_fenced());
    assert!(!fixture.store.commit_gate.commit_allowed());

    let different = observation(
        ObjectiveSenderObservationKind::History,
        "{\"retained\":true }",
    );
    assert!(matches!(
        sender.retain_observation(&ticket, &different).await,
        Err(ObjectiveSenderError::Writer(
            ProductionWriterError::CheckpointFenced
        ))
    ));
    fixture
        .peer
        .verifier
        .revoked
        .store(/*val*/ true, Ordering::SeqCst);
    assert!(matches!(
        sender.retain_observation(&ticket, &observed).await,
        Err(ObjectiveSenderError::Writer(
            ProductionWriterError::AuthorityRejected(_)
        ))
    ));
    assert_eq!(
        fixture
            .peer
            .commands
            .lock()
            .map_err(|_| std::io::Error::other("peer command lock poisoned"))?
            .as_slice(),
        &[CognitiveCheckpointCommand::ReadHead]
    );
    assert_eq!(fixture.store.recovery_anchor().await?, cut);
    assert!(fixture.writer.checkpoint_fenced());
    Ok(())
}

#[tokio::test]
async fn fenced_sender_retry_cannot_promote_dirty_after_unknown_sqlite_settlement() -> TestResult<()>
{
    let fixture = ManagedFixture::new().await;
    let sender = fixture.sender();
    let ticket = sender.retain_before_send(request()).await?;
    sender.mark_send_started(&ticket).await?;
    let observed = observation(
        ObjectiveSenderObservationKind::History,
        "{\"retained\":true}",
    );
    sender.retain_observation(&ticket, &observed).await?;

    // This legitimate original-owner commit has no independent Current ACK.
    fixture
        .writer
        .admit("not-checkpointed", "fixture", "{}")
        .await?;
    let cut = fixture.store.recovery_anchor().await?;
    let dirty = fixture
        .peer
        .receipt
        .lock()
        .map_err(|_| std::io::Error::other("peer receipt lock poisoned"))?
        .clone();
    assert_eq!(dirty.head.phase, CognitiveCheckpointPhase::Dirty);
    assert_ne!(dirty.head.last_current, cut);

    let store = fixture.store.clone();
    let (ready_tx, ready_rx) = tokio::sync::oneshot::channel();
    let owner_work = tokio::spawn(async move {
        let attempt = store.commit_gate.transition_attempt();
        let mut transaction = store.begin_write_transaction().await?;
        // Drop before Transaction queues rollback when the task is cancelled.
        let _settlement = attempt;
        sqlx::query("CREATE TABLE objective_sender_unsettled_probe (value INTEGER)")
            .execute(&mut *transaction)
            .await?;
        ready_tx
            .send(())
            .map_err(|_| std::io::Error::other("test observer ended"))?;
        std::future::pending::<()>().await;
        Ok::<(), TestError>(())
    });
    if let Err(error) = ready_rx.await {
        owner_work.await??;
        return Err(error.into());
    }
    owner_work.abort();
    assert!(matches!(owner_work.await, Err(error) if error.is_cancelled()));
    assert!(fixture.writer.checkpoint_fenced());
    fixture
        .peer
        .commands
        .lock()
        .map_err(|_| std::io::Error::other("peer command lock poisoned"))?
        .clear();

    assert!(matches!(
        sender.retain_observation(&ticket, &observed).await,
        Err(ObjectiveSenderError::AcknowledgementUnknown)
    ));
    assert_eq!(
        fixture
            .peer
            .commands
            .lock()
            .map_err(|_| std::io::Error::other("peer command lock poisoned"))?
            .as_slice(),
        &[CognitiveCheckpointCommand::ReadHead]
    );
    assert_eq!(
        *fixture
            .peer
            .receipt
            .lock()
            .map_err(|_| std::io::Error::other("peer receipt lock poisoned"))?,
        dirty
    );
    assert_eq!(fixture.store.recovery_anchor().await?, cut);
    let rolled_back: i64 = sqlx::query_scalar(
        "SELECT COUNT(*) FROM sqlite_schema WHERE name = 'objective_sender_unsettled_probe'",
    )
    .fetch_one(fixture.store.observation_pool())
    .await?;
    assert_eq!(rolled_back, 0);
    assert!(fixture.writer.checkpoint_fenced());
    assert!(!fixture.store.commit_gate.commit_allowed());
    assert!(matches!(
        sender.mark_send_started(&ticket).await,
        Err(ObjectiveSenderError::SendPermissionUnavailable)
    ));
    assert!(matches!(
        sender.retain_local_cancellation(&ticket).await,
        Err(ObjectiveSenderError::LocalCancellationUnavailable)
    ));
    Ok(())
}
