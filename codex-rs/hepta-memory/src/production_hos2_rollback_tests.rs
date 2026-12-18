//! A lost device acknowledgement stays unknown until the original observation.
use super::*;
use pretty_assertions::assert_eq;

#[tokio::test]
async fn unknown_hos2_effect_rejects_generic_rollback_and_recovers_original_delivery() -> TestResult
{
    let temp = tempfile::tempdir()?;
    let fixture = Fixture::open(temp.path()).await?;
    let queued = fixture.prepare(OPERATION, 1).await?;
    let (binding, signed) = fixture.signed(&queued, 1).await?;
    fixture.device.lose_ack.store(true, Ordering::SeqCst);
    let outcome = fixture
        .dispatcher
        .dispatch(&fixture.writer, &signed, &binding, queued.clone())
        .await?;
    assert_eq!(outcome.state, LocalOutcomeState::Indeterminate);
    assert_eq!(fixture.device.calls.load(Ordering::SeqCst), 1);
    let device_record = fs::read(&fixture.device.path)?;
    let cut = fixture.writer.recovery_anchor().await?;
    assert!(matches!(
        fixture.writer.rollback_occurrence(OPERATION, "cancel after lost device reply").await,
        Err(ProductionWriterError::Local(LocalLeaseOutboxError::AccessDenied(reason)))
            if reason == "unknown external effects require observation before cancellation"
    ));
    assert!(matches!(
        fixture.writer.lease.revoke(OPERATION, "same generic alias").await,
        Err(LocalLeaseOutboxError::AccessDenied(reason))
            if reason == "unknown external effects require observation before cancellation"
    ));
    assert_eq!(
        fixture.writer.status(OPERATION).await?,
        LocalOutcomeState::Indeterminate
    );
    assert_eq!(fixture.writer.recovery_anchor().await?, cut);
    assert_eq!(fs::read(&fixture.device.path)?, device_record);
    assert_eq!(fixture.device.retire_calls.load(Ordering::SeqCst), 0);
    drop(fixture);

    let reopened = Fixture::open(temp.path()).await?;
    assert!(matches!(
        reopened.writer.rollback_occurrence(OPERATION, "reopen is not a terminal observation").await,
        Err(ProductionWriterError::Local(LocalLeaseOutboxError::AccessDenied(reason)))
            if reason == "unknown external effects require observation before cancellation"
    ));
    assert_eq!(reopened.writer.recovery_anchor().await?, cut);
    assert_eq!(fs::read(&reopened.device.path)?, device_record);
    assert_eq!(reopened.device.calls.load(Ordering::SeqCst), 0);
    assert_eq!(reopened.dispatcher.reconcile(&reopened.writer, 8).await?, 1);
    assert_eq!(
        reopened.writer.status(OPERATION).await?,
        LocalOutcomeState::Committed
    );
    assert_eq!(reopened.device.calls.load(Ordering::SeqCst), 0);
    assert_eq!(fs::read(&reopened.device.path)?, device_record);
    let (binding, fresh) = reopened.signed(&queued, 2).await?;
    assert!(
        reopened
            .dispatcher
            .dispatch(&reopened.writer, &fresh, &binding, queued)
            .await
            .is_err()
    );
    assert_eq!(reopened.device.calls.load(Ordering::SeqCst), 0);
    Ok(())
}

#[tokio::test]
async fn queued_hos2_cancellation_stays_local_without_entering_the_device() -> TestResult {
    let temp = tempfile::tempdir()?;
    let fixture = Fixture::open(temp.path()).await?;
    let queued = fixture.prepare(OPERATION, 1).await?;
    assert_eq!(
        fixture.writer.status(&queued.occurrence_key).await?,
        LocalOutcomeState::Queued
    );
    let cancelled = fixture
        .writer
        .rollback_occurrence(&queued.occurrence_key, "cancel queued budget before entry")
        .await?;
    assert_eq!(cancelled.state, LocalOutcomeState::RolledBack);
    assert!(!cancelled.external_effect);
    assert_eq!(
        fixture.writer.status(OPERATION).await?,
        LocalOutcomeState::RolledBack
    );
    assert_eq!(fixture.device.calls.load(Ordering::SeqCst), 0);
    assert_eq!(fixture.device.queries.load(Ordering::SeqCst), 0);
    assert_eq!(fixture.device.retire_calls.load(Ordering::SeqCst), 0);
    assert!(!fixture.device.path.exists());
    drop(fixture);
    let reopened = Fixture::open(temp.path()).await?;
    assert_eq!(
        reopened.writer.status(OPERATION).await?,
        LocalOutcomeState::RolledBack
    );
    assert_eq!(reopened.device.calls.load(Ordering::SeqCst), 0);
    assert!(!reopened.device.path.exists());
    Ok(())
}
