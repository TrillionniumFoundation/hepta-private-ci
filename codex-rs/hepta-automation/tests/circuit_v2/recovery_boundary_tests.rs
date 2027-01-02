use super::*;
use pretty_assertions::assert_eq;
use tokio::sync::Barrier;

type TestResult = Result<(), Box<dyn std::error::Error>>;

#[tokio::test]
async fn initial_and_recovery_leases_stop_at_fleet_expiry() -> TestResult {
    let fixture = Fixture::new();
    let store = AutomationStore::open(&fixture.layout).await?;
    let definition = definition();
    let input = digest("fleet-bounded-input");
    let mut fleet = fleet_lease(&definition);
    fleet.expires_at_ms = 120;
    store
        .register_circuit_definition_v2(&definition, /*registered_at_ms*/ 100)
        .await?;

    for (run_id, initial_duration) in [("initial-bound", 1_000), ("recovery-bound", 5)] {
        store
            .start_circuit_run_v2(run_id, &definition, &input, &fleet, /*now_ms*/ 101)
            .await?;
        let original_fence = fence();
        let claimed = store
            .claim_next_circuit_activation_v2(
                run_id,
                &original_fence,
                /*now_ms*/ 102,
                initial_duration,
            )
            .await?
            .ok_or("missing initial claim")?;
        let mut expected = store.circuit_run_v2(run_id).await?.ok_or("missing run")?;
        let mut current_fence = original_fence;
        if run_id == "recovery-bound" {
            current_fence.generation += 1;
            current_fence.fencing_token = "bounded-recovery-fence".to_string();
            expected.owner_id = Some(current_fence.owner_id.clone());
            expected.owner_epoch = Some(current_fence.owner_epoch);
            expected.generation = Some(current_fence.generation);
            expected.fencing_token = Some(current_fence.fencing_token.clone());
            expected.updated_at_ms = 108;
            let recovered = store
                .claim_circuit_reconciliation_v2(
                    run_id,
                    claimed.activation_id,
                    &input,
                    &current_fence,
                    /*now_ms*/ 108,
                    /*lease_duration_ms*/ 1_000,
                )
                .await?;
            assert_eq!(recovered.activation, claimed);
        }
        expected.lease_expires_at_ms = Some(fleet.expires_at_ms);
        assert_eq!(store.circuit_run_v2(run_id).await?, Some(expected.clone()));

        // The final valid millisecond permits readback but cannot renew the lease.
        let readback = store
            .claim_circuit_reconciliation_v2(
                run_id,
                claimed.activation_id,
                &input,
                &current_fence,
                /*now_ms*/ 119,
                /*lease_duration_ms*/ 1_000,
            )
            .await?;
        assert_eq!(readback.run, expected);
        assert_eq!(readback.activation, claimed);
        assert!(
            store
                .claim_circuit_reconciliation_v2(
                    run_id,
                    claimed.activation_id,
                    &input,
                    &current_fence,
                    /*now_ms*/ 120,
                    /*lease_duration_ms*/ 1_000,
                )
                .await
                .is_err()
        );
        assert_eq!(store.circuit_run_v2(run_id).await?, Some(expected));
        assert_eq!(
            store
                .circuit_activation_v2(run_id, claimed.activation_id)
                .await?,
            Some(claimed)
        );
    }
    Ok(())
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn concurrent_recovery_connections_choose_one_fence_without_dispatch() -> TestResult {
    let fixture = Fixture::new();
    let first = AutomationStore::open(&fixture.layout).await?;
    let second = AutomationStore::open(&fixture.layout).await?;
    let definition = definition();
    let input = digest("contended-original-input");
    first
        .register_circuit_definition_v2(&definition, /*registered_at_ms*/ 100)
        .await?;
    first
        .start_circuit_run_v2(
            "contended",
            &definition,
            &input,
            &fleet_lease(&definition),
            /*now_ms*/ 101,
        )
        .await?;
    let old = fence();
    let claimed = first
        .claim_next_circuit_activation_v2(
            "contended",
            &old,
            /*now_ms*/ 102,
            /*lease_duration_ms*/ 5,
        )
        .await?
        .ok_or("missing original claim")?;
    let before = first
        .circuit_run_v2("contended")
        .await?
        .ok_or("missing run")?;
    let mut left = old.clone();
    left.generation += 1;
    left.fencing_token = "left-recovery-token".to_string();
    let mut right = left.clone();
    right.fencing_token = "right-recovery-token".to_string();
    let barrier = Barrier::new(/*n*/ 2);
    let (left_result, right_result) = tokio::join!(
        async {
            barrier.wait().await;
            first
                .claim_circuit_reconciliation_v2(
                    "contended",
                    claimed.activation_id,
                    &input,
                    &left,
                    /*now_ms*/ 108,
                    /*lease_duration_ms*/ 10,
                )
                .await
        },
        async {
            barrier.wait().await;
            second
                .claim_circuit_reconciliation_v2(
                    "contended",
                    claimed.activation_id,
                    &input,
                    &right,
                    /*now_ms*/ 108,
                    /*lease_duration_ms*/ 10,
                )
                .await
        }
    );
    let (winner, winner_fence, loser_fence) = match (left_result, right_result) {
        (Ok(recovery), Err(TaskFlowError::StaleFence)) => (recovery, left, right),
        (Err(TaskFlowError::StaleFence), Ok(recovery)) => (recovery, right, left),
        results => panic!("expected exactly one recovery winner, got {results:?}"),
    };
    let mut expected = before;
    expected.owner_id = Some(winner_fence.owner_id.clone());
    expected.owner_epoch = Some(winner_fence.owner_epoch);
    expected.generation = Some(winner_fence.generation);
    expected.fencing_token = Some(winner_fence.fencing_token.clone());
    expected.lease_expires_at_ms = Some(118);
    expected.updated_at_ms = 108;
    assert_eq!(winner.run, expected);
    assert_eq!(winner.activation, claimed);
    for store in [&first, &second] {
        assert_eq!(
            store.circuit_run_v2("contended").await?,
            Some(expected.clone())
        );
        assert_eq!(
            store
                .circuit_activation_v2("contended", claimed.activation_id)
                .await?,
            Some(claimed.clone())
        );
        assert_eq!(
            store
                .claim_next_circuit_activation_v2(
                    "contended",
                    &winner_fence,
                    /*now_ms*/ 109,
                    /*lease_duration_ms*/ 10,
                )
                .await?,
            None
        );
    }
    let result = completion(
        "original-owner-readback",
        Some("e-observe-decide"),
        CircuitNodeRoleV2::Observe,
        &definition.route_policy_digest,
    );
    assert!(matches!(
        second
            .complete_circuit_activation_v2(
                "contended",
                claimed.activation_id,
                &loser_fence,
                &result,
                /*now_ms*/ 110,
            )
            .await,
        Err(TaskFlowError::StaleFence)
    ));
    let completed = first
        .complete_circuit_activation_v2(
            "contended",
            claimed.activation_id,
            &winner_fence,
            &result,
            /*now_ms*/ 110,
        )
        .await?;
    assert_eq!(completed.completed.completion, Some(result));
    assert_eq!(
        completed
            .next_activation
            .ok_or("missing successor")?
            .activation_id,
        claimed.activation_id + 1
    );
    assert_eq!(
        first.circuit_run_v2("contended").await?,
        second.circuit_run_v2("contended").await?
    );
    Ok(())
}

#[tokio::test]
async fn new_claim_and_completion_reject_clock_regression_without_mutation() -> TestResult {
    let fixture = Fixture::new();
    let store = AutomationStore::open(&fixture.layout).await?;
    let definition = definition();
    let run_id = "clock-regression";
    let owner = fence();
    store
        .register_circuit_definition_v2(&definition, /*now_ms*/ 100)
        .await?;
    store
        .start_circuit_run_v2(
            run_id,
            &definition,
            &digest("original-input"),
            &fleet_lease(&definition),
            /*now_ms*/ 101,
        )
        .await?;
    let ready_run = store.circuit_run_v2(run_id).await?;
    let ready = store
        .circuit_activation_v2(run_id, /*activation_id*/ 1)
        .await?;
    for now_ms in [0, 100] {
        assert!(matches!(
            store
                .claim_next_circuit_activation_v2(
                    run_id, &owner, now_ms, /*lease_duration_ms*/ 10,
                )
                .await,
            Err(TaskFlowError::StaleFence)
        ));
    }
    assert_eq!(store.circuit_run_v2(run_id).await?, ready_run);
    assert_eq!(
        store
            .circuit_activation_v2(run_id, /*activation_id*/ 1)
            .await?,
        ready
    );

    // Millisecond resolution permits equal-time transitions.
    let claimed = store
        .claim_next_circuit_activation_v2(
            run_id, &owner, /*now_ms*/ 101, /*lease_duration_ms*/ 10,
        )
        .await?
        .ok_or("missing equal-time claim")?;
    let claimed_run = store.circuit_run_v2(run_id).await?;
    let result = completion(
        "original-result",
        Some("e-observe-decide"),
        CircuitNodeRoleV2::Observe,
        &definition.route_policy_digest,
    );
    for now_ms in [0, 100] {
        assert!(matches!(
            store
                .complete_circuit_activation_v2(
                    run_id,
                    claimed.activation_id,
                    &owner,
                    &result,
                    now_ms,
                )
                .await,
            Err(TaskFlowError::StaleFence)
        ));
    }
    assert_eq!(store.circuit_run_v2(run_id).await?, claimed_run);
    assert_eq!(
        store
            .circuit_activation_v2(run_id, claimed.activation_id)
            .await?,
        Some(claimed.clone())
    );
    assert_eq!(
        store
            .circuit_activation_v2(run_id, claimed.activation_id + 1)
            .await?,
        None
    );

    let completed = store
        .complete_circuit_activation_v2(
            run_id,
            claimed.activation_id,
            &owner,
            &result,
            /*now_ms*/ 101,
        )
        .await?;
    let successor = completed
        .next_activation
        .clone()
        .ok_or("missing successor")?;
    let completed_run = store.circuit_run_v2(run_id).await?;
    store.close().await;
    let reopened = AutomationStore::open(&fixture.layout).await?;

    // Cold readback of committed history remains available with an older clock.
    let mut expected_replay = completed;
    expected_replay.next_activation = None;
    assert_eq!(
        reopened
            .complete_circuit_activation_v2(
                run_id,
                claimed.activation_id,
                &owner,
                &result,
                /*now_ms*/ 0,
            )
            .await?,
        expected_replay
    );
    assert!(matches!(
        reopened
            .claim_next_circuit_activation_v2(
                run_id, &owner, /*now_ms*/ 100, /*lease_duration_ms*/ 10,
            )
            .await,
        Err(TaskFlowError::StaleFence)
    ));
    assert_eq!(reopened.circuit_run_v2(run_id).await?, completed_run);
    assert_eq!(
        reopened
            .circuit_activation_v2(run_id, claimed.activation_id)
            .await?,
        Some(expected_replay.completed)
    );
    assert_eq!(
        reopened
            .circuit_activation_v2(run_id, successor.activation_id)
            .await?,
        Some(successor.clone())
    );
    let forward_claim = reopened
        .claim_next_circuit_activation_v2(
            run_id, &owner, /*now_ms*/ 102, /*lease_duration_ms*/ 10,
        )
        .await?
        .ok_or("missing later claim")?;
    assert_eq!(
        reopened
            .circuit_activation_v2(run_id, successor.activation_id)
            .await?,
        Some(forward_claim)
    );
    Ok(())
}

#[tokio::test]
async fn new_completion_cannot_precede_the_reconciled_run() -> TestResult {
    let fixture = Fixture::new();
    let store = AutomationStore::open(&fixture.layout).await?;
    let definition = definition();
    let run_id = "reconciled-clock";
    let input = digest("original-reconciliation-input");
    let old = fence();
    store
        .register_circuit_definition_v2(&definition, /*now_ms*/ 100)
        .await?;
    store
        .start_circuit_run_v2(
            run_id,
            &definition,
            &input,
            &fleet_lease(&definition),
            /*now_ms*/ 101,
        )
        .await?;
    let claimed = store
        .claim_next_circuit_activation_v2(
            run_id, &old, /*now_ms*/ 102, /*lease_duration_ms*/ 5,
        )
        .await?
        .ok_or("missing original claim")?;
    let mut current = old;
    current.generation += 1;
    current.fencing_token = "reconciled-clock-fence".to_string();
    let recovered = store
        .claim_circuit_reconciliation_v2(
            run_id,
            claimed.activation_id,
            &input,
            &current,
            /*now_ms*/ 108,
            /*lease_duration_ms*/ 10,
        )
        .await?;
    assert_eq!(recovered.activation, claimed);
    let result = completion(
        "reconciled-result",
        Some("e-observe-decide"),
        CircuitNodeRoleV2::Observe,
        &definition.route_policy_digest,
    );
    // These times are no earlier than the original claim, but precede the
    // new owner's run frontier. Checking only the activation would miss them.
    for now_ms in [102, 107] {
        assert!(matches!(
            store
                .complete_circuit_activation_v2(
                    run_id,
                    claimed.activation_id,
                    &current,
                    &result,
                    now_ms,
                )
                .await,
            Err(TaskFlowError::StaleFence)
        ));
    }
    store.close().await;
    let reopened = AutomationStore::open(&fixture.layout).await?;
    assert_eq!(reopened.circuit_run_v2(run_id).await?, Some(recovered.run));
    assert_eq!(
        reopened
            .circuit_activation_v2(run_id, claimed.activation_id)
            .await?,
        Some(claimed.clone())
    );
    assert_eq!(
        reopened
            .circuit_activation_v2(run_id, claimed.activation_id + 1)
            .await?,
        None
    );
    let completed = reopened
        .complete_circuit_activation_v2(
            run_id,
            claimed.activation_id,
            &current,
            &result,
            /*now_ms*/ 108,
        )
        .await?;
    assert_eq!(
        reopened
            .circuit_activation_v2(run_id, claimed.activation_id)
            .await?,
        Some(completed.completed)
    );
    assert_eq!(
        reopened
            .circuit_activation_v2(run_id, claimed.activation_id + 1)
            .await?,
        completed.next_activation
    );
    Ok(())
}
