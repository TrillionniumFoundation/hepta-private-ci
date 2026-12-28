//! Actual old and current Notes representations in the same durable owner.
//! Application responses and authority below are explicit test fixtures.

use super::*;
use pretty_assertions::assert_eq;
use pretty_assertions::assert_ne;

struct HistoricalRetirementObserver {
    destination: String,
    receipt: String,
    operation_digest: Sha256Digest,
    acknowledgements: AtomicUsize,
}

impl ProductionOutboxTarget for HistoricalRetirementObserver {
    fn dispatch<'a>(&'a self, _: ProductionDispatchRequest) -> ProductionDispatchFuture<'a> {
        panic!("historical metadata retirement must not dispatch an effect")
    }
}

impl FinalUseProductionOutboxTarget for HistoricalRetirementObserver {
    fn destination_id(&self) -> &str {
        &self.destination
    }

    fn observe_terminal<'a>(
        &'a self,
        _: &'a ProductionDispatchRequest,
    ) -> ProductionTerminalObservationFuture<'a> {
        panic!("historical metadata retirement must not repeat application observation")
    }

    fn retire_notes_receipt(&self, permit: &NotesRetirementPermit) -> Result<(), String> {
        assert_eq!(permit.request().operation_digest, self.operation_digest);
        assert_eq!(permit.request().operation_destination_id, self.destination);
        assert_eq!(permit.receipt(), self.receipt);
        self.acknowledgements.fetch_add(/*val*/ 1, Ordering::SeqCst);
        Ok(())
    }
}

#[tokio::test]
async fn raw_and_typed_notes_terminals_survive_cold_read_floor_and_exact_retirement() -> TestResult
{
    for typed in [false, true] {
        let temp = tempfile::tempdir()?;
        let owner = AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2d62")?;
        let layout = crate::cognitive_test_support::layout(&temp, &owner);
        let store = CognitiveStore::open(&layout).await?;
        let authority = source(&owner, /*epoch*/ 1)?;
        let writer = ProductionDurableWriter::open_with_live_verifier(
            store.clone(),
            authority.clone(),
            Arc::new(Verifier),
            LEASE,
            /*generation*/ 1,
        )
        .await?;
        let (payload, identity, target) = fixture()?;
        target.lose_first_ack.store(/*val*/ false, Ordering::SeqCst);
        let operation = prepare(&writer, payload.clone(), &identity).await?;
        let request = writer
            .reconciliation_request(&operation, &identity.destination_id())
            .await?;
        let checked = NotesTerminalReceipt::from_json(&payload, &target.receipt)?;
        if typed {
            writer
                .settle_notes_terminal(&request, &target.receipt, LocalReconcileOutcome::Committed)
                .await?;
        } else {
            // The previous current writer appended this exact raw receipt
            // through the same private, typed application evidence owner.
            writer
                .lease
                .reconcile_notes_terminal(&operation, &checked, checked.as_str())
                .await?;
        }
        let event: String = sqlx::query_scalar(
            "SELECT payload_json FROM cognitive_local_events
             WHERE lease_id = ? AND occurrence_key = ? AND event_kind = 'reconcile_committed'",
        )
        .bind(LEASE)
        .bind(&operation)
        .fetch_one(&store.pool)
        .await?;
        assert_eq!(
            terminal_journal::is_typed_terminal_observation(&event)?,
            typed
        );
        assert_eq!(
            writer.retained_notes_terminal_receipt(&operation).await?,
            Some(target.receipt.clone())
        );
        let before = store.recovery_anchor().await?;
        writer.close().await?;
        store.close().await;

        let reopened_store = CognitiveStore::open(&layout).await?;
        let reopened = ProductionDurableWriter::open_with_live_verifier(
            reopened_store.clone(),
            authority,
            Arc::new(Verifier),
            LEASE,
            /*generation*/ 1,
        )
        .await?;
        assert_eq!(
            reopened.retained_notes_terminal_receipt(&operation).await?,
            Some(target.receipt.clone())
        );
        let (target_identity, revision, text_sha256) = checked.document_state()?;
        let document = crate::NotesDocumentState {
            target: target_identity,
            revision,
            text_sha256,
            receipt_pending: true,
        };
        reopened.validate_notes_document_read(&document).await?;
        assert!(
            reopened
                .validate_notes_document_read(&crate::NotesDocumentState {
                    revision: 0,
                    ..document
                })
                .await
                .is_err()
        );
        reopened.retire_notes_receipt(&target, &operation).await?;
        assert_eq!(target.retirements.load(Ordering::SeqCst), 1);
        assert_eq!(target.observations.load(Ordering::SeqCst), 0);
        assert_eq!(reopened_store.recovery_anchor().await?, before);
        reopened.close().await?;
        reopened_store.close().await;
    }
    Ok(())
}

#[tokio::test]
async fn recovered_notes_retirement_keeps_the_original_observation_digest() -> TestResult {
    let temp = tempfile::tempdir()?;
    let owner = AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2d63")?;
    let layout = crate::cognitive_test_support::layout(&temp, &owner);
    let store = CognitiveStore::open(&layout).await?;
    let writer = ProductionDurableWriter::open_with_live_verifier(
        store.clone(),
        source(&owner, /*epoch*/ 1)?,
        Arc::new(Verifier),
        LEASE,
        /*generation*/ 1,
    )
    .await?;
    let (payload, identity, response) = fixture()?;
    let operation = prepare(&writer, payload, &identity).await?;
    let original = writer
        .reconciliation_request(&operation, &identity.destination_id())
        .await?;
    writer
        .settle_notes_terminal(
            &original,
            &response.receipt,
            LocalReconcileOutcome::Committed,
        )
        .await?;
    let released = writer.release().await?;
    assert_eq!(released.state, "released");
    writer.close().await?;
    store.close().await;

    let successor_store = CognitiveStore::open(&layout).await?;
    let successor = ProductionDurableWriter::open_with_live_verifier(
        successor_store.clone(),
        source(&owner, /*epoch*/ 2)?,
        Arc::new(Verifier),
        LEASE,
        /*generation*/ 2,
    )
    .await?;
    let fresh = successor
        .reconciliation_request(&operation, &identity.destination_id())
        .await?;
    assert_ne!(fresh.operation_digest, original.operation_digest);
    let target = HistoricalRetirementObserver {
        destination: identity.destination_id(),
        receipt: response.receipt.clone(),
        operation_digest: original.operation_digest,
        acknowledgements: AtomicUsize::new(/*v*/ 0),
    };
    let before = successor_store.recovery_anchor().await?;
    assert_eq!(
        successor
            .retained_notes_terminal_receipt(&operation)
            .await?,
        Some(response.receipt)
    );
    successor.retire_notes_receipt(&target, &operation).await?;
    assert_eq!(target.acknowledgements.load(Ordering::SeqCst), 1);
    assert_eq!(successor_store.recovery_anchor().await?, before);
    successor.close().await?;
    successor_store.close().await;
    Ok(())
}
