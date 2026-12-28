//! Actual source/fit/owner/native-route/Automation integration. All labels are
//! authenticated local Decisions; no full external teacher trajectory is implied.

use super::*;
use codex_hepta_agentd::AgentdSharedReplayHostV1;
use codex_hepta_agentd::LoadedSharedRidgeCircuitV1;
use codex_hepta_agentd::NumericObservationRidgeProfileV1;
use codex_hepta_agentd::SharedRidgeCellErrorV1;
use codex_hepta_agentd::SharedRidgeCircuitBranchV1;
use codex_hepta_agentd::SharedRidgeCircuitConfigV1;
use codex_hepta_agentd::SharedRidgeCircuitErrorV1;
use codex_hepta_agentd::SharedRidgeCircuitMemberV1;
use codex_hepta_agentd::SharedRidgeCircuitOwnersV1;
use codex_hepta_agentd::SharedRidgeCircuitTimeV1;
use codex_hepta_automation::AutomationStore;
use codex_hepta_automation::CircuitActivationStateV2;
use codex_hepta_automation::CircuitActivationV2;
use codex_hepta_automation::CircuitFleetLeaseRefV1;
use codex_hepta_automation::CircuitRunStateV2;
use codex_hepta_automation::TaskFlowFence;
use codex_hepta_neuron::CellHeadError;

#[path = "shared_ridge_circuit_fixture.rs"]
mod fixture;
use fixture::*;
#[path = "shared_ridge_circuit_failures.rs"]
mod failures;

#[tokio::test]
async fn fitted_route_commits_before_only_selected_child_and_cold_owner_readback() {
    let heads = heads().await;
    let mut hazardous = heads[2].member().await;
    let authority = heads[2].owners();
    let error = hazardous
        .replay
        .predict_ridge(
            &mut hazardous.model,
            authority.ledger,
            authority.artifacts,
            id("hazard-probe"),
            &[-8 * Q, 0, 0],
            /*now*/ 50,
        )
        .await
        .err()
        .unwrap();
    assert!(matches!(
        error,
        SharedRidgeCellErrorV1::Head(CellHeadError::OutputRangeViolation)
    ));
    drop(hazardous);
    let mut circuit = bind(&heads).await;
    assert!(circuit.definition().capability_set.is_empty());
    let input = circuit
        .prepare_input(id("query-left"), &[-8 * Q, 0, 0])
        .unwrap();
    let mut automation = Automation::new(&heads).await;
    let claimed = automation.start("cold-route", &circuit, &input).await;
    let committed = circuit
        .commit_decision(
            &automation.store,
            &owners(&heads),
            "cold-route",
            claimed.activation_id,
            &automation.fence,
            input,
            TIME,
        )
        .await
        .unwrap();
    let attempt = committed.decision_attempt().clone();
    let decide = committed.acknowledged_decision().clone();
    assert_eq!(decide.state, CircuitActivationStateV2::Completed);
    let ready = automation
        .store
        .circuit_activation_v2("cold-route", 2)
        .await
        .unwrap()
        .unwrap();
    assert_eq!(ready.state, CircuitActivationStateV2::Ready);
    assert_eq!(ready.node_id, "child-a");
    assert!(
        ready.completion.is_none(),
        "no child calculation is acknowledged before the second call"
    );
    drop(circuit);
    let mut reopened = Vec::new();
    for head in heads {
        reopened.push(head.cold_reopen().await);
    }
    automation.reopen().await;
    assert_eq!(
        attempt
            .read_acknowledgement(&automation.store)
            .await
            .unwrap(),
        Some(decide.clone())
    );
    let mut circuit = bind(&reopened).await;
    let result = circuit
        .evaluate_selected(&automation.store, &owners(&reopened), committed, TIME)
        .await
        .unwrap();
    assert_eq!(result.acknowledged_decision, decide);
    assert_eq!(result.selected_edge, id("route-a"));
    assert_eq!(result.output_action_ids, vec![id("read"), id("abstain")]);
    assert!(!result.router_output.abstain);
    assert_eq!(
        result.router_output.uncertainty_q24, 0,
        "first-hop uncertainty remains uncalibrated"
    );
    let output = result.child_output.unwrap();
    assert_eq!(output.cell_id, id("child-a"));
    assert!(output.action_logits_q24[0] > output.action_logits_q24[1]);
    assert!(!output.abstain);
    assert_eq!(
        automation
            .store
            .circuit_run_v2("cold-route")
            .await
            .unwrap()
            .unwrap()
            .state,
        CircuitRunStateV2::Succeeded
    );
    assert!(
        automation
            .store
            .circuit_activation_v2("cold-route", 3)
            .await
            .unwrap()
            .is_none()
    );

    // The same physically fitted child-b must fail when actually selected.
    let input = circuit
        .prepare_input(id("query-right"), &[8 * Q, 0, 0])
        .unwrap();
    let claimed = automation
        .start("selected-range-failure", &circuit, &input)
        .await;
    let frame = circuit
        .commit_decision(
            &automation.store,
            &owners(&reopened),
            "selected-range-failure",
            claimed.activation_id,
            &automation.fence,
            input,
            TIME,
        )
        .await
        .unwrap();
    let acknowledged = frame.acknowledged_decision().clone();
    let error = circuit
        .evaluate_selected(&automation.store, &owners(&reopened), frame, TIME)
        .await
        .err()
        .unwrap();
    assert_eq!(error.acknowledged_decision(), Some(&acknowledged));
    assert!(error.acknowledged_exit().is_none());
    assert_eq!(
        automation
            .store
            .circuit_activation_v2("selected-range-failure", 2)
            .await
            .unwrap()
            .unwrap()
            .state,
        CircuitActivationStateV2::Claimed
    );
    assert!(matches!(
        circuit.prepare_input(id("closed"), &[0, 0, 0]),
        Err(SharedRidgeCircuitErrorV1::Binding("consumer closed"))
    ));
}

#[tokio::test]
async fn native_margin_abstention_commits_read_only_abstain_exit() {
    let heads = heads().await;
    let mut circuit = bind(&heads).await;
    let automation = Automation::new(&heads).await;
    let input = circuit
        .prepare_input(id("equal-logits"), &[0, 0, 0])
        .unwrap();
    let claimed = automation.start("margin-abstain", &circuit, &input).await;
    let frame = circuit
        .commit_decision(
            &automation.store,
            &owners(&heads),
            "margin-abstain",
            claimed.activation_id,
            &automation.fence,
            input,
            TIME,
        )
        .await
        .unwrap();
    let result = circuit
        .evaluate_selected(&automation.store, &owners(&heads), frame, TIME)
        .await
        .unwrap();
    assert_eq!(result.selected_edge, id("route-abstain"));
    assert!(result.child_output.is_none());
    assert_eq!(result.acknowledged_exit.node_id, "exit-abstain");
    assert_eq!(
        automation
            .store
            .circuit_run_v2("margin-abstain")
            .await
            .unwrap()
            .unwrap()
            .state,
        CircuitRunStateV2::Abstained
    );
}

#[tokio::test]
async fn replay_host_model_pair_schema_owner_and_native_input_are_bound() {
    let mut heads = heads().await;
    let mut router = heads[0].member().await;
    router.replay = heads[1].replay();
    let branches = vec![
        SharedRidgeCircuitBranchV1 {
            edge_id: id("route-a"),
            member: heads[1].member().await,
        },
        SharedRidgeCircuitBranchV1 {
            edge_id: id("route-b"),
            member: heads[2].member().await,
        },
    ];
    assert!(matches!(
        LoadedSharedRidgeCircuitV1::bind(config(), router, branches, &owners(&heads), 50).await,
        Err(SharedRidgeCircuitErrorV1::Source(_))
    ));

    // A valid loaded source with a different feature order is not a shared encoder.
    heads[2] = Head::fit("child-b", ["y", "x", "z"], ["read", "abstain"], Q, Q as u64).await;
    let branches = vec![
        SharedRidgeCircuitBranchV1 {
            edge_id: id("route-a"),
            member: heads[1].member().await,
        },
        SharedRidgeCircuitBranchV1 {
            edge_id: id("route-b"),
            member: heads[2].member().await,
        },
    ];
    assert!(matches!(
        LoadedSharedRidgeCircuitV1::bind(
            config(),
            heads[0].member().await,
            branches,
            &owners(&heads),
            50
        )
        .await,
        Err(SharedRidgeCircuitErrorV1::Binding(
            "consumer/shared input schema"
        ))
    ));

    heads[2] = Head::fit("child-b", ["x", "y", "z"], ["read", "abstain"], Q, Q as u64).await;
    let branches = vec![
        SharedRidgeCircuitBranchV1 {
            edge_id: id("route-b"),
            member: heads[1].member().await,
        },
        SharedRidgeCircuitBranchV1 {
            edge_id: id("route-a"),
            member: heads[2].member().await,
        },
    ];
    assert!(matches!(
        LoadedSharedRidgeCircuitV1::bind(
            config(),
            heads[0].member().await,
            branches,
            &owners(&heads),
            50
        )
        .await,
        Err(SharedRidgeCircuitErrorV1::Binding(
            "router action/edge order"
        ))
    ));

    let mut circuit = bind(&heads).await;
    let automation = Automation::new(&heads).await;
    let original = circuit.prepare_input(id("original"), &[-Q, 0, 0]).unwrap();
    let different = circuit.prepare_input(id("different"), &[-Q, 0, 0]).unwrap();
    let claimed = automation.start("wrong-input", &circuit, &original).await;
    let error = circuit
        .commit_decision(
            &automation.store,
            &owners(&heads),
            "wrong-input",
            claimed.activation_id,
            &automation.fence,
            different,
            TIME,
        )
        .await
        .err()
        .unwrap();
    assert!(matches!(
        error,
        SharedRidgeCircuitErrorV1::Binding("frozen claimed Decide")
    ));
    assert!(
        automation
            .store
            .circuit_activation_v2("wrong-input", 2)
            .await
            .unwrap()
            .is_none()
    );
    assert!(circuit.prepare_input(id("closed"), &[0, 0, 0]).is_err());

    let mut circuit = bind(&heads).await;
    let input = circuit
        .prepare_input(id("wrong-owner"), &[-Q, 0, 0])
        .unwrap();
    let claimed = automation.start("wrong-owner", &circuit, &input).await;
    let mut wrong = owners(&heads);
    wrong[1].artifacts = &heads[2].artifacts;
    let error = circuit
        .commit_decision(
            &automation.store,
            &wrong,
            "wrong-owner",
            claimed.activation_id,
            &automation.fence,
            input,
            TIME,
        )
        .await
        .err()
        .unwrap();
    assert!(matches!(error, SharedRidgeCircuitErrorV1::Source(_)));
    assert!(
        automation
            .store
            .circuit_activation_v2("wrong-owner", 2)
            .await
            .unwrap()
            .is_none()
    );
}

#[tokio::test]
async fn revoked_source_after_decide_closes_consumer_but_keeps_actual_ack() {
    let heads = heads().await;
    let mut circuit = bind(&heads).await;
    let mut automation = Automation::new(&heads).await;
    let input = circuit.prepare_input(id("revoke"), &[-Q, 0, 0]).unwrap();
    let claimed = automation
        .start("revoke-after-decide", &circuit, &input)
        .await;
    let frame = circuit
        .commit_decision(
            &automation.store,
            &owners(&heads),
            "revoke-after-decide",
            claimed.activation_id,
            &automation.fence,
            input,
            TIME,
        )
        .await
        .unwrap();
    let attempt = frame.decision_attempt().clone();
    let acknowledged = frame.acknowledged_decision().clone();
    heads[1]
        .memory
        .revoke_shared_experience(&heads[1].memory_owner, &heads[1].current)
        .await
        .unwrap();
    let error = circuit
        .evaluate_selected(&automation.store, &owners(&heads), frame, TIME)
        .await
        .err()
        .unwrap();
    assert_eq!(error.acknowledged_decision(), Some(&acknowledged));
    assert!(error.acknowledged_exit().is_none());
    assert!(matches!(
        circuit.prepare_input(id("stale-clock"), &[0, 0, 0]),
        Err(SharedRidgeCircuitErrorV1::Binding("consumer closed"))
    ));
    let child = automation
        .store
        .circuit_activation_v2("revoke-after-decide", 2)
        .await
        .unwrap()
        .unwrap();
    assert_eq!(child.state, CircuitActivationStateV2::Ready);
    assert!(child.completion.is_none());
    automation.reopen().await;
    assert_eq!(
        attempt
            .read_acknowledgement(&automation.store)
            .await
            .unwrap(),
        Some(acknowledged)
    );
}

#[tokio::test]
async fn dropping_committed_frame_never_dispatches_a_child_or_recreates_frame_from_ack() {
    let heads = heads().await;
    let mut circuit = bind(&heads).await;
    let mut automation = Automation::new(&heads).await;
    let input = circuit.prepare_input(id("cancelled"), &[-Q, 0, 0]).unwrap();
    let claimed = automation.start("cancelled-frame", &circuit, &input).await;
    let frame = circuit
        .commit_decision(
            &automation.store,
            &owners(&heads),
            "cancelled-frame",
            claimed.activation_id,
            &automation.fence,
            input,
            TIME,
        )
        .await
        .unwrap();
    let attempt = frame.decision_attempt().clone();
    let acknowledgement = frame.acknowledged_decision().clone();
    drop(frame);
    automation.reopen().await;
    let replay = automation
        .store
        .complete_circuit_activation_v2(
            attempt.run_id(),
            attempt.activation_id(),
            &automation.fence,
            attempt.completion(),
            /*now_ms*/ 200,
        )
        .await
        .unwrap();
    assert_eq!(replay.completed, acknowledgement);
    assert!(
        replay.next_activation.is_none(),
        "historical ACK is not another dispatch"
    );
    let input = circuit.prepare_input(id("cancelled"), &[-Q, 0, 0]).unwrap();
    assert!(
        circuit
            .commit_decision(
                &automation.store,
                &owners(&heads),
                "cancelled-frame",
                claimed.activation_id,
                &automation.fence,
                input,
                TIME
            )
            .await
            .is_err()
    );
    let child = automation
        .store
        .circuit_activation_v2("cancelled-frame", 2)
        .await
        .unwrap()
        .unwrap();
    assert_eq!(child.state, CircuitActivationStateV2::Ready);
    assert!(child.completion.is_none());
    assert_eq!(
        attempt
            .read_acknowledgement(&automation.store)
            .await
            .unwrap(),
        Some(acknowledgement)
    );
}

#[path = "shared_ridge_circuit_learned_abstain.rs"]
mod learned_abstain;
