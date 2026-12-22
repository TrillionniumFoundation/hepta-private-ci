//! Explicit learned stopping keeps output positions distinct from child indices.

use super::*;
use pretty_assertions::assert_eq;

fn learned_router(logits: [i64; 3], uncertainty: i64) -> CellHeadV1 {
    let weights = vec![0; 10];
    let bias = vec![logits[0], logits[1], logits[2], 0, uncertainty];
    let digest = canonical_cell_head_digest_v1(
        &id("cell:router"),
        generation(),
        encoder(),
        /*input_width*/ 2,
        /*action_width*/ 3,
        &weights,
        &bias,
        /*abstain_threshold_q24*/ Q,
    );
    CellHeadV1::new(
        id("cell:router"),
        generation(),
        encoder(),
        digest,
        /*input_width*/ 2,
        /*action_width*/ 3,
        weights,
        bias,
        /*abstain_threshold_q24*/ Q,
    )
    .expect("complete three-action router")
}

fn children() -> Vec<CellCircuitBranchV1> {
    vec![
        CellCircuitBranchV1 {
            edge_id: id("route:a"),
            head: head("cell:a", [Q, 0, 0, 0], 0),
        },
        CellCircuitBranchV1 {
            edge_id: id("route:b"),
            head: head("cell:b", [0, 0, 0, Q], 0),
        },
    ]
}

fn learned_policy(
    router: CellHeadV1,
    abstain_index: usize,
    branches: Vec<CellCircuitBranchV1>,
) -> Result<CellCircuitRoutePolicyV1, CellCircuitRouteErrorV1> {
    CellCircuitRoutePolicyV1::with_learned_abstain(
        router,
        branches,
        id("route:abstain"),
        abstain_index,
        Digest32::of_bytes(b"input-schema"),
        Digest32::of_bytes(b"action-schema"),
        /*minimum_margin_q24*/ Q / 4,
    )
}

#[test]
fn stop_at_first_middle_and_last_output_preserves_all_real_child_indices() {
    let features = batch("request:learned-indices", vec![Q, Q]);
    for abstain_index in 0..3 {
        for winner in 0..3 {
            let mut logits = [0; 3];
            logits[winner] = 2 * Q;
            let route = learned_policy(learned_router(logits, 0), abstain_index, children())
                .expect("indexed learned stop");
            assert_eq!(
                route.edge_ids().cloned().collect::<Vec<_>>(),
                vec![id("route:a"), id("route:b"), id("route:abstain")],
            );
            let decision = route
                .evaluate_route(&features)
                .expect("actual native evaluation");
            let output = route
                .evaluate_selected(&decision, &features)
                .expect("selected evaluation");
            if winner == abstain_index {
                assert_eq!(decision.selected_edge(), &id("route:abstain"));
                assert!(decision.learned_abstain());
                assert!(output.is_none());
            } else {
                let child_index = winner - usize::from(winner > abstain_index);
                let expected = [("route:a", "cell:a"), ("route:b", "cell:b")][child_index];
                let output = output.expect("real selected child");
                assert_eq!(
                    (
                        decision.selected_edge(),
                        &output.cell_id,
                        decision.learned_abstain()
                    ),
                    (&id(expected.0), &id(expected.1), false),
                );
            }
        }
    }
}

#[test]
fn learned_stop_margin_rejection_and_native_uncertainty_are_distinct_and_call_no_child() {
    let features = batch("request:learned-stop", vec![8 * Q, 8 * Q]);
    let dangerous = [head("cell:a", [8 * Q; 4], 0), head("cell:b", [8 * Q; 4], 0)];
    for child in &dangerous {
        assert_eq!(
            child.evaluate(&features),
            Err(CellHeadError::OutputRangeViolation)
        );
    }
    for (logits, uncertainty, learned, native_abstain) in [
        ([2 * Q, 0, 0], 0, true, false),
        ([0, 0, 0], 0, false, false),
        ([2 * Q, 0, 0], 2 * Q, false, true),
    ] {
        let branches = ["route:a", "route:b"]
            .into_iter()
            .zip(dangerous.iter().cloned())
            .map(|(edge, head)| CellCircuitBranchV1 {
                edge_id: id(edge),
                head,
            })
            .collect();
        let route = learned_policy(learned_router(logits, uncertainty), 0, branches)
            .expect("learned stop with genuinely hazardous children");
        let decision = route.evaluate_route(&features).expect("native router");
        assert_eq!(
            (
                decision.selected_edge(),
                decision.learned_abstain(),
                decision.router_output().abstain
            ),
            (&id("route:abstain"), learned, native_abstain),
        );
        assert_eq!(route.evaluate_selected(&decision, &features), Ok(None));
    }
}

#[test]
fn different_stop_mappings_bind_distinct_policy_and_candidate_identities() {
    let router = learned_router([2 * Q, Q, 0], 0);
    let policies = (0..3)
        .map(|index| {
            learned_policy(router.clone(), index, children())
                .expect("same heads with a different complete mapping")
        })
        .collect::<Vec<_>>();
    assert_eq!(
        policies
            .iter()
            .map(CellCircuitRoutePolicyV1::policy_digest)
            .collect::<std::collections::BTreeSet<_>>()
            .len(),
        3,
    );
    assert_eq!(
        policies
            .iter()
            .map(CellCircuitRoutePolicyV1::candidate_set_digest)
            .collect::<std::collections::BTreeSet<_>>()
            .len(),
        3,
    );
    let features = batch("request:mapping", vec![Q, Q]);
    for (original_index, original) in policies.iter().enumerate() {
        let decision = original.evaluate_route(&features).expect("bound decision");
        for (other_index, other) in policies.iter().enumerate() {
            if original_index != other_index {
                assert_eq!(
                    other.evaluate_selected(&decision, &features),
                    Err(CellCircuitRouteErrorV1::DecisionBinding),
                );
            }
        }
    }
}

#[test]
fn invalid_stop_index_missing_branch_and_dummy_stop_child_are_rejected() {
    let router = learned_router([2 * Q, Q, 0], 0);
    assert_eq!(
        learned_policy(router.clone(), 3, children()).err(),
        Some(CellCircuitRouteErrorV1::InvalidAbstainIndex),
    );
    let mut missing = children();
    missing.pop();
    assert_eq!(
        learned_policy(router.clone(), 1, missing).err(),
        Some(CellCircuitRouteErrorV1::BranchCount),
    );
    let mut dummy = children();
    dummy.push(CellCircuitBranchV1 {
        edge_id: id("route:stop-child"),
        head: head("cell:dummy", [0; 4], 0),
    });
    assert_eq!(
        learned_policy(router.clone(), 1, dummy).err(),
        Some(CellCircuitRouteErrorV1::BranchCount),
    );
    assert_eq!(
        learned_policy(router, 0, vec![]).err(),
        Some(CellCircuitRouteErrorV1::BranchCount),
    );
}

#[test]
fn learned_constructor_preserves_unique_child_identity_and_margin_validation() {
    let router = learned_router([2 * Q, Q, 0], 0);
    let mut duplicate = children();
    duplicate[1].edge_id = duplicate[0].edge_id.clone();
    assert_eq!(
        learned_policy(router.clone(), 1, duplicate).err(),
        Some(CellCircuitRouteErrorV1::DuplicateIdentity),
    );
    let mut collision = children();
    collision[0].edge_id = id("route:abstain");
    assert_eq!(
        learned_policy(router.clone(), 1, collision).err(),
        Some(CellCircuitRouteErrorV1::DuplicateIdentity),
    );
    assert_eq!(
        CellCircuitRoutePolicyV1::with_learned_abstain(
            router,
            children(),
            id("route:abstain"),
            1,
            Digest32::of_bytes(b"input-schema"),
            Digest32::of_bytes(b"action-schema"),
            0,
        )
        .err(),
        Some(CellCircuitRouteErrorV1::InvalidMargin),
    );
}
