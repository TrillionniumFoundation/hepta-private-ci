//! Real signed stop labels train a router without inventing a stopping child.

use super::*;

#[tokio::test]
async fn authenticated_learned_abstain_commits_the_real_stop_exit_without_a_child() {
    let heads = heads().await;
    assert_eq!(heads.len(), 3, "one router and two real children");
    assert_eq!(
        heads[0].profile.action_ids(),
        &[id("route-a"), id("route-b"), id("abstain")],
    );
    let authority = heads[0].owners();
    let records = authority.ledger.records().unwrap();
    let selected = records
        .iter()
        .filter_map(|record| {
            if let LedgerEvent::AuthenticatedDecisionV2(decision) = &record.event {
                Some(decision.selected_candidate_id.clone())
            } else {
                None
            }
        })
        .collect::<Vec<_>>();
    assert_eq!(selected, vec![id("route-a"), id("route-b"), id("abstain")]);

    let mut circuit = bind(&heads).await;
    let automation = Automation::new(&heads).await;
    let input = circuit
        .prepare_input(id("learned-stop"), &[0, 8 * Q, 0])
        .unwrap();
    let claimed = automation.start("learned-stop", &circuit, &input).await;
    let frame = circuit
        .commit_decision(
            &automation.store,
            &owners(&heads),
            "learned-stop",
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
    let logits = &result.router_output.action_logits_q24;
    assert_eq!(logits.len(), 3);
    assert!(logits[..2].iter().all(|score| logits[2] - score >= Q / 4));
    assert!(
        !result.router_output.abstain,
        "stop comes from the learned label"
    );
    assert_eq!(result.selected_edge, id("route-abstain"));
    assert!(result.child_output.is_none());
    assert_eq!(result.acknowledged_exit.node_id, "exit-abstain");
    assert_eq!(
        automation
            .store
            .circuit_run_v2("learned-stop")
            .await
            .unwrap()
            .unwrap()
            .state,
        CircuitRunStateV2::Abstained,
    );
    assert!(
        automation
            .store
            .circuit_activation_v2("learned-stop", 3)
            .await
            .unwrap()
            .is_none()
    );
}

#[tokio::test]
async fn complete_router_schema_rejects_missing_branch_or_dummy_abstain_child() {
    let heads = heads().await;
    let missing = vec![SharedRidgeCircuitBranchV1 {
        edge_id: id("route-a"),
        member: heads[1].member().await,
    }];
    assert!(matches!(
        LoadedSharedRidgeCircuitV1::bind(
            config(),
            heads[0].member().await,
            missing,
            &owners(&heads),
            50,
        )
        .await,
        Err(SharedRidgeCircuitErrorV1::Binding(
            "router action/edge order"
        )),
    ));
    let dummy = vec![
        SharedRidgeCircuitBranchV1 {
            edge_id: id("route-a"),
            member: heads[1].member().await,
        },
        SharedRidgeCircuitBranchV1 {
            edge_id: id("route-b"),
            member: heads[2].member().await,
        },
        SharedRidgeCircuitBranchV1 {
            edge_id: id("abstain"),
            member: heads[2].member().await,
        },
    ];
    assert!(matches!(
        LoadedSharedRidgeCircuitV1::bind(
            config(),
            heads[0].member().await,
            dummy,
            &owners(&heads),
            50,
        )
        .await,
        Err(SharedRidgeCircuitErrorV1::Binding(
            "router action/edge order"
        )),
    ));
}
