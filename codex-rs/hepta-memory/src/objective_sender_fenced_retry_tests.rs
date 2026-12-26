//! Recovery after a permanent pool fence never grants a new send or mutation.

use super::test_support::*;
use super::*;
use pretty_assertions::assert_eq;
use std::sync::atomic::AtomicBool;

type TestError = Box<dyn std::error::Error + Send + Sync>;
type TestResult<T> = std::result::Result<T, TestError>;

#[tokio::test]
async fn fenced_retention_keeps_duplicate_keys_but_cannot_mint_a_new_ticket() -> TestResult<()> {
    let fixture = Fixture::new().await;
    *fixture
        .checkpoint
        .mode
        .lock()
        .map_err(|_| std::io::Error::other("checkpoint mode lock poisoned"))? =
        CheckpointMode::Refuse;
    let sender = fixture.sender();
    assert!(matches!(
        sender.retain_before_send(request()).await,
        Err(ObjectiveSenderError::AcknowledgementUnknown)
    ));
    assert!(fixture.writer.checkpoint_fenced());
    let retained = fixture.store.recovery_anchor().await?;
    let calls = fixture
        .checkpoint
        .seen
        .lock()
        .map_err(|_| std::io::Error::other("checkpoint record lock poisoned"))?
        .len();

    let original_request = request();
    let original: serde_json::Value = serde_json::from_slice(original_request.exact_original())?;
    let mut distinct = original.clone();
    distinct["issuer_id"] = serde_json::json!("another-objective-issuer");
    distinct["key_epoch"] = serde_json::json!(4);
    distinct["message_id"] = serde_json::json!("another-objective-message");
    distinct["sequence"] = serde_json::json!(8);
    distinct["body"]["run_id"] = serde_json::json!("another-objective-run");
    let decode = |value: &serde_json::Value| -> TestResult<ObjectiveSenderRequest> {
        Ok(ObjectiveSenderRequest::from_original(
            serde_json::to_string(value)?,
            original_request.origin().clone(),
        )?)
    };

    let mut same_run = distinct.clone();
    same_run["body"]["run_id"] = original["body"]["run_id"].clone();
    let mut same_message = distinct.clone();
    same_message["issuer_id"] = original["issuer_id"].clone();
    same_message["key_epoch"] = original["key_epoch"].clone();
    same_message["message_id"] = original["message_id"].clone();
    let mut same_sequence = distinct.clone();
    same_sequence["issuer_id"] = original["issuer_id"].clone();
    same_sequence["key_epoch"] = original["key_epoch"].clone();
    same_sequence["sequence"] = original["sequence"].clone();

    // A read-only duplicate classification still requires the original live authority.
    fixture
        .verifier
        .revoked
        .store(/*val*/ true, Ordering::SeqCst);
    assert!(matches!(
        sender.retain_before_send(request()).await,
        Err(ObjectiveSenderError::Writer(
            ProductionWriterError::AuthorityRejected(_)
        ))
    ));
    fixture
        .verifier
        .revoked
        .store(/*val*/ false, Ordering::SeqCst);
    for duplicate in [&original, &same_run, &same_message, &same_sequence] {
        assert!(matches!(
            sender.retain_before_send(decode(duplicate)?).await,
            Err(ObjectiveSenderError::AlreadyRetained)
        ));
    }
    assert!(matches!(
        sender.retain_before_send(decode(&distinct)?).await,
        Err(ObjectiveSenderError::Writer(
            ProductionWriterError::CheckpointFenced
        ))
    ));
    assert!(matches!(
        sender.recover_pending(decode(&distinct)?).await,
        Err(ObjectiveSenderError::Missing)
    ));
    assert!(fixture.writer.checkpoint_fenced());
    assert_eq!(fixture.store.recovery_anchor().await?, retained);
    assert_eq!(
        fixture
            .checkpoint
            .seen
            .lock()
            .map_err(|_| std::io::Error::other("checkpoint record lock poisoned"))?
            .len(),
        calls
    );
    Ok(())
}

#[tokio::test]
async fn fenced_observation_retry_reacknowledges_only_exact_retained_bytes() -> TestResult<()> {
    let fixture = Fixture::new().await;
    let sender = fixture.sender();
    let ticket = sender.retain_before_send(request()).await?;
    sender.mark_send_started(&ticket).await?;
    let observed = observation(
        ObjectiveSenderObservationKind::History,
        "{\"status\":\"retained\"}",
    );
    *fixture
        .checkpoint
        .mode
        .lock()
        .map_err(|_| std::io::Error::other("checkpoint mode lock poisoned"))? =
        CheckpointMode::Refuse;
    assert!(matches!(
        sender.retain_observation(&ticket, &observed).await,
        Err(ObjectiveSenderError::AcknowledgementUnknown)
    ));
    let retained = fixture.store.recovery_anchor().await?;
    assert!(fixture.writer.checkpoint_fenced());
    *fixture
        .checkpoint
        .mode
        .lock()
        .map_err(|_| std::io::Error::other("checkpoint mode lock poisoned"))? =
        CheckpointMode::Accept;
    let before_retry = fixture
        .checkpoint
        .seen
        .lock()
        .map_err(|_| std::io::Error::other("checkpoint record lock poisoned"))?
        .len();

    assert!(matches!(
        sender
            .retain_observation_checked(&ticket, &observed, |_| {
                Err(ObjectiveSenderError::ObservationConflict)
            })
            .await,
        Err(ObjectiveSenderError::ObservationConflict)
    ));
    assert_eq!(
        fixture
            .checkpoint
            .seen
            .lock()
            .map_err(|_| std::io::Error::other("checkpoint record lock poisoned"))?
            .len(),
        before_retry
    );
    sender
        .retain_observation_checked(&ticket, &observed, |snapshot| {
            if snapshot.observations.as_slice() == std::slice::from_ref(&observed)
                && !snapshot.locally_cancelled
            {
                Ok(())
            } else {
                Err(ObjectiveSenderError::IdentityMismatch)
            }
        })
        .await?;
    assert_eq!(fixture.store.recovery_anchor().await?, retained);
    assert!(fixture.writer.checkpoint_fenced());

    // Parsed JSON equality cannot replace the retained event's exact bytes.
    let different_bytes = observation(
        ObjectiveSenderObservationKind::History,
        "{\"status\":\"retained\" }",
    );
    assert!(matches!(
        sender.retain_observation(&ticket, &different_bytes).await,
        Err(ObjectiveSenderError::Writer(
            ProductionWriterError::CheckpointFenced
        ))
    ));
    assert_eq!(
        fixture
            .checkpoint
            .seen
            .lock()
            .map_err(|_| std::io::Error::other("checkpoint record lock poisoned"))?
            .len(),
        before_retry + 1
    );
    let recovered = sender.recover_pending(request()).await?;
    sender.retain_observation(&recovered, &observed).await?;
    assert!(matches!(
        sender.mark_send_started(&recovered).await,
        Err(ObjectiveSenderError::SendPermissionUnavailable)
    ));
    assert!(matches!(
        sender.retain_local_cancellation(&recovered).await,
        Err(ObjectiveSenderError::LocalCancellationUnavailable)
    ));
    assert!(sender.snapshot(&recovered).await?.observations == vec![observed]);
    assert_eq!(fixture.store.recovery_anchor().await?, retained);
    assert!(fixture.writer.checkpoint_fenced());
    Ok(())
}

#[tokio::test]
async fn fenced_local_cancellation_reack_preserves_rows_and_never_rearms() -> TestResult<()> {
    let fixture = Fixture::new().await;
    let sender = fixture.sender();
    let ticket = sender.retain_before_send(request()).await?;
    *fixture
        .checkpoint
        .mode
        .lock()
        .map_err(|_| std::io::Error::other("checkpoint mode lock poisoned"))? =
        CheckpointMode::Refuse;
    assert!(matches!(
        sender.retain_local_cancellation(&ticket).await,
        Err(ObjectiveSenderError::AcknowledgementUnknown)
    ));
    let retained = fixture.store.recovery_anchor().await?;
    let calls = fixture
        .checkpoint
        .seen
        .lock()
        .map_err(|_| std::io::Error::other("checkpoint record lock poisoned"))?
        .len();
    *fixture
        .checkpoint
        .mode
        .lock()
        .map_err(|_| std::io::Error::other("checkpoint mode lock poisoned"))? =
        CheckpointMode::Accept;
    sender.retain_local_cancellation(&ticket).await?;
    assert!(fixture.writer.checkpoint_fenced());
    assert_eq!(fixture.store.recovery_anchor().await?, retained);
    assert_eq!(
        fixture
            .checkpoint
            .seen
            .lock()
            .map_err(|_| std::io::Error::other("checkpoint record lock poisoned"))?
            .len(),
        calls + 1
    );
    let snapshot = sender.snapshot(&ticket).await?;
    assert!(snapshot.locally_cancelled);
    assert!(snapshot.observations.is_empty());
    assert!(matches!(
        sender.mark_send_started(&ticket).await,
        Err(ObjectiveSenderError::SendPermissionUnavailable)
    ));
    assert!(matches!(
        sender
            .retain_observation(
                &ticket,
                &observation(ObjectiveSenderObservationKind::History, "{}"),
            )
            .await,
        Err(ObjectiveSenderError::ObservationConflict)
    ));
    assert_eq!(fixture.store.recovery_anchor().await?, retained);
    Ok(())
}

#[derive(Default)]
struct PublicationOnlyCheckpoint {
    called: AtomicBool,
}

impl ObjectiveSenderCheckpoint for PublicationOnlyCheckpoint {
    async fn acknowledge_current(
        &self,
        current: &CognitiveRecoveryAnchor,
        _writer: &ObjectiveSenderWriterFence,
    ) -> Result<CognitiveRecoveryAnchor, ObjectiveSenderCheckpointError> {
        self.called.store(/*val*/ true, Ordering::SeqCst);
        Ok(current.clone())
    }
}

#[tokio::test]
async fn fenced_retry_never_calls_a_publication_only_checkpoint() -> TestResult<()> {
    let fixture = Fixture::new().await;
    let sender = fixture.sender();
    let ticket = sender.retain_before_send(request()).await?;
    sender.mark_send_started(&ticket).await?;
    let observed = observation(
        ObjectiveSenderObservationKind::History,
        "{\"retained\":true}",
    );
    *fixture
        .checkpoint
        .mode
        .lock()
        .map_err(|_| std::io::Error::other("checkpoint mode lock poisoned"))? =
        CheckpointMode::Refuse;
    assert!(matches!(
        sender.retain_observation(&ticket, &observed).await,
        Err(ObjectiveSenderError::AcknowledgementUnknown)
    ));
    assert!(fixture.writer.checkpoint_fenced());
    let cut = fixture.store.recovery_anchor().await?;
    let publication = Arc::new(PublicationOnlyCheckpoint::default());
    let retry = fixture
        .writer
        .objective_sender(Arc::clone(&publication), Duration::from_secs(/*secs*/ 2))?;
    assert!(matches!(
        retry.retain_observation(&ticket, &observed).await,
        Err(ObjectiveSenderError::AcknowledgementUnknown)
    ));
    assert!(!publication.called.load(Ordering::SeqCst));
    assert_eq!(fixture.store.recovery_anchor().await?, cut);
    assert!(retry.snapshot(&ticket).await?.observations == vec![observed]);
    assert!(fixture.writer.checkpoint_fenced());
    assert!(!fixture.store.commit_gate.commit_allowed());
    assert!(matches!(
        retry.mark_send_started(&ticket).await,
        Err(ObjectiveSenderError::SendPermissionUnavailable)
    ));
    assert!(matches!(
        retry.retain_local_cancellation(&ticket).await,
        Err(ObjectiveSenderError::LocalCancellationUnavailable)
    ));
    Ok(())
}
