//! Real SQLite compatibility for retained raw receipts and the typed writer.
//! Both paths retain the same application bytes; neither may replay an effect.

use super::*;
use crate::production_calculator::CalculatorTerminalReceipt;
use pretty_assertions::assert_eq;

#[tokio::test]
async fn calculator_typed_and_original_raw_terminal_survive_cold_read_and_exact_retirement()
-> TestResult {
    for original_raw in [false, true] {
        let temp = tempfile::tempdir()?;
        let fleet_path = temp.path().join("fleet");
        #[cfg(not(windows))]
        std::fs::create_dir(&fleet_path)?;
        #[cfg(windows)]
        crate::cognitive_test_support::prepare_private_fleet_root(&fleet_path)?;
        let fleet = HeptaFleetRoot::parse(fleet_path.canonicalize()?)?;
        let owner = AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2d22")?;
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
        target.lose_first_ack.store(false, Ordering::SeqCst);
        let operation = prepare(&writer, payload, &identity).await?;
        let request = writer
            .reconciliation_request(&operation, &identity.destination_id())
            .await?;
        if original_raw {
            // Recreate the retained raw-receipt profile through its real
            // private typed-observation owner, without modifying SQLite rows.
            let checked =
                CalculatorTerminalReceipt::from_json(&request.payload_json, &target.receipt)?;
            let result = writer
                .lease
                .reconcile_calculator_terminal(&operation, &checked, checked.as_str())
                .await?;
            assert_eq!(result.state, LocalOutcomeState::Committed);
        } else {
            let result = writer
                .settle_calculator_terminal(
                    &request,
                    &target.receipt,
                    LocalReconcileOutcome::Committed,
                )
                .await?;
            assert_eq!(result.state, LocalOutcomeState::Committed);
        }
        let retained: String = sqlx::query_scalar(
            "SELECT payload_json FROM cognitive_local_events
             WHERE lease_id = ? AND occurrence_key = ? AND event_kind = 'reconcile_committed'",
        )
        .bind(LEASE)
        .bind(&operation)
        .fetch_one(&store.pool)
        .await?;
        if original_raw {
            assert_eq!(retained, target.receipt);
        } else {
            let observation =
                terminal_journal::committed_terminal_observation(&request, &retained)?;
            assert_eq!(observation.receipt, target.receipt);
            assert_eq!(observation.operation_digest, request.operation_digest);
        }
        let cut = writer.recovery_anchor().await?;
        assert_eq!(
            writer
                .retained_calculator_terminal_receipt(&operation)
                .await?,
            Some(target.receipt.clone())
        );
        assert_eq!(writer.recovery_anchor().await?, cut);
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
        let before = reopened.recovery_anchor().await?;
        assert_eq!(
            reopened
                .retained_calculator_terminal_receipt(&operation)
                .await?,
            Some(target.receipt.clone())
        );
        assert_eq!(reopened.recovery_anchor().await?, before);
        reopened
            .retire_calculator_receipt(&target, &operation)
            .await?;
        assert_eq!(target.observations.load(Ordering::SeqCst), 0);
        assert_eq!(target.retirements.load(Ordering::SeqCst), 1);
        assert_eq!(
            reopened.status(&operation).await?,
            LocalOutcomeState::Committed
        );
        let events: i64 = sqlx::query_scalar(
            "SELECT COUNT(*) FROM cognitive_local_events
             WHERE lease_id = ? AND occurrence_key = ? AND event_kind = 'reconcile_committed'",
        )
        .bind(LEASE)
        .bind(&operation)
        .fetch_one(&reopened_store.pool)
        .await?;
        assert_eq!(events, 1);
        drop(reopened);
        reopened_store.close().await;
    }
    Ok(())
}
