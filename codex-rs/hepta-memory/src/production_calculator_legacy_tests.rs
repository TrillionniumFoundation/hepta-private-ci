//! Source16d Calculator wire bytes survive actual SQLite close/reopen.
//! Private fixture permits reproduce old target ACKs, never public authority.

use super::*;
use codex_hepta_operations::OperationIntentV1;
use pretty_assertions::assert_eq;

#[tokio::test]
async fn legacy_calculator_observations_survive_reopen_without_new_retirement_authority()
-> TestResult {
    let temp = tempfile::tempdir()?;
    let owner = AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2d71")?;
    for (case, outcome) in [
        ("applied", LocalReconcileOutcome::Committed),
        ("not-applied", LocalReconcileOutcome::Rejected),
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
        let (payload, identity, mut target) = fixture()?;
        if outcome == LocalReconcileOutcome::Rejected {
            let mut rejected: serde_json::Value = serde_json::from_str(&target.receipt)?;
            rejected["result"] = serde_json::json!({
                "status": "not_applied", "reason": "revision_conflict", "current_revision": 1
            });
            target.receipt = serde_json::to_string(&rejected)?;
        }
        let operation = prepare(&writer, payload.clone(), &identity).await?;
        let terminal = CalculatorTerminalReceipt::from_json(&payload, &target.receipt)?;
        // Source16d persisted receipt.as_str(), with no current envelope.
        writer
            .lease
            .reconcile_calculator_terminal(&operation, &terminal, terminal.as_str())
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
            1,
        )
        .await?;
        assert_eq!(
            reopened
                .retained_calculator_terminal_receipt(&operation)
                .await?,
            Some(target.receipt.clone())
        );
        assert_eq!(
            reopened.status(&operation).await?,
            match outcome {
                LocalReconcileOutcome::Committed => LocalOutcomeState::Committed,
                LocalReconcileOutcome::Rejected => LocalOutcomeState::Rejected,
                LocalReconcileOutcome::StillIndeterminate =>
                    return Err("nonterminal fixture".into()),
            }
        );
        assert!(
            reopened
                .retire_calculator_receipt(&target, &operation)
                .await
                .is_err()
        );
        assert_eq!(reopened.recovery_anchor().await?, before);
        let raw: String = sqlx::query_scalar(
            "SELECT payload_json FROM cognitive_local_events
             WHERE lease_id = ? AND occurrence_key = ?
               AND event_kind IN ('reconcile_committed', 'reconcile_rejected')",
        )
        .bind(LEASE)
        .bind(&operation)
        .fetch_one(&reopened_store.pool)
        .await?;
        assert_eq!(raw, target.receipt);

        reopened.release().await?;
        drop(reopened);
        let successor = ProductionDurableWriter::open_with_live_verifier(
            reopened_store,
            source(&owner, 2)?,
            Arc::new(Verifier),
            LEASE,
            2,
        )
        .await?;
        let successor_anchor = successor.recovery_anchor().await?;
        assert_eq!(
            successor
                .retained_calculator_terminal_receipt(&operation)
                .await?,
            Some(target.receipt.clone())
        );
        assert!(
            successor
                .retire_calculator_receipt(&target, &operation)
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
async fn legacy_calculator_raw_terminal_and_original_typed_ack_survive_full_chain_reopen()
-> TestResult {
    let temp = tempfile::tempdir()?;
    let fleet_path = temp.path().join("fleet");
    crate::cognitive_test_support::create_private_fleet_root(&fleet_path)?;
    let fleet = HeptaFleetRoot::parse(fleet_path.canonicalize()?)?;
    let owner = AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2d72")?;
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
    let (payload, identity, target) = fixture()?;
    target.lose_first_ack.store(false, Ordering::SeqCst);
    let operation = prepare(&writer, payload.clone(), &identity).await?;
    let terminal = CalculatorTerminalReceipt::from_json(&payload, &target.receipt)?;
    writer
        .lease
        .reconcile_calculator_terminal(&operation, &terminal, terminal.as_str())
        .await?;
    assert!(
        writer
            .retire_calculator_receipt(&target, &operation)
            .await
            .is_err()
    );
    assert_eq!(target.retirements.load(Ordering::SeqCst), 0);
    // Reproduce the original source owner's actual typed target-ACK path as
    // historical fixture data. The public recovery API cannot mint this permit.
    let request = writer
        .observation_request(&operation, target.destination_id())
        .await?;
    let permit = CalculatorRetirementPermit {
        request,
        receipt: target.receipt.clone(),
    };
    let acknowledgement = target.retire_calculator_receipt(&permit)?;
    let expected = acknowledgement.record().clone();
    writer
        .finish_application_retirement(&acknowledgement, false)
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
        1,
    )
    .await?;
    let mut transaction = reopened_store.observation_pool().begin().await?;
    let retained = reopened
        .lease
        .retained_application_retirement_ack_transaction(
            &mut transaction,
            &operation,
            crate::CALCULATOR_EVALUATE_TOPIC_V1,
        )
        .await?;
    transaction.rollback().await?;
    assert_eq!(retained, Some(expected));
    assert_eq!(
        reopened
            .retained_calculator_terminal_receipt(&operation)
            .await?,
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
    assert!(
        reopened
            .retire_calculator_receipt(&target, &operation)
            .await
            .is_err()
    );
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
async fn legacy_calculator_compatibility_rejects_foreign_topic_binding_and_malformed_envelope()
-> TestResult {
    let temp = tempfile::tempdir()?;
    let owner = AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2d73")?;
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
        let (payload, identity, target) = fixture()?;
        let original = calculator_operation_intent(
            &identity,
            &payload,
            StableId::new(owner.as_str())?,
            Generation::new(1)?,
        )?;
        let operation_id = if case == "foreign-operation" {
            StableId::new("another-calculator-operation")?
        } else {
            original.operation_id().clone()
        };
        let destination = if case == "foreign-destination" {
            StableId::new(
                "trill.calculator:11111111111111111111111111111111:2:33333333333333333333333333333333",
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
            crate::CALCULATOR_EVALUATE_TOPIC_V1
        };
        let queued = writer
            .prepare_operation(intent, topic, payload.clone())
            .await?;
        let operation = queued.occurrence_key;
        writer
            .mark_indeterminate(&operation, "historical Calculator fixture observation")
            .await?;
        let terminal = CalculatorTerminalReceipt::from_json(&payload, &target.receipt)?;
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
                .reconcile_calculator_terminal(&operation, &terminal, &event_payload)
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
                .retained_calculator_terminal_receipt(&operation)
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
