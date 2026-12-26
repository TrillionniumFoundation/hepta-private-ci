//! Real SQLite COMMIT failure and original-owner reconciliation; no effects.

use super::*;
use sqlx::Connection;

#[tokio::test]
async fn concurrent_native_decide_completions_create_exactly_one_child_frame() {
    let heads = heads().await;
    let mut first = bind(&heads).await;
    let mut second = bind(&heads).await;
    let mut automation = Automation::new(&heads).await;
    let first_input = first
        .prepare_input(id("racing-request"), &[-Q, 0, 0])
        .unwrap();
    let second_input = second
        .prepare_input(id("racing-request"), &[-Q, 0, 0])
        .unwrap();
    assert_eq!(first_input.input_digest(), second_input.input_digest());
    let claimed = automation
        .start("native-decide-race", &first, &first_input)
        .await;
    let current_owners = owners(&heads);
    let (left, right) = tokio::join!(
        first.commit_decision(
            &automation.store,
            &current_owners,
            "native-decide-race",
            claimed.activation_id,
            &automation.fence,
            first_input,
            TIME
        ),
        second.commit_decision(
            &automation.store,
            &current_owners,
            "native-decide-race",
            claimed.activation_id,
            &automation.fence,
            second_input,
            TIME
        ),
    );
    let (frame, error) = match (left, right) {
        (Ok(frame), Err(error)) | (Err(error), Ok(frame)) => (frame, error),
        _ => panic!("exactly one first completion must create a frame"),
    };
    assert!(
        matches!(
            error,
            SharedRidgeCircuitErrorV1::HistoricalDecide { .. }
                | SharedRidgeCircuitErrorV1::Binding("frozen claimed Decide")
        ),
        "a late contender may observe Completed before its native computation: {error:?}"
    );
    if matches!(error, SharedRidgeCircuitErrorV1::HistoricalDecide { .. }) {
        assert_eq!(
            error.acknowledged_decision(),
            Some(frame.acknowledged_decision())
        );
    }
    let attempt = frame.decision_attempt().clone();
    let actual = frame.acknowledged_decision().clone();
    drop(frame);
    automation.reopen().await;
    assert_eq!(
        attempt
            .read_acknowledgement(&automation.store)
            .await
            .unwrap(),
        Some(actual)
    );
    let child = automation
        .store
        .circuit_activation_v2("native-decide-race", 2)
        .await
        .unwrap()
        .unwrap();
    assert_eq!(child.state, CircuitActivationStateV2::Ready);
    assert!(child.completion.is_none());
    assert!(
        automation
            .store
            .circuit_activation_v2("native-decide-race", 3)
            .await
            .unwrap()
            .is_none()
    );
}

#[tokio::test]
async fn dropping_polled_selected_future_closes_consumer_and_preserves_decide() {
    use std::future::Future;
    use std::task::Context;
    use std::task::Poll;
    use std::task::Waker;

    let heads = heads().await;
    let mut circuit = bind(&heads).await;
    let automation = Automation::new(&heads).await;
    let input = circuit
        .prepare_input(id("cancel-inflight"), &[-Q, 0, 0])
        .unwrap();
    let claimed = automation.start("cancel-inflight", &circuit, &input).await;
    let frame = circuit
        .commit_decision(
            &automation.store,
            &owners(&heads),
            "cancel-inflight",
            claimed.activation_id,
            &automation.fence,
            input,
            TIME,
        )
        .await
        .unwrap();
    let attempt = frame.decision_attempt().clone();
    let acknowledged = frame.acknowledged_decision().clone();
    let current_owners = owners(&heads);
    {
        let mut future =
            Box::pin(circuit.evaluate_selected(&automation.store, &current_owners, frame, TIME));
        let mut context = Context::from_waker(Waker::noop());
        assert!(
            matches!(future.as_mut().poll(&mut context), Poll::Pending),
            "the actual owner I/O must be in flight before cancellation"
        );
        // This drop occurs after polling, not merely before an async body starts.
    }
    assert!(matches!(
        circuit.prepare_input(id("closed-after-cancel"), &[0, 0, 0]),
        Err(SharedRidgeCircuitErrorV1::Binding("consumer closed"))
    ));
    assert_eq!(
        attempt
            .read_acknowledgement(&automation.store)
            .await
            .unwrap(),
        Some(acknowledged)
    );
    // Any begun durable owner operation remains historical truth. Cancellation
    // returned no advisory and is never interpreted as a new dispatch request.
}

#[tokio::test]
async fn renewed_run_fence_rejects_the_original_committed_frame() {
    let heads = heads().await;
    let mut circuit = bind(&heads).await;
    let automation = Automation::new(&heads).await;
    let input = circuit
        .prepare_input(id("lease-takeover"), &[-Q, 0, 0])
        .unwrap();
    let claimed = automation.start("lease-takeover", &circuit, &input).await;
    let frame = circuit
        .commit_decision(
            &automation.store,
            &owners(&heads),
            "lease-takeover",
            claimed.activation_id,
            &automation.fence,
            input,
            TIME,
        )
        .await
        .unwrap();
    let acknowledged = frame.acknowledged_decision().clone();
    let renewed = TaskFlowFence::new(
        automation.store.owner_agent_id().clone(),
        "new-owner",
        1,
        2,
        "new-fence",
    )
    .unwrap();
    let takeover = automation
        .store
        .claim_next_circuit_activation_v2(
            "lease-takeover",
            &renewed,
            /*now_ms*/ 200,
            /*lease_duration_ms*/ 100,
        )
        .await
        .unwrap()
        .unwrap();
    assert_eq!(takeover.node_id, "child-a");
    let error = circuit
        .evaluate_selected(
            &automation.store,
            &owners(&heads),
            frame,
            SharedRidgeCircuitTimeV1 {
                model_now: 50,
                automation_now_ms: 201,
            },
        )
        .await
        .err()
        .unwrap();
    assert_eq!(error.acknowledged_decision(), Some(&acknowledged));
    assert!(error.acknowledged_exit().is_none());
    assert_eq!(
        automation
            .store
            .circuit_activation_v2("lease-takeover", 2)
            .await
            .unwrap(),
        Some(takeover)
    );
    assert!(
        circuit
            .prepare_input(id("closed-after-takeover"), &[0, 0, 0])
            .is_err()
    );
}

#[tokio::test]
async fn deferred_decide_commit_failure_retains_attempt_without_child_and_reconciles_original() {
    let heads = heads().await;
    let mut circuit = bind(&heads).await;
    let mut automation = Automation::new(&heads).await;
    let input = circuit
        .prepare_input(id("commit-fault"), &[-8 * Q, 0, 0])
        .unwrap();
    let claimed = automation
        .start("decide-commit-fault", &circuit, &input)
        .await;
    let mut injection = fault(&automation.store, "decide-commit-fault", 1).await;

    // Qualify the fixture: its UPDATE and deferred-FK INSERT both succeed. The
    // failure occurs at COMMIT; rollback leaves the original activation claimed.
    let mut probe = injection.begin().await.unwrap();
    sqlx::query("UPDATE circuit_v2_activations SET state = 'completed' WHERE owner_agent_id = ? AND run_id = ? AND activation_id = 1")
        .bind(automation.store.owner_agent_id().as_str()).bind("decide-commit-fault")
        .execute(&mut *probe).await.unwrap();
    let pending: i64 = sqlx::query_scalar("SELECT count(*) FROM test_fault_rows")
        .fetch_one(&mut *probe)
        .await
        .unwrap();
    assert_eq!(pending, 1);
    assert!(probe.commit().await.is_err());
    let pending: i64 = sqlx::query_scalar("SELECT count(*) FROM test_fault_rows")
        .fetch_one(&mut injection)
        .await
        .unwrap();
    assert_eq!(pending, 0);

    let error = circuit
        .commit_decision(
            &automation.store,
            &owners(&heads),
            "decide-commit-fault",
            claimed.activation_id,
            &automation.fence,
            input,
            TIME,
        )
        .await
        .err()
        .unwrap();
    assert!(matches!(
        error,
        SharedRidgeCircuitErrorV1::DecideCommit { .. }
    ));
    assert!(error.acknowledged_decision().is_none());
    let attempt = error.decision_attempt().unwrap().clone();
    assert_eq!(
        attempt
            .read_acknowledgement(&automation.store)
            .await
            .unwrap(),
        None
    );
    assert_eq!(
        automation
            .store
            .circuit_activation_v2("decide-commit-fault", 1)
            .await
            .unwrap()
            .unwrap(),
        claimed
    );
    assert!(
        automation
            .store
            .circuit_activation_v2("decide-commit-fault", 2)
            .await
            .unwrap()
            .is_none()
    );
    assert!(matches!(
        circuit.prepare_input(id("closed"), &[0, 0, 0]),
        Err(SharedRidgeCircuitErrorV1::Binding("consumer closed"))
    ));
    clear_fault(&mut injection).await;
    injection.close().await.unwrap();
    automation.reopen().await;

    let renewed = TaskFlowFence::new(
        automation.store.owner_agent_id().clone(),
        "reconciliation-owner",
        1,
        2,
        "reconciliation-fence",
    )
    .unwrap();
    let recovered = automation
        .store
        .claim_circuit_reconciliation_v2(
            attempt.run_id(),
            attempt.activation_id(),
            attempt.input_digest(),
            &renewed,
            /*now_ms*/ 200,
            /*lease_duration_ms*/ 100,
        )
        .await
        .unwrap();
    assert_eq!(
        recovered.activation, claimed,
        "reconciliation retains the original claimed activation"
    );
    let advance = automation
        .store
        .complete_circuit_activation_v2(
            attempt.run_id(),
            attempt.activation_id(),
            &renewed,
            attempt.completion(),
            /*now_ms*/ 200,
        )
        .await
        .unwrap();
    assert_eq!(
        attempt
            .read_acknowledgement(&automation.store)
            .await
            .unwrap(),
        Some(advance.completed)
    );
    assert_eq!(
        advance.next_activation.unwrap().state,
        CircuitActivationStateV2::Ready
    );
    assert!(
        circuit
            .prepare_input(id("still-closed"), &[0, 0, 0])
            .is_err(),
        "reconciling an original numerical ACK does not grant another child frame"
    );
}

#[tokio::test]
async fn deferred_exit_commit_failure_discards_output_and_preserves_decide_receipt() {
    let heads = heads().await;
    let mut circuit = bind(&heads).await;
    let mut automation = Automation::new(&heads).await;
    let input = circuit
        .prepare_input(id("exit-fault"), &[-Q, 0, 0])
        .unwrap();
    let claimed = automation
        .start("exit-commit-fault", &circuit, &input)
        .await;
    let committed = circuit
        .commit_decision(
            &automation.store,
            &owners(&heads),
            "exit-commit-fault",
            claimed.activation_id,
            &automation.fence,
            input,
            TIME,
        )
        .await
        .unwrap();
    let acknowledged = committed.acknowledged_decision().clone();
    let attempt = committed.decision_attempt().clone();
    let mut injection = fault(&automation.store, "exit-commit-fault", 2).await;
    let error = circuit
        .evaluate_selected(&automation.store, &owners(&heads), committed, TIME)
        .await
        .err()
        .unwrap();
    assert_eq!(error.acknowledged_decision(), Some(&acknowledged));
    assert!(error.acknowledged_exit().is_none());
    let SharedRidgeCircuitErrorV1::AfterDecide { source, .. } = error else {
        panic!("expected post-Decide error")
    };
    let SharedRidgeCircuitErrorV1::ExitCommit {
        completion,
        acknowledged: exit,
        readback_error,
        ..
    } = *source
    else {
        panic!("expected true Exit commit failure")
    };
    assert!(exit.is_none());
    assert!(readback_error.is_none());
    let child = automation
        .store
        .circuit_activation_v2("exit-commit-fault", 2)
        .await
        .unwrap()
        .unwrap();
    assert_eq!(child.state, CircuitActivationStateV2::Claimed);
    assert!(child.completion.is_none());
    assert!(circuit.prepare_input(id("closed"), &[0, 0, 0]).is_err());
    clear_fault(&mut injection).await;
    injection.close().await.unwrap();
    automation.reopen().await;
    assert_eq!(
        attempt
            .read_acknowledgement(&automation.store)
            .await
            .unwrap(),
        Some(acknowledged)
    );
    let renewed = TaskFlowFence::new(
        automation.store.owner_agent_id().clone(),
        "reconciliation-owner",
        1,
        2,
        "reconciliation-fence",
    )
    .unwrap();
    let recovered = automation
        .store
        .claim_circuit_reconciliation_v2(
            "exit-commit-fault",
            2,
            &child.input_digest,
            &renewed,
            /*now_ms*/ 200,
            /*lease_duration_ms*/ 100,
        )
        .await
        .unwrap();
    assert_eq!(recovered.activation, child);
    let advance = automation
        .store
        .complete_circuit_activation_v2(
            "exit-commit-fault",
            2,
            &renewed,
            &completion,
            /*now_ms*/ 200,
        )
        .await
        .unwrap();
    assert_eq!(advance.run_state, CircuitRunStateV2::Succeeded);
    assert!(advance.next_activation.is_none());
    assert!(
        circuit
            .prepare_input(id("still-closed"), &[0, 0, 0])
            .is_err()
    );
}
