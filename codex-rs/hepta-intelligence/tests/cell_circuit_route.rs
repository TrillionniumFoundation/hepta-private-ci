#![allow(
    clippy::expect_used,
    reason = "fixed native qualification fixtures must fail immediately if construction is rejected"
)]

use codex_hepta_intelligence::CellCircuitBranchV1;
use codex_hepta_intelligence::CellCircuitRouteErrorV1;
use codex_hepta_intelligence::CellCircuitRoutePolicyV1;
use codex_hepta_neuron::CellHeadError;
use codex_hepta_neuron::CellHeadV1;
use codex_hepta_neuron::SharedEncoderDriver;
use codex_hepta_neuron::SharedEncoderDriverError;
use codex_hepta_neuron::SharedEncoderOutputV1;
use codex_hepta_neuron::SharedEncoderOwnerV1;
use codex_hepta_neuron::SharedEncoderRequestV1;
use codex_hepta_neuron::SharedFeatureBatchV1;
use codex_hepta_neuron::canonical_cell_head_digest_v1;
use codex_hepta_neuron::canonical_shared_encoder_feature_digest_v1;
use codex_hepta_neuron::canonical_shared_encoder_input_digest_v1;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;

const Q: i64 = 1 << 24;

fn id(value: &str) -> StableId {
    StableId::new(value).expect("fixture identity")
}

fn generation() -> Generation {
    Generation::new(/*value*/ 1).expect("fixture generation")
}

fn encoder() -> Digest32 {
    Digest32::of_bytes(b"typed-port-identity-v1")
}

struct TypedPort;

impl SharedEncoderDriver for TypedPort {
    fn encode(
        &mut self,
        request: &SharedEncoderRequestV1,
    ) -> Result<SharedEncoderOutputV1, SharedEncoderDriverError> {
        Ok(SharedEncoderOutputV1 {
            request_id: request.request_id.clone(),
            generation: request.generation,
            encoder_digest: request.encoder_digest,
            input_digest: request.input_digest,
            feature_digest: canonical_shared_encoder_feature_digest_v1(&request.input_features_q24),
            feature_vector_q24: request.input_features_q24.clone(),
        })
    }
}

fn batch(request: &str, values: Vec<i64>) -> SharedFeatureBatchV1 {
    batch_for_cells(
        request,
        values,
        &[id("cell:router"), id("cell:a"), id("cell:b")],
    )
}

fn batch_for_cells(request: &str, values: Vec<i64>, cells: &[StableId]) -> SharedFeatureBatchV1 {
    let mut owner = SharedEncoderOwnerV1::new(encoder(), generation(), TypedPort).expect("encoder");
    owner
        .encode_for_cells(
            &SharedEncoderRequestV1 {
                request_id: id(request),
                generation: generation(),
                encoder_digest: encoder(),
                input_digest: canonical_shared_encoder_input_digest_v1(&values),
                input_features_q24: values,
            },
            cells,
        )
        .expect("shared batch")
}

#[test]
fn equal_features_do_not_rebind_a_decision_to_a_different_cell_roster() {
    let route = policy(
        head("cell:router", [Q, 0, 0, Q], /*uncertainty*/ 0),
        head("cell:b", [0; 4], /*uncertainty*/ 0),
    );
    let original = batch("request:roster", vec![Q, 0]);
    let changed = batch_for_cells(
        "request:roster",
        vec![Q, 0],
        &[id("cell:router"), id("cell:a")],
    );
    let decision = route.evaluate_route(&original).expect("original route");
    let another = route
        .evaluate_route(&changed)
        .expect("same numerical route");
    assert_eq!(decision.router_output(), another.router_output());
    assert_ne!(decision.decision_digest(), another.decision_digest());
    assert_eq!(
        route.evaluate_selected(&decision, &changed),
        Err(CellCircuitRouteErrorV1::DecisionBinding)
    );
    assert!(
        route
            .evaluate_selected(&another, &changed)
            .expect("new correctly bound decision")
            .is_some()
    );
}

fn head(name: &str, action_weights: [i64; 4], uncertainty: i64) -> CellHeadV1 {
    let mut weights = action_weights.to_vec();
    weights.extend([0; 4]);
    let bias = vec![0, 0, 0, uncertainty];
    let digest = canonical_cell_head_digest_v1(
        &id(name),
        generation(),
        encoder(),
        /*input_width*/ 2,
        /*action_width*/ 2,
        &weights,
        &bias,
        /*abstain_threshold_q24*/ Q,
    );
    CellHeadV1::new(
        id(name),
        generation(),
        encoder(),
        digest,
        /*input_width*/ 2,
        /*action_width*/ 2,
        weights,
        bias,
        /*abstain_threshold_q24*/ Q,
    )
    .expect("native head")
}

fn policy(router: CellHeadV1, child_b: CellHeadV1) -> CellCircuitRoutePolicyV1 {
    CellCircuitRoutePolicyV1::new(
        router,
        vec![
            CellCircuitBranchV1 {
                edge_id: id("route:a"),
                head: head("cell:a", [Q, 0, 0, 0], /*uncertainty*/ 0),
            },
            CellCircuitBranchV1 {
                edge_id: id("route:b"),
                head: child_b,
            },
        ],
        id("route:abstain"),
        Digest32::of_bytes(b"input-schema"),
        Digest32::of_bytes(b"action-schema"),
        /*minimum_margin_q24*/ 1,
    )
    .expect("route policy")
}

#[test]
fn native_logits_select_distinct_children_and_preserve_the_input_binding() {
    let route = policy(
        head("cell:router", [Q, 0, 0, Q], /*uncertainty*/ 0),
        head("cell:b", [0, 0, 0, Q], /*uncertainty*/ 0),
    );
    for (request, values, edge, cell, logits) in [
        ("request:a", vec![Q, 0], "route:a", "cell:a", vec![Q, 0]),
        ("request:b", vec![0, Q], "route:b", "cell:b", vec![0, Q]),
    ] {
        let features = batch(request, values);
        let decision = route.evaluate_route(&features).expect("native route");
        let output = route
            .evaluate_selected(&decision, &features)
            .expect("native child")
            .expect("selected");
        assert_eq!(
            (
                decision.selected_edge(),
                &output.cell_id,
                output.action_logits_q24.as_ref()
            ),
            (&id(edge), &id(cell), logits.as_slice())
        );
        let replay = route.evaluate_route(&features).expect("same route again");
        assert_eq!(replay, decision);
        assert_ne!(decision.decision_digest(), Digest32::ZERO);
        let other = batch("request:other", features.feature_vector_q24().to_vec());
        let other_decision = route.evaluate_route(&other).expect("independent request");
        assert_eq!(
            other_decision.router_output().action_digest,
            decision.router_output().action_digest
        );
        assert_ne!(other_decision.decision_digest(), decision.decision_digest());
        assert_eq!(
            route.evaluate_selected(&decision, &other),
            Err(CellCircuitRouteErrorV1::DecisionBinding)
        );
        let changed = batch(request, vec![Q / 2, Q / 2]);
        assert_eq!(
            route.evaluate_selected(&decision, &changed),
            Err(CellCircuitRouteErrorV1::DecisionBinding)
        );
    }
}

#[test]
fn a_tie_or_uncertainty_selects_the_abstention_edge_without_a_child_call() {
    for (uncertainty, values) in [(0, vec![Q, Q]), (2 * Q, vec![Q, 0])] {
        let route = policy(
            head("cell:router", [Q, 0, 0, Q], uncertainty),
            head("cell:b", [0; 4], /*uncertainty*/ 0),
        );
        let features = batch("request:abstain", values);
        let decision = route.evaluate_route(&features).expect("route");
        assert_eq!(decision.selected_edge(), &id("route:abstain"));
        assert_eq!(route.evaluate_selected(&decision, &features), Ok(None));
    }
}

#[test]
fn greedy_utility_ties_choose_the_frozen_first_child_without_overriding_native_uncertainty() {
    let features = batch("request:equal-utilities", vec![Q, Q]);
    for uncertainty in [0, 2 * Q] {
        let route = CellCircuitRoutePolicyV1::greedy(
            head("cell:router", [Q, 0, 0, Q], uncertainty),
            vec![
                CellCircuitBranchV1 {
                    edge_id: id("route:a"),
                    head: head("cell:a", [Q, 0, 0, 0], /*uncertainty*/ 0),
                },
                CellCircuitBranchV1 {
                    edge_id: id("route:b"),
                    head: head("cell:b", [0, 0, 0, Q], /*uncertainty*/ 0),
                },
            ],
            id("route:abstain"),
            Digest32::of_bytes(b"input-schema"),
            Digest32::of_bytes(b"action-schema"),
        )
        .expect("greedy policy");
        let decision = route.evaluate_route(&features).expect("actual tied logits");
        let child = route
            .evaluate_selected(&decision, &features)
            .expect("selected child");
        assert_eq!(
            child.map(|x| x.cell_id),
            (uncertainty == 0).then(|| id("cell:a"))
        );
    }
}

#[test]
fn unselected_child_is_not_evaluated_and_selected_child_failure_is_preserved() {
    let invalid_output = head("cell:b", [8 * Q; 4], /*uncertainty*/ 0);
    let features = batch("request:bounded", vec![8 * Q, 8 * Q]);
    let route_a = policy(
        head("cell:router", [Q / 8, 0, 0, 0], /*uncertainty*/ 0),
        invalid_output.clone(),
    );
    let decision = route_a.evaluate_route(&features).expect("route a");
    assert!(
        route_a
            .evaluate_selected(&decision, &features)
            .expect("only child a")
            .is_some()
    );
    let route_b = policy(
        head("cell:router", [0, 0, Q / 8, 0], /*uncertainty*/ 0),
        invalid_output,
    );
    assert_eq!(
        route_b.evaluate_selected(&decision, &features),
        Err(CellCircuitRouteErrorV1::DecisionBinding)
    );
    let decision_b = route_b.evaluate_route(&features).expect("route b");
    assert_eq!(
        route_b.evaluate_selected(&decision_b, &features),
        Err(CellCircuitRouteErrorV1::Head(
            CellHeadError::OutputRangeViolation
        ))
    );
}

#[test]
fn route_definition_rejects_duplicate_ids_and_incompatible_children() {
    let router = head("cell:router", [Q, 0, 0, Q], /*uncertainty*/ 0);
    let a = head("cell:a", [Q, 0, 0, 0], /*uncertainty*/ 0);
    let b = head("cell:b", [0, 0, 0, Q], /*uncertainty*/ 0);
    let make = |branches, margin| {
        CellCircuitRoutePolicyV1::new(
            router.clone(),
            branches,
            id("route:abstain"),
            Digest32::of_bytes(b"in"),
            Digest32::of_bytes(b"out"),
            margin,
        )
    };
    let branch = |edge: &str, head| CellCircuitBranchV1 {
        edge_id: id(edge),
        head,
    };
    assert_eq!(
        make(
            vec![branch("route:a", a.clone()), branch("route:a", b.clone())],
            1
        )
        .err(),
        Some(CellCircuitRouteErrorV1::DuplicateIdentity)
    );
    assert_eq!(
        make(
            vec![branch("route:a", a.clone()), branch("route:b", a.clone())],
            1
        )
        .err(),
        Some(CellCircuitRouteErrorV1::DuplicateIdentity)
    );
    assert_eq!(
        make(
            vec![
                branch("route:a", a.clone()),
                branch("route:abstain", b.clone())
            ],
            1
        )
        .err(),
        Some(CellCircuitRouteErrorV1::DuplicateIdentity)
    );
    assert_eq!(
        make(
            vec![branch("route:a", a.clone()), branch("route:b", b.clone())],
            0
        )
        .err(),
        Some(CellCircuitRouteErrorV1::InvalidMargin)
    );
    let other_encoder = Digest32::of_bytes(b"same-shape-different-encoder");
    let different = CellHeadV1::new(
        id("cell:b"),
        generation(),
        other_encoder,
        canonical_cell_head_digest_v1(
            &id("cell:b"),
            generation(),
            other_encoder,
            /*input_width*/ 2,
            /*action_width*/ 2,
            b.weights_q24(),
            b.bias_q24(),
            b.abstain_threshold_q24(),
        ),
        /*input_width*/ 2,
        /*action_width*/ 2,
        b.weights_q24().to_vec(),
        b.bias_q24().to_vec(),
        b.abstain_threshold_q24(),
    )
    .expect("other valid native encoder");
    assert_eq!(
        make(
            vec![branch("route:a", a.clone()), branch("route:b", different)],
            1
        )
        .err(),
        Some(CellCircuitRouteErrorV1::IncompatibleChild)
    );
    let forward = make(
        vec![branch("route:a", a.clone()), branch("route:b", b.clone())],
        1,
    )
    .expect("forward");
    let reversed = make(vec![branch("route:b", b), branch("route:a", a)], 1).expect("reverse");
    assert_ne!(forward.policy_digest(), reversed.policy_digest());
    assert_ne!(
        forward.candidate_set_digest(),
        reversed.candidate_set_digest()
    );
}

#[path = "support/cell_circuit_learned_abstain.rs"]
mod learned_abstain;
