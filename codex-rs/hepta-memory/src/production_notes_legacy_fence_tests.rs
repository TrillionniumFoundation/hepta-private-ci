//! Source16d raw Fence receipts and actual recorded exclusions/ACKs.
//! The historical-row builder is test-only; public settlement stays strict.

use super::*;
use crate::NotesDocumentState;
use codex_hepta_operations::OperationIntentV1;
use pretty_assertions::assert_eq;

fn source_fence_receipt(payload: &str, identity: &NotesTargetIdentity) -> TestResult<String> {
    let request: serde_json::Value = serde_json::from_str(payload)?;
    let revision = request["expected_revision"]
        .as_u64()
        .ok_or("expected revision")?;
    Ok(serde_json::json!({
        "schema_version": 1,
        "target": identity,
        "operation_id": request["operation_id"],
        "payload_sha256": Sha256Digest::for_bytes(payload.as_bytes()).as_str(),
        "result": {
            "status": "fenced",
            "original_operation_id": request["original_operation_id"],
            "original_payload_sha256": request["original_payload_sha256"],
            "previous_revision": revision,
            "revision": revision.checked_add(1).ok_or("fixture revision overflow")?,
            "text_sha256": Sha256Digest::for_bytes(b"").as_str(),
        }
    })
    .to_string())
}

#[tokio::test]
async fn legacy_notes_fence_history_reopens_without_new_settlement_or_retirement_authority()
-> TestResult {
    let temp = tempfile::tempdir()?;
    let owner = AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2d74")?;
    for (case, excluded, acknowledged, committed) in [
        ("raw-only", false, false, true),
        ("original-exclusion", true, false, true),
        ("original-ack", false, true, true),
        ("original-exclusion-and-ack", true, true, true),
        ("not-fenced", false, false, false),
    ] {
        let fleet_path = temp.path().join(case);
        crate::cognitive_test_support::create_private_fleet_root(&fleet_path)?;
        let fleet = HeptaFleetRoot::parse(fleet_path.canonicalize()?)?;
        let layout = fleet.layout().agent(&owner);
        let store = CognitiveStore::open(&layout).await?;
        let authority = source(&owner, 1)?;
        let writer = ProductionDurableWriter::open_with_live_verifier(
            store.clone(),
            authority.clone(),
            Arc::new(Verifier),
            LEASE,
            1,
        )
        .await?;
        let (original_payload, identity, _) = fixture()?;
        let original = prepare(&writer, original_payload.clone(), &identity).await?;
        let cancellation = writer
            .prepare_notes_cancellation(&original, "original-cancel")
            .await?;
        let retained = writer
            .retained_operation(&cancellation.occurrence_key)
            .await?
            .ok_or("retained original cancellation")?;
        assert_eq!(retained.topic, crate::NOTES_FENCE_TOPIC_V1);
        writer
            .mark_indeterminate(&cancellation.occurrence_key, "source-era lost fence reply")
            .await?;
        let applied_receipt = source_fence_receipt(&retained.payload_json, &identity)?;
        let applied: serde_json::Value = serde_json::from_str(&applied_receipt)?;
        let document = NotesDocumentState {
            target: identity.clone(),
            revision: applied["result"]["revision"].as_u64().ok_or("revision")?,
            text_sha256: Sha256Digest::for_bytes(b""),
            receipt_pending: false,
        };
        let receipt = if committed {
            applied_receipt
        } else {
            let mut rejected = applied;
            rejected["result"] = serde_json::json!({
                "status": "not_fenced", "reason": "revision_conflict", "current_revision": 3
            });
            rejected.to_string()
        };
        let terminal = NotesTerminalReceipt::from_json(&retained.payload_json, &receipt)?;
        writer
            .lease
            .reconcile_notes_terminal(&cancellation.occurrence_key, &terminal, terminal.as_str())
            .await?;
        let target = Observer {
            destination: identity.destination_id(),
            receipt: receipt.clone(),
            observations: AtomicUsize::new(0),
            retirements: AtomicUsize::new(0),
            lose_first_ack: AtomicBool::new(false),
        };
        let before_rejection = writer.recovery_anchor().await?;
        assert!(
            writer
                .settle_notes_original_from_fence(&original, &cancellation.occurrence_key,)
                .await
                .is_err()
        );
        assert!(
            writer
                .retire_notes_receipt(&target, &cancellation.occurrence_key)
                .await
                .is_err()
        );
        assert_eq!(writer.recovery_anchor().await?, before_rejection);
        assert_eq!(target.retirements.load(Ordering::SeqCst), 0);
        if excluded {
            let (event_id, event_sha256): (String, String) = sqlx::query_as(
                "SELECT event_id, event_sha256 FROM cognitive_local_events
                 WHERE lease_id = ? AND occurrence_key = ? AND event_kind = 'reconcile_committed'",
            )
            .bind(LEASE)
            .bind(&cancellation.occurrence_key)
            .fetch_one(&store.pool)
            .await?;
            let proof = crate::production_notes::NotesFenceProof::from_committed_event(
                &original,
                &original_payload,
                &cancellation.occurrence_key,
                &retained.payload_json,
                &event_id,
                &Sha256Digest::parse(event_sha256)?,
                &receipt,
            )?;
            crate::local_lease_outbox::notes_legacy_test_support::append_source_era_notes_exclusion(
                &writer.lease, &proof,
            ).await?;
        }
        let expected_ack = if acknowledged {
            // Reproduce the old source owner's actual typed target ACK. This
            // private fixture permit is unavailable through recovery APIs.
            let request = writer
                .observation_request(&cancellation.occurrence_key, &identity.destination_id())
                .await?;
            let permit = NotesRetirementPermit {
                request,
                receipt: receipt.clone(),
            };
            let acknowledgement = target.retire_notes_receipt(&permit)?;
            let expected = acknowledgement.record().clone();
            writer
                .finish_application_retirement(&acknowledgement, false)
                .await?;
            Some(expected)
        } else {
            None
        };
        let before = writer.recovery_anchor().await?;
        drop(writer);
        store.close().await;
        let reopened_store = CognitiveStore::open(&layout).await?;
        let reopened = ProductionDurableWriter::open_with_live_verifier(
            reopened_store.clone(),
            authority,
            Arc::new(Verifier),
            LEASE,
            1,
        )
        .await?;
        assert_eq!(
            reopened.status(&original).await?,
            if excluded {
                LocalOutcomeState::Rejected
            } else {
                LocalOutcomeState::Indeterminate
            }
        );
        assert_eq!(
            reopened.retained_notes_terminal_receipt(&original).await?,
            None
        );
        assert_eq!(
            reopened
                .retained_notes_terminal_receipt(&cancellation.occurrence_key)
                .await?,
            Some(receipt.clone())
        );
        if committed {
            let mut transaction = reopened_store.observation_pool().begin().await?;
            let actual_ack = reopened
                .lease
                .retained_application_retirement_ack_transaction(
                    &mut transaction,
                    &cancellation.occurrence_key,
                    crate::NOTES_FENCE_TOPIC_V1,
                )
                .await?;
            transaction.rollback().await?;
            assert_eq!(actual_ack, expected_ack);
            reopened.validate_notes_document_read(&document).await?;
            assert!(
                reopened
                    .validate_notes_document_read(&NotesDocumentState {
                        revision: 0,
                        ..document.clone()
                    })
                    .await
                    .is_err()
            );
            assert!(
                reopened
                    .validate_notes_document_read(&NotesDocumentState {
                        text_sha256: Sha256Digest::for_bytes(b"foreign same-revision content"),
                        ..document.clone()
                    })
                    .await
                    .is_err()
            );
        }
        let raw: String = sqlx::query_scalar(
            "SELECT payload_json FROM cognitive_local_events
             WHERE lease_id = ? AND occurrence_key = ?
               AND event_kind IN ('reconcile_committed', 'reconcile_rejected')",
        )
        .bind(LEASE)
        .bind(&cancellation.occurrence_key)
        .fetch_one(&reopened_store.pool)
        .await?;
        assert_eq!(raw, receipt);
        if excluded {
            let raw_settlement: String = sqlx::query_scalar(
                "SELECT payload_json FROM cognitive_local_events
                 WHERE lease_id = ? AND occurrence_key = ? AND event_kind = 'notes_fence_excluded'",
            )
            .bind(LEASE)
            .bind(&original)
            .fetch_one(&reopened_store.pool)
            .await?;
            let settlement: serde_json::Value = serde_json::from_str(&raw_settlement)?;
            assert_eq!(
                settlement["disposition"],
                "original_excluded_by_committed_fence"
            );
            assert_eq!(
                settlement["cancellation_operation_id"],
                cancellation.occurrence_key
            );
            assert!(settlement.get("status").is_none());
        }
        assert!(
            reopened
                .retire_notes_receipt(&target, &cancellation.occurrence_key)
                .await
                .is_err()
        );
        assert_eq!(reopened.recovery_anchor().await?, before);
        assert_eq!(
            (
                target.observations.load(Ordering::SeqCst),
                target.retirements.load(Ordering::SeqCst)
            ),
            (0, usize::from(acknowledged))
        );
    }
    Ok(())
}

#[tokio::test]
async fn legacy_notes_fence_rejects_foreign_topic_binding_and_malformed_envelope() -> TestResult {
    let temp = tempfile::tempdir()?;
    let owner = AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2d75")?;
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
            source(&owner, 1)?,
            Arc::new(Verifier),
            LEASE,
            1,
        )
        .await?;
        let (original_payload, identity, _) = fixture()?;
        let original_id = prepare(&writer, original_payload, &identity).await?;
        let original = writer
            .retained_operation(&original_id)
            .await?
            .ok_or("original Notes request")?;
        let (payload, intent) =
            crate::production_notes::cancellation_payload(&original, "cancel-legacy-negative")?;
        let operation_id = if case == "foreign-operation" {
            StableId::new("foreign-cancellation-operation")?
        } else {
            intent.operation_id().clone()
        };
        let destination = if case == "foreign-destination" {
            StableId::new(
                "trill.notes:11111111111111111111111111111111:7:33333333333333333333333333333333",
            )?
        } else {
            intent.destination_id().clone()
        };
        let altered = OperationIntentV1::new(
            operation_id,
            intent.subject_id().clone(),
            destination,
            intent.payload_digest(),
            intent.scope_digest(),
            intent.policy_generation(),
            intent.expected_predecessor(),
        )?;
        let topic = if case == "foreign-topic" {
            "fixture.unrelated.topic"
        } else {
            crate::NOTES_FENCE_TOPIC_V1
        };
        let queued = writer
            .prepare_operation(altered, topic, payload.clone())
            .await?;
        let operation = queued.occurrence_key;
        writer
            .mark_indeterminate(&operation, "historical Fence fixture observation")
            .await?;
        let receipt = source_fence_receipt(&payload, &identity)?;
        let terminal = NotesTerminalReceipt::from_json(&payload, &receipt)?;
        if case == "foreign-topic" {
            writer
                .lease
                .reconcile_with_payload(
                    operation.clone(),
                    LocalReconcileOutcome::Committed,
                    receipt,
                )
                .await?;
        } else {
            let event_payload = if case == "malformed-envelope" {
                let request = writer
                    .observation_request(&operation, &identity.destination_id())
                    .await?;
                let (_, journal) = terminal_journal::encode_terminal_observation(
                    &request,
                    TerminalObservation::Committed { receipt: &receipt },
                )?;
                let mut malformed: serde_json::Value = serde_json::from_str(&journal)?;
                malformed["namespace"] = serde_json::json!("foreign_terminal_namespace");
                malformed.to_string()
            } else {
                receipt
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
    }
    Ok(())
}
