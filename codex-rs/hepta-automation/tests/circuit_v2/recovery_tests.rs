use super::*;
use codex_hepta_automation::CircuitActivationStateV2;
use pretty_assertions::assert_eq;

type TestResult = Result<(), Box<dyn std::error::Error>>;

#[tokio::test]
async fn expired_claim_reopens_for_original_readback_without_another_ready_activation() -> TestResult
{
    let fixture = Fixture::new();
    let store = AutomationStore::open(&fixture.layout).await?;
    let definition = definition();
    let input = digest("original-observation");
    let old = fence();
    store
        .register_circuit_definition_v2(&definition, /*registered_at_ms*/ 100)
        .await?;
    store
        .start_circuit_run_v2(
            "recover",
            &definition,
            &input,
            &fleet_lease(&definition),
            /*now_ms*/ 101,
        )
        .await?;
    let claimed = store
        .claim_next_circuit_activation_v2(
            "recover", &old, /*now_ms*/ 102, /*lease_duration_ms*/ 5,
        )
        .await?
        .ok_or("missing claim")?;
    drop(store);

    let store = AutomationStore::open(&fixture.layout).await?;
    let mut next = old.clone();
    next.generation += 1;
    next.fencing_token = "recovered-fence".to_string();
    let before = store.circuit_run_v2("recover").await?;
    // The old entry only claims ready work; it cannot recover the existing one.
    assert_eq!(
        store
            .claim_next_circuit_activation_v2(
                "recover", &next, /*now_ms*/ 108, /*lease_duration_ms*/ 10
            )
            .await?,
        None
    );
    assert_eq!(store.circuit_run_v2("recover").await?, before);
    let recovery = store
        .claim_circuit_reconciliation_v2(
            "recover",
            claimed.activation_id,
            &input,
            &next,
            /*now_ms*/ 108,
            /*lease_duration_ms*/ 10,
        )
        .await?;
    assert_eq!(recovery.activation, claimed);
    assert_eq!(
        recovery.run.next_activation_id,
        before.ok_or("missing run")?.next_activation_id
    );
    assert_eq!(recovery.run.lease_expires_at_ms, Some(118));
    assert_eq!(
        store.circuit_run_v2("recover").await?,
        Some(recovery.run.clone())
    );
    assert_eq!(
        store
            .claim_next_circuit_activation_v2(
                "recover", &next, /*now_ms*/ 109, /*lease_duration_ms*/ 10
            )
            .await?,
        None
    );
    // A repeated readback claim keeps the same lease, state and request.
    assert_eq!(
        store
            .claim_circuit_reconciliation_v2(
                "recover",
                claimed.activation_id,
                &input,
                &next,
                /*now_ms*/ 109,
                /*lease_duration_ms*/ 100
            )
            .await?,
        recovery
    );
    let result = completion(
        "retained-observe",
        Some("e-observe-decide"),
        CircuitNodeRoleV2::Observe,
        &definition.route_policy_digest,
    );
    assert!(matches!(
        store
            .complete_circuit_activation_v2(
                "recover",
                claimed.activation_id,
                &old,
                &result,
                /*now_ms*/ 110
            )
            .await,
        Err(TaskFlowError::StaleFence)
    ));
    let advanced = store
        .complete_circuit_activation_v2(
            "recover",
            claimed.activation_id,
            &next,
            &result,
            /*now_ms*/ 110,
        )
        .await?;
    assert_eq!(
        advanced.completed.state,
        CircuitActivationStateV2::Completed
    );
    assert_eq!(
        advanced.next_activation.ok_or("missing successor")?.node_id,
        "decide"
    );
    assert_eq!(
        store
            .circuit_activation_v2("recover", claimed.activation_id)
            .await?
            .ok_or("missing original")?
            .completion,
        Some(result)
    );
    Ok(())
}

#[tokio::test]
async fn recovery_refusals_preserve_run_and_activation() -> TestResult {
    let fixture = Fixture::new();
    let store = AutomationStore::open(&fixture.layout).await?;
    let definition = definition();
    let input = digest("original-input");
    let old = fence();
    store
        .register_circuit_definition_v2(&definition, /*registered_at_ms*/ 100)
        .await?;
    store
        .start_circuit_run_v2(
            "bound",
            &definition,
            &input,
            &fleet_lease(&definition),
            /*now_ms*/ 101,
        )
        .await?;
    // Ready work is not an unknown claimed computation.
    assert!(
        store
            .claim_circuit_reconciliation_v2(
                "bound", /*activation_id*/ 1, &input, &old, /*now_ms*/ 102,
                /*lease_duration_ms*/ 5
            )
            .await
            .is_err()
    );
    let claimed = store
        .claim_next_circuit_activation_v2(
            "bound", &old, /*now_ms*/ 102, /*lease_duration_ms*/ 5,
        )
        .await?
        .ok_or("missing claim")?;
    let before = store.circuit_run_v2("bound").await?;
    let mut successor = old.clone();
    successor.generation += 1;
    successor.fencing_token = "next-fence".to_string();
    let wrong = digest("other-input");
    for (id, expected, candidate, now, duration) in [
        (claimed.activation_id, &input, &successor, 106, 5), // live other fence
        (claimed.activation_id, &input, &old, 108, 5),       // expired generation reused
        (claimed.activation_id, &wrong, &successor, 108, 5),
        (claimed.activation_id + 1, &input, &successor, 108, 5),
        (claimed.activation_id, &input, &successor, 108, 0),
        (claimed.activation_id, &input, &old, 101, 5), // clock before claim
        (claimed.activation_id, &input, &successor, 100_000, 5), // Fleet expiry
        (claimed.activation_id, &input, &successor, u64::MAX, 5),
    ] {
        assert!(
            store
                .claim_circuit_reconciliation_v2("bound", id, expected, candidate, now, duration)
                .await
                .is_err()
        );
        assert_eq!(store.circuit_run_v2("bound").await?, before);
        assert_eq!(
            store
                .circuit_activation_v2("bound", claimed.activation_id)
                .await?,
            Some(claimed.clone())
        );
    }
    // A higher generation cannot lower an already established owner epoch.
    successor.owner_epoch += 1;
    store
        .claim_circuit_reconciliation_v2(
            "bound",
            claimed.activation_id,
            &input,
            &successor,
            /*now_ms*/ 108,
            /*lease_duration_ms*/ 5,
        )
        .await?;
    let updated = store.circuit_run_v2("bound").await?;
    let mut lower_epoch = old;
    lower_epoch.generation = successor.generation + 1;
    assert!(
        store
            .claim_circuit_reconciliation_v2(
                "bound",
                claimed.activation_id,
                &input,
                &lower_epoch,
                /*now_ms*/ 114,
                /*lease_duration_ms*/ 5
            )
            .await
            .is_err()
    );
    assert_eq!(store.circuit_run_v2("bound").await?, updated);
    Ok(())
}
