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
    Generation::new(1).expect("fixture generation")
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
                head: head("cell:a", [Q, 0, 0, 0], 0),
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
        head("cell:router", [Q, 0, 0, Q], 0),
        head("cell:b", [0, 0, 0, Q], 0),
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
            head("cell:b", [0; 4], 0),
        );
        let features = batch("request:abstain", values);
        let decision = route.evaluate_route(&features).expect("route");
        assert_eq!(decision.selected_edge(), &id("route:abstain"));
        assert_eq!(route.evaluate_selected(&decision, &features), Ok(None));
    }
}
