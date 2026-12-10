use super::*;
use pretty_assertions::assert_eq;

type TestResult = Result<(), Box<dyn std::error::Error>>;

#[tokio::test]
async fn recovered_fence_replays_terminal_completion_after_both_leases_expire() -> TestResult {
    for role in [
        CircuitNodeRoleV2::ExitSuccess,
        CircuitNodeRoleV2::ExitFailure,
        CircuitNodeRoleV2::ExitAbstain,
        CircuitNodeRoleV2::ExitCancel,
    ] {
        let fixture = Fixture::new();
        let store = AutomationStore::open(&fixture.layout).await?;
        let definition = terminal_definition(role)?;
        let input = digest("recovered-terminal-input");
        let mut fleet = fleet_lease(&definition);
        fleet.expires_at_ms = 120;
        store
            .register_circuit_definition_v2(&definition, /*registered_at_ms*/ 100)
            .await?;
        store
            .start_circuit_run_v2(
                "recovered-terminal",
                &definition,
                &input,
                &fleet,
                /*now_ms*/ 101,
            )
            .await?;
        let original_fence = fence();
        let claimed = store
            .claim_next_circuit_activation_v2(
                "recovered-terminal",
                &original_fence,
                /*now_ms*/ 102,
                /*lease_duration_ms*/ 5,
            )
            .await?
            .ok_or("missing original claim")?;
        let mut recovered_fence = original_fence.clone();
        recovered_fence.owner_id = "recovered-owner".to_string();
        recovered_fence.generation += 1;
        recovered_fence.fencing_token = "recovered-terminal-fence".to_string();
        let recovered = store
            .claim_circuit_reconciliation_v2(
                "recovered-terminal",
                claimed.activation_id,
                &input,
                &recovered_fence,
                /*now_ms*/ 108,
                /*lease_duration_ms*/ 10,
            )
            .await?;
        assert_eq!(recovered.activation, claimed);
        assert_eq!(recovered.run.lease_expires_at_ms, Some(118));
        let evidence = completion(
            "recovered-terminal-readback",
            /*selected*/ None,
            role,
            &definition.route_policy_digest,
        );
        let completed = store
            .complete_circuit_activation_v2(
                "recovered-terminal",
                claimed.activation_id,
                &recovered_fence,
                &evidence,
                /*now_ms*/ 109,
            )
            .await?;
        let persisted_run = store.circuit_run_v2("recovered-terminal").await?;
        store.close().await;
        let reopened = AutomationStore::open(&fixture.layout).await?;
        for now_ms in [118, fleet.expires_at_ms, fleet.expires_at_ms + 1] {
            let replay = reopened
                .complete_circuit_activation_v2(
                    "recovered-terminal",
                    claimed.activation_id,
                    &recovered_fence,
                    &evidence,
                    now_ms,
                )
                .await?;
            assert_eq!(replay, completed);
            assert!(matches!(
                reopened
                    .complete_circuit_activation_v2(
                        "recovered-terminal",
                        claimed.activation_id,
                        &original_fence,
                        &evidence,
                        now_ms,
                    )
                    .await,
                Err(TaskFlowError::StaleFence)
            ));
        }
        let mut conflicting = evidence;
        conflicting.output_digest = digest("conflicting-recovered-output");
        assert!(matches!(
            reopened
                .complete_circuit_activation_v2(
                    "recovered-terminal",
                    claimed.activation_id,
                    &recovered_fence,
                    &conflicting,
                    fleet.expires_at_ms,
                )
                .await,
            Err(TaskFlowError::Conflict(_))
        ));
        assert_eq!(
            reopened.circuit_run_v2("recovered-terminal").await?,
            persisted_run
        );
        assert_eq!(
            reopened
                .circuit_activation_v2("recovered-terminal", claimed.activation_id)
                .await?,
            Some(completed.completed)
        );
        assert_eq!(
            reopened
                .circuit_activation_v2("recovered-terminal", claimed.activation_id + 1)
                .await?,
            None
        );
        reopened.close().await;
    }
    Ok(())
}
