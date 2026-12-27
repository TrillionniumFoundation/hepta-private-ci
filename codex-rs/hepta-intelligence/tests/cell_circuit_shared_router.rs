use std::sync::Arc;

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

type Result<T> = std::result::Result<T, Box<dyn std::error::Error>>;
const Q24: i64 = 1 << 24;

fn encoder() -> Digest32 {
    Digest32::of_bytes(b"shared-router-fixed-features")
}

fn generation() -> Result<Generation> {
    Ok(Generation::new(/*value*/ 1)?)
}

struct SuppliedFeatures;

impl SharedEncoderDriver for SuppliedFeatures {
    fn encode(
        &mut self,
        request: &SharedEncoderRequestV1,
    ) -> std::result::Result<SharedEncoderOutputV1, SharedEncoderDriverError> {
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

fn head(name: &str, action_weights: [i64; 4], uncertainty: i64) -> Result<CellHeadV1> {
    let cell_id = StableId::new(name)?;
    let mut weights = action_weights.to_vec();
    weights.extend([0; 4]);
    let bias = vec![0, 0, Q24 / 8, uncertainty];
    let digest = canonical_cell_head_digest_v1(
        &cell_id,
        generation()?,
        encoder(),
        /*input_width*/ 2,
        /*action_width*/ 2,
        &weights,
        &bias,
        Q24,
    );
    Ok(CellHeadV1::new(
        cell_id,
        generation()?,
        encoder(),
        digest,
        /*input_width*/ 2,
        /*action_width*/ 2,
        weights,
        bias,
        Q24,
    )?)
}

fn roster(tags: &[&str]) -> Result<Vec<StableId>> {
    let mut cells = vec![StableId::new("cell:router")?];
    for tag in tags {
        for branch in ["a", "b"] {
            cells.push(StableId::new(format!("cell:{tag}:{branch}"))?);
        }
    }
    Ok(cells)
}

fn batch(
    request: &str,
    values: Vec<i64>,
    cells: &[StableId],
    encoder_digest: Digest32,
    generation: Generation,
) -> Result<SharedFeatureBatchV1> {
    let mut owner = SharedEncoderOwnerV1::new(encoder_digest, generation, SuppliedFeatures)?;
    Ok(owner.encode_for_cells(
        &SharedEncoderRequestV1 {
            request_id: StableId::new(request)?,
            generation,
            encoder_digest,
            input_digest: canonical_shared_encoder_input_digest_v1(&values),
            input_features_q24: values,
        },
        cells,
    )?)
}

fn policy_with_children(
    router: CellHeadV1,
    tag: &str,
    margin: Option<i64>,
    children: [CellHeadV1; 2],
) -> Result<CellCircuitRoutePolicyV1> {
    let branches = children
        .into_iter()
        .zip(["a", "b"])
        .map(|(head, branch)| {
            Ok(CellCircuitBranchV1 {
                edge_id: StableId::new(format!("edge:{tag}:{branch}"))?,
                head,
            })
        })
        .collect::<Result<Vec<_>>>()?;
    let abstain = StableId::new(format!("edge:{tag}:abstain"))?;
    let input_schema = Digest32::of_parts(&[b"input-schema:", tag.as_bytes()]);
    let output_schema = Digest32::of_parts(&[b"output-schema:", tag.as_bytes()]);
    Ok(match margin {
        Some(margin) => CellCircuitRoutePolicyV1::new(
            router,
            branches,
            abstain,
            input_schema,
            output_schema,
            margin,
        )?,
        None => CellCircuitRoutePolicyV1::greedy(
            router,
            branches,
            abstain,
            input_schema,
            output_schema,
        )?,
    })
}

fn policy(router: &CellHeadV1, tag: &str, margin: Option<i64>) -> Result<CellCircuitRoutePolicyV1> {
    policy_with_children(
        router.clone(),
        tag,
        margin,
        [
            head(
                &format!("cell:{tag}:a"),
                [Q24, 0, 0, Q24],
                /*uncertainty*/ 0,
            )?,
            head(
                &format!("cell:{tag}:b"),
                [Q24 / 2, 0, 0, Q24 / 2],
                /*uncertainty*/ 0,
            )?,
        ],
    )
}

#[test]
fn complete_decisions_and_selected_children_equal_individual_evaluation() -> Result<()> {
    let router = head("cell:router", [Q24, 0, 0, Q24], /*uncertainty*/ 0)?;
    let policies = vec![
        policy(&router, "strict", Some(1))?,
        policy(&router, "greedy", None)?,
        policy(&router, "wide", Some(Q24))?,
    ];
    let cells = roster(&["strict", "greedy", "wide"])?;
    for values in [
        vec![Q24, 0],
        vec![0, Q24],
        vec![Q24, Q24],
        vec![Q24 / 3, Q24 / 2],
    ] {
        let batch = batch("request:shared", values, &cells, encoder(), generation()?)?;
        let expected = policies
            .iter()
            .map(|p| p.evaluate_route(&batch))
            .collect::<std::result::Result<Vec<_>, _>>()?;
        let shared = CellCircuitRoutePolicyV1::evaluate_routes_shared_router(&policies, &batch)?;
        assert_eq!(shared, expected);
        for ((policy, decision), original) in policies.iter().zip(&shared).zip(&expected) {
            assert_eq!(
                policy.evaluate_selected(decision, &batch)?,
                policy.evaluate_selected(original, &batch)?
            );
            assert!(Arc::ptr_eq(
                &shared[0].router_output().action_logits_q24,
                &decision.router_output().action_logits_q24
            ));
        }
        let reversed = policies.iter().rev().cloned().collect::<Vec<_>>();
        assert_eq!(
            CellCircuitRoutePolicyV1::evaluate_routes_shared_router(&reversed, &batch)?,
            expected.into_iter().rev().collect::<Vec<_>>()
        );
    }
    assert_ne!(
        policies[0].candidate_set_digest(),
        policies[1].candidate_set_digest()
    );
    Ok(())
}

#[test]
fn strict_margin_greedy_ties_and_native_abstention_stay_independent() -> Result<()> {
    let cells = roster(&["strict", "greedy"])?;
    let batch = batch(
        "request:tie",
        vec![Q24, Q24],
        &cells,
        encoder(),
        generation()?,
    )?;
    for uncertainty in [0, 2 * Q24] {
        let router = head("cell:router", [Q24, 0, 0, Q24], uncertainty)?;
        let policies = vec![
            policy(&router, "strict", Some(1))?,
            policy(&router, "greedy", None)?,
        ];
        let decisions = CellCircuitRoutePolicyV1::evaluate_routes_shared_router(&policies, &batch)?;
        let greedy_edge = if uncertainty == 0 {
            "edge:greedy:a"
        } else {
            "edge:greedy:abstain"
        };
        assert_eq!(
            decisions
                .iter()
                .map(|d| d.selected_edge().as_str())
                .collect::<Vec<_>>(),
            vec!["edge:strict:abstain", greedy_edge]
        );
        assert_eq!(policies[0].evaluate_selected(&decisions[0], &batch)?, None);
        assert_eq!(
            policies[1]
                .evaluate_selected(&decisions[1], &batch)?
                .is_some(),
            uncertainty == 0
        );
        assert_eq!(decisions[0].router_output(), decisions[1].router_output());
    }
    Ok(())
}

#[test]
fn decisions_cannot_move_between_policy_request_feature_or_roster_bindings() -> Result<()> {
    let router = head("cell:router", [Q24, 0, 0, Q24], /*uncertainty*/ 0)?;
    let policies = vec![
        policy(&router, "first", Some(1))?,
        policy(&router, "second", Some(1))?,
    ];
    let cells = roster(&["first", "second"])?;
    let original = batch(
        "request:original",
        vec![Q24, 0],
        &cells,
        encoder(),
        generation()?,
    )?;
    let decisions = CellCircuitRoutePolicyV1::evaluate_routes_shared_router(&policies, &original)?;
    assert_eq!(
        policies[1].evaluate_selected(&decisions[0], &original),
        Err(CellCircuitRouteErrorV1::DecisionBinding)
    );
    let reversed = cells.iter().rev().cloned().collect::<Vec<_>>();
    for changed in [
        batch(
            "request:other",
            vec![Q24, 0],
            &cells,
            encoder(),
            generation()?,
        )?,
        batch(
            "request:original",
            vec![0, Q24],
            &cells,
            encoder(),
            generation()?,
        )?,
        batch(
            "request:original",
            vec![Q24, 0],
            &reversed,
            encoder(),
            generation()?,
        )?,
    ] {
        let replacements =
            CellCircuitRoutePolicyV1::evaluate_routes_shared_router(&policies, &changed)?;
        for ((policy, old), replacement) in policies.iter().zip(&decisions).zip(&replacements) {
            assert_eq!(
                policy.evaluate_selected(old, &changed),
                Err(CellCircuitRouteErrorV1::DecisionBinding)
            );
            assert_ne!(old.decision_digest(), replacement.decision_digest());
            assert_eq!(*replacement, policy.evaluate_route(&changed)?);
            assert!(policy.evaluate_selected(replacement, &changed)?.is_some());
        }
    }
    Ok(())
}

#[test]
fn mismatched_complete_router_is_rejected_before_any_router_evaluation() -> Result<()> {
    let exploding = head("cell:router", [8 * Q24; 4], /*uncertainty*/ 0)?;
    let changed = head("cell:router", [Q24, 0, 0, Q24], /*uncertainty*/ 0)?;
    let policies = vec![
        policy(&exploding, "first", Some(1))?,
        policy(&changed, "second", Some(1))?,
    ];
    let batch = batch(
        "request:mismatch",
        vec![8 * Q24, 8 * Q24],
        &roster(&["first", "second"])?,
        encoder(),
        generation()?,
    )?;
    assert_eq!(
        policies[0].evaluate_route(&batch),
        Err(CellCircuitRouteErrorV1::Head(
            CellHeadError::OutputRangeViolation
        ))
    );
    assert_eq!(
        CellCircuitRoutePolicyV1::evaluate_routes_shared_router(&policies, &batch),
        Err(CellCircuitRouteErrorV1::DecisionBinding)
    );
    let mut last_mismatch = vec![policies[0].clone(); 31];
    last_mismatch.push(policies[1].clone());
    assert_eq!(
        CellCircuitRoutePolicyV1::evaluate_routes_shared_router(&last_mismatch, &batch),
        Err(CellCircuitRouteErrorV1::DecisionBinding)
    );
    Ok(())
}

#[test]
fn bad_batch_bindings_preserve_native_head_errors() -> Result<()> {
    let router = head("cell:router", [Q24, 0, 0, Q24], /*uncertainty*/ 0)?;
    let policies = vec![
        policy(&router, "first", Some(1))?,
        policy(&router, "second", None)?,
    ];
    let cells = roster(&["first", "second"])?;
    for (batch, error) in [
        (
            batch(
                "request:bad",
                vec![Q24, 0],
                &cells,
                Digest32::of_bytes(b"other-encoder"),
                generation()?,
            )?,
            CellHeadError::EncoderBindingMismatch,
        ),
        (
            batch(
                "request:bad",
                vec![Q24, 0],
                &cells,
                encoder(),
                generation()?.next()?,
            )?,
            CellHeadError::GenerationMismatch,
        ),
        (
            batch(
                "request:bad",
                vec![Q24, 0],
                &cells[1..],
                encoder(),
                generation()?,
            )?,
            CellHeadError::CellNotInBatch,
        ),
        (
            batch("request:bad", vec![Q24], &cells, encoder(), generation()?)?,
            CellHeadError::FeatureWidthMismatch,
        ),
    ] {
        assert_eq!(
            CellCircuitRoutePolicyV1::evaluate_routes_shared_router(&policies, &batch),
            Err(CellCircuitRouteErrorV1::Head(error))
        );
    }
    Ok(())
}

#[test]
fn one_and_thirty_two_policies_work_and_other_sizes_fail_before_inference() -> Result<()> {
    let router = head("cell:router", [Q24, 0, 0, Q24], /*uncertainty*/ 0)?;
    let policy = policy(&router, "only", Some(1))?;
    let cells = roster(&["only"])?;
    let good = batch(
        "request:capacity",
        vec![Q24, 0],
        &cells,
        encoder(),
        generation()?,
    )?;
    let decision = policy.evaluate_route(&good)?;
    for count in [1, 32] {
        assert_eq!(
            CellCircuitRoutePolicyV1::evaluate_routes_shared_router(
                &vec![policy.clone(); count],
                &good
            )?,
            vec![decision.clone(); count]
        );
    }
    let invalid = batch(
        "request:capacity",
        vec![Q24, 0],
        &cells[1..],
        encoder(),
        generation()?,
    )?;
    for count in [0, 33] {
        assert_eq!(
            CellCircuitRoutePolicyV1::evaluate_routes_shared_router(
                &vec![policy.clone(); count],
                &invalid
            ),
            Err(CellCircuitRouteErrorV1::BranchCount)
        );
    }
    Ok(())
}

#[test]
fn shared_routing_executes_no_children_and_selected_failures_remain_local() -> Result<()> {
    let router = head("cell:router", [Q24 / 8, 0, 0, 0], /*uncertainty*/ 0)?;
    let policies = vec![
        policy_with_children(
            router.clone(),
            "safe",
            Some(1),
            [
                head("cell:safe:a", [0; 4], /*uncertainty*/ 0)?,
                head("cell:safe:b", [8 * Q24; 4], /*uncertainty*/ 0)?,
            ],
        )?,
        policy_with_children(
            router,
            "fails",
            Some(1),
            [
                head("cell:fails:a", [8 * Q24; 4], /*uncertainty*/ 0)?,
                head("cell:fails:b", [0; 4], /*uncertainty*/ 0)?,
            ],
        )?,
    ];
    let batch = batch(
        "request:lazy",
        vec![8 * Q24, 8 * Q24],
        &roster(&["safe", "fails"])?,
        encoder(),
        generation()?,
    )?;
    let decisions = CellCircuitRoutePolicyV1::evaluate_routes_shared_router(&policies, &batch)?;
    assert_eq!(
        decisions
            .iter()
            .map(|d| d.selected_edge().as_str())
            .collect::<Vec<_>>(),
        vec!["edge:safe:a", "edge:fails:a"]
    );
    assert!(
        policies[0]
            .evaluate_selected(&decisions[0], &batch)?
            .is_some()
    );
    assert_eq!(
        policies[1].evaluate_selected(&decisions[1], &batch),
        Err(CellCircuitRouteErrorV1::Head(
            CellHeadError::OutputRangeViolation
        ))
    );
    Ok(())
}
