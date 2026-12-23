//! Persist the original raw Notes wire fixture without inventing a current
//! terminal-journal envelope. These are SQLite/source compatibility fixtures,
//! not production authority, real application I/O, or presentation proofs.

use super::*;
use crate::NotesDocumentState;
use codex_hepta_operations::OperationIntentV1;
use pretty_assertions::assert_eq;

#[tokio::test]
async fn legacy_notes_observations_survive_reopen_without_new_retirement_authority() -> TestResult {
    let temp = tempfile::tempdir()?;
    let owner = AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2d61")?;
    for (case, outcome) in [
        ("applied", LocalReconcileOutcome::Committed),
        ("not-applied", LocalReconcileOutcome::Rejected),
    ] {
        let fleet_path = temp.path().join(case);
        crate::cognitive_test_support::create_private_fleet_root(&fleet_path)?;
        let fleet = HeptaFleetRoot::parse(fleet_path.canonicalize()?)?;
        let layout = fleet.layout().agent(&owner);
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
        let (payload, identity, mut target) = fixture()?;
        let response: serde_json::Value = serde_json::from_str(&target.receipt)?;
        let document = NotesDocumentState {
            target: identity.clone(),
            revision: response["result"]["revision"].as_u64().ok_or("revision")?,
            text_sha256: Sha256Digest::parse(
                response["result"]["text_sha256"].as_str().ok_or("text")?,
            )?,
            receipt_pending: false,
        };
        if outcome == LocalReconcileOutcome::Rejected {
            let mut rejected = response;
            rejected["result"] = serde_json::json!({
                "status": "not_applied",
                "reason": "revision_conflict",
                "current_revision": 3
            });
            target.receipt = serde_json::to_string(&rejected)?;
        }
        let operation = prepare(&writer, payload.clone(), &identity).await?;
        let terminal = NotesTerminalReceipt::from_json(&payload, &target.receipt)?;
        // The source-era producer appended receipt.as_str() as the event
        // payload. Keep those exact bytes through the current append-only API.
        writer
            .lease
            .reconcile_notes_terminal(&operation, &terminal, terminal.as_str())
            .await?;
        assert_eq!(
            writer.status(&operation).await?,
            match outcome {
                LocalReconcileOutcome::Committed => LocalOutcomeState::Committed,
                LocalReconcileOutcome::Rejected => LocalOutcomeState::Rejected,
                LocalReconcileOutcome::StillIndeterminate =>
                    return Err("nonterminal fixture".into()),
            }
        );
        let before = writer.recovery_anchor().await?;
        drop(writer);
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
        reopened.validate_notes_document_read(&document).await?;
        let stale = NotesDocumentState {
            revision: 0,
            ..document.clone()
        };
        if outcome == LocalReconcileOutcome::Committed {
            assert!(reopened.validate_notes_document_read(&stale).await.is_err());
            assert!(
                reopened
                    .validate_notes_document_read(&NotesDocumentState {
                        text_sha256: Sha256Digest::for_bytes(
                            b"foreign content at the same revision"
                        ),
                        ..document.clone()
                    })
                    .await
                    .is_err()
            );
        } else {
            reopened.validate_notes_document_read(&stale).await?;
        }
        assert!(
            reopened
                .retire_notes_receipt(&target, &operation)
                .await
                .is_err()
        );
        assert_eq!(reopened.recovery_anchor().await?, before);
        let retained: String = sqlx::query_scalar(
            "SELECT payload_json FROM cognitive_local_events
             WHERE lease_id = ? AND occurrence_key = ?
               AND event_kind IN ('reconcile_committed', 'reconcile_rejected')",
        )
        .bind(LEASE)
        .bind(&operation)
        .fetch_one(&reopened_store.pool)
        .await?;
        assert_eq!(retained, target.receipt);

        reopened.release().await?;
        drop(reopened);
        let successor = ProductionDurableWriter::open_with_live_verifier(
            reopened_store,
            source(&owner, /*epoch*/ 2)?,
            Arc::new(Verifier),
            LEASE,
            /*generation*/ 2,
        )
        .await?;
        let successor_anchor = successor.recovery_anchor().await?;
        assert_eq!(
            successor
                .retained_notes_terminal_receipt(&operation)
                .await?,
            Some(target.receipt.clone())
        );
        assert!(
            successor
                .retire_notes_receipt(&target, &operation)
                .await
                .is_err()
        );
        assert_eq!(successor.recovery_anchor().await?, successor_anchor);
        assert_eq!(
            (
                target.observations.load(Ordering::SeqCst),
                target.retirements.load(Ordering::SeqCst)
            ),
            (0, 0)
        );
    }
    Ok(())
}

#[tokio::test]
async fn legacy_notes_raw_terminal_and_original_typed_ack_survive_full_chain_reopen() -> TestResult
{
    let temp = tempfile::tempdir()?;
    let fleet_path = temp.path().join("fleet");
    crate::cognitive_test_support::create_private_fleet_root(&fleet_path)?;
    let fleet = HeptaFleetRoot::parse(fleet_path.canonicalize()?)?;
    let owner = AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2d62")?;
    let layout = fleet.layout().agent(&owner);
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
    let terminal = NotesTerminalReceipt::from_json(&payload, &target.receipt)?;
    writer
        .lease
        .reconcile_notes_terminal(&operation, &terminal, terminal.as_str())
        .await?;
    // Reproduce the old source owner's actual typed target-ACK recording path
    // as historical fixture data. No public recovery API mints this permit.
    let request = writer
        .observation_request(&operation, target.destination_id())
        .await?;
    let permit = NotesRetirementPermit {
        request,
        receipt: target.receipt.clone(),
    };
    let acknowledgement = target.retire_notes_receipt(&permit)?;
    let expected = acknowledgement.record().clone();
    writer
        .finish_application_retirement(&acknowledgement, /*already_recorded*/ false)
        .await?;
    let before = writer.recovery_anchor().await?;
    drop(writer);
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
    let mut transaction = reopened_store.observation_pool().begin().await?;
    let retained = reopened
        .lease
        .retained_application_retirement_ack_transaction(
            &mut transaction,
            &operation,
            crate::NOTES_REPLACE_TOPIC_V1,
        )
        .await?;
    transaction.rollback().await?;
    assert_eq!(retained, Some(expected));
    assert_eq!(
        reopened.retained_notes_terminal_receipt(&operation).await?,
        Some(target.receipt.clone())
    );
    let raw: String = sqlx::query_scalar(
        "SELECT payload_json FROM cognitive_local_events
         WHERE lease_id = ? AND occurrence_key = ? AND event_kind = 'reconcile_committed'",
    )
    .bind(LEASE)
    .bind(&operation)
    .fetch_one(&reopened_store.pool)
    .await?;
    assert_eq!(raw, target.receipt);
    assert_eq!(reopened.recovery_anchor().await?, before);
    assert_eq!(
        (
            target.observations.load(Ordering::SeqCst),
            target.retirements.load(Ordering::SeqCst)
        ),
        (0, 1)
    );
    Ok(())
}

#[tokio::test]
async fn legacy_notes_compatibility_rejects_foreign_topic_binding_and_malformed_envelope()
-> TestResult {
    let temp = tempfile::tempdir()?;
    let owner = AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2d63")?;
    for case in [
        "foreign-topic",
        "foreign-operation",
        "foreign-destination",
        "malformed-envelope",
    ] {
        let fleet_path = temp.path().join(case);
        crate::cognitive_test_support::create_private_fleet_root(&fleet_path)?;
        let fleet = HeptaFleetRoot::parse(fleet_path.canonicalize()?)?;
        let store = CognitiveStore::open(&fleet.layout().agent(&owner)).await?;
        let writer = ProductionDurableWriter::open_with_live_verifier(
            store.clone(),
            source(&owner, /*epoch*/ 1)?,
            Arc::new(Verifier),
            LEASE,
            /*generation*/ 1,
        )
        .await?;
        let (payload, identity, target) = fixture()?;
        let original = notes_operation_intent(
            &identity,
            &payload,
            StableId::new(owner.as_str())?,
            Generation::new(/*value*/ 1)?,
        )?;
        let operation_id = if case == "foreign-operation" {
            StableId::new("another-original-operation")?
        } else {
            original.operation_id().clone()
        };
        let destination = if case == "foreign-destination" {
            StableId::new(
                "trill.notes:11111111111111111111111111111111:7:33333333333333333333333333333333",
            )?
        } else {
            original.destination_id().clone()
        };
        let intent = OperationIntentV1::new(
            operation_id,
            original.subject_id().clone(),
            destination,
            original.payload_digest(),
            original.scope_digest(),
            original.policy_generation(),
            original.expected_predecessor(),
        )?;
        let topic = if case == "foreign-topic" {
            "fixture.unrelated.topic"
        } else {
            crate::NOTES_REPLACE_TOPIC_V1
        };
        let queued = writer
            .prepare_operation(intent, topic, payload.clone())
            .await?;
        let operation = queued.occurrence_key;
        writer
            .mark_indeterminate(&operation, "historical fixture observation")
            .await?;
        let terminal = NotesTerminalReceipt::from_json(&payload, &target.receipt)?;
        if case == "foreign-topic" {
            writer
                .lease
                .reconcile_with_payload(
                    operation.clone(),
                    LocalReconcileOutcome::Committed,
                    target.receipt.clone(),
                )
                .await?;
        } else {
            let event_payload = if case == "malformed-envelope" {
                let request = writer
                    .observation_request(&operation, &identity.destination_id())
                    .await?;
                let (_, journal) = terminal_journal::encode_terminal_observation(
                    &request,
                    TerminalObservation::Committed {
                        receipt: &target.receipt,
                    },
                )?;
                let mut malformed: serde_json::Value = serde_json::from_str(&journal)?;
                malformed["namespace"] = serde_json::json!("foreign_terminal_namespace");
                serde_json::to_string(&malformed)?
            } else {
                target.receipt.clone()
            };
            writer
                .lease
                .reconcile_notes_terminal(&operation, &terminal, &event_payload)
                .await?;
        }
        let before = writer.recovery_anchor().await?;
        assert!(
            writer
                .retained_application_terminal_observation(&operation, topic)
                .await
                .is_err()
        );
        assert!(
            writer
                .retained_notes_terminal_receipt(&operation)
                .await
                .is_err()
        );
        assert_eq!(writer.recovery_anchor().await?, before);
        assert_eq!(
            (
                target.observations.load(Ordering::SeqCst),
                target.retirements.load(Ordering::SeqCst)
            ),
            (0, 0)
        );
    }
    Ok(())
}
