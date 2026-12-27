use std::sync::Arc;

use codex_hepta_intelligence::CellCircuitBranchV1;
use codex_hepta_intelligence::CellCircuitRouteErrorV1;
use codex_hepta_intelligence::CellCircuitRoutePolicyV1;
use codex_hepta_intelligence::CellCircuitRouterGroupV1;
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

enum Margin {
    Greedy,
    Strict(i64),
}

fn encoder() -> Digest32 {
    Digest32::of_bytes(b"reusable-router-fixed-features")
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
    margin: Margin,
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
        Margin::Strict(margin) => CellCircuitRoutePolicyV1::new(
            router,
            branches,
            abstain,
            input_schema,
            output_schema,
            margin,
        )?,
        Margin::Greedy => CellCircuitRoutePolicyV1::greedy(
            router,
            branches,
            abstain,
            input_schema,
            output_schema,
        )?,
    })
}

fn policy(router: &CellHeadV1, tag: &str, margin: Margin) -> Result<CellCircuitRoutePolicyV1> {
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
fn repeated_batches_keep_complete_decisions_margins_and_native_abstention() -> Result<()> {
    let cells = roster(&["greedy", "strict", "wide"])?;
    for uncertainty in [0, 2 * Q24] {
        let router = head("cell:router", [Q24, 0, 0, Q24], uncertainty)?;
        let policies = vec![
            policy(&router, "greedy", Margin::Greedy)?,
            policy(&router, "strict", Margin::Strict(1))?,
            policy(&router, "wide", Margin::Strict(Q24))?,
        ];
        let group = CellCircuitRouterGroupV1::new(policies.clone())?;
        for (index, values) in [
            vec![Q24, 0],
            vec![0, Q24],
            vec![Q24, Q24],
            vec![Q24 / 3, Q24 / 2],
        ]
        .into_iter()
        .enumerate()
        {
            let input = batch(
                &format!("request:{index}"),
                values,
                &cells,
                encoder(),
                generation()?,
            )?;
            let expected =
                CellCircuitRoutePolicyV1::evaluate_routes_shared_router(&policies, &input)?;
            let actual = group.evaluate(&input)?;
            assert_eq!(actual, expected);
            assert_eq!(group.evaluate(&input)?, expected);
            for (index, decision) in actual.iter().enumerate() {
                assert_eq!(
                    group.evaluate_selected(index, decision, &input)?,
                    policies[index].evaluate_selected(&expected[index], &input)?
                );
                assert!(Arc::ptr_eq(
                    &actual[0].router_output().action_logits_q24,
                    &decision.router_output().action_logits_q24
                ));
            }
        }
    }
    Ok(())
}

#[test]
fn owns_policies_after_callers_replace_and_drop_their_clones() -> Result<()> {
    let router = head("cell:router", [Q24, 0, 0, Q24], /*uncertainty*/ 0)?;
    let mut policies = vec![policy(&router, "owned", Margin::Greedy)?];
    let input = batch(
        "request:owned",
        vec![Q24, 0],
        &roster(&["owned"])?,
        encoder(),
        generation()?,
    )?;
    let expected = CellCircuitRoutePolicyV1::evaluate_routes_shared_router(&policies, &input)?;
    let expected_child = policies[0].evaluate_selected(&expected[0], &input)?;
    let group = CellCircuitRouterGroupV1::new(policies.clone())?;
    policies[0] = policy(&router, "replacement", Margin::Strict(Q24))?;
    policies.clear();
    drop(policies);
    assert_eq!(group.evaluate(&input)?, expected);
    assert_eq!(
        group.evaluate_selected(/*policy_index*/ 0, &expected[0], &input)?,
        expected_child
    );
    Ok(())
}

#[test]
fn constructor_checks_bounds_and_accepts_separately_allocated_equal_routers() -> Result<()> {
    let first = head("cell:router", [Q24, 0, 0, Q24], /*uncertainty*/ 0)?;
    let second = head("cell:router", [Q24, 0, 0, Q24], /*uncertainty*/ 0)?;
    let policies = vec![
        policy(&first, "first", Margin::Greedy)?,
        policy(&second, "second", Margin::Strict(1))?,
    ];
    let input = batch(
        "request:bounds",
        vec![Q24, 0],
        &roster(&["first", "second"])?,
        encoder(),
        generation()?,
    )?;
    assert_eq!(
        CellCircuitRouterGroupV1::new(policies.clone())?.evaluate(&input)?,
        CellCircuitRoutePolicyV1::evaluate_routes_shared_router(&policies, &input)?
    );
    for count in [1, 32] {
        let repeated = vec![policies[0].clone(); count];
        let expected = CellCircuitRoutePolicyV1::evaluate_routes_shared_router(&repeated, &input)?;
        let group = CellCircuitRouterGroupV1::new(repeated)?;
        assert_eq!(group.policy_count(), count);
        assert_eq!(group.evaluate(&input)?, expected);
    }
    for count in [0, 33] {
        assert_eq!(
            CellCircuitRouterGroupV1::new(vec![policies[0].clone(); count]).err(),
            Some(CellCircuitRouteErrorV1::BranchCount)
        );
    }
    Ok(())
}

#[test]
fn constructor_rejects_changed_complete_router_including_last_member() -> Result<()> {
    let router = head("cell:router", [Q24, 0, 0, Q24], /*uncertainty*/ 0)?;
    let original = policy(&router, "first", Margin::Greedy)?;
    for changed in [
        head("cell:router", [Q24, 1, 0, Q24], /*uncertainty*/ 0)?,
        head("cell:other", [Q24, 0, 0, Q24], /*uncertainty*/ 0)?,
        head("cell:router", [Q24, 0, 0, Q24], /*uncertainty*/ 1)?,
    ] {
        let mut policies = vec![original.clone(); 31];
        policies.push(policy(&changed, "second", Margin::Greedy)?);
        assert_eq!(
            CellCircuitRouterGroupV1::new(policies).err(),
            Some(CellCircuitRouteErrorV1::DecisionBinding)
        );
    }
    Ok(())
}

#[test]
fn selected_dispatch_rejects_wrong_index_policy_request_features_and_roster() -> Result<()> {
    let router = head("cell:router", [Q24, 0, 0, Q24], /*uncertainty*/ 0)?;
    let group = CellCircuitRouterGroupV1::new(vec![
        policy(&router, "first", Margin::Greedy)?,
        policy(&router, "second", Margin::Greedy)?,
    ])?;
    let other = CellCircuitRouterGroupV1::new(vec![policy(&router, "other", Margin::Greedy)?])?;
    let cells = roster(&["first", "second"])?;
    let input = batch(
        "request:bound",
        vec![Q24, 0],
        &cells,
        encoder(),
        generation()?,
    )?;
    let decisions = group.evaluate(&input)?;
    for index in [1, usize::MAX] {
        assert_eq!(
            group.evaluate_selected(index, &decisions[0], &input),
            Err(CellCircuitRouteErrorV1::DecisionBinding)
        );
    }
    assert_eq!(
        other.evaluate_selected(/*policy_index*/ 0, &decisions[0], &input),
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
            "request:bound",
            vec![0, Q24],
            &cells,
            encoder(),
            generation()?,
        )?,
        batch(
            "request:bound",
            vec![Q24, 0],
            &reversed,
            encoder(),
            generation()?,
        )?,
    ] {
        assert_eq!(
            group.evaluate_selected(/*policy_index*/ 0, &decisions[0], &changed),
            Err(CellCircuitRouteErrorV1::DecisionBinding)
        );
        let replacement = group.evaluate(&changed)?;
        assert_ne!(replacement, decisions);
        assert!(
            group
                .evaluate_selected(/*policy_index*/ 0, &replacement[0], &changed)?
                .is_some()
        );
    }
    assert_eq!(group.evaluate(&input)?, decisions);
    Ok(())
}

#[test]
fn repeated_evaluation_still_checks_native_batch_bindings_after_success() -> Result<()> {
    let router = head("cell:router", [Q24, 0, 0, Q24], /*uncertainty*/ 0)?;
    let group = CellCircuitRouterGroupV1::new(vec![policy(&router, "first", Margin::Greedy)?])?;
    let cells = roster(&["first"])?;
    let good = batch(
        "request:binding",
        vec![Q24, 0],
        &cells,
        encoder(),
        generation()?,
    )?;
    let expected = group.evaluate(&good)?;
    for (input, error) in [
        (
            batch(
                "request:binding",
                vec![Q24, 0],
                &cells,
                Digest32::of_bytes(b"other"),
                generation()?,
            )?,
            CellHeadError::EncoderBindingMismatch,
        ),
        (
            batch(
                "request:binding",
                vec![Q24, 0],
                &cells,
                encoder(),
                generation()?.next()?,
            )?,
            CellHeadError::GenerationMismatch,
        ),
        (
            batch(
                "request:binding",
                vec![Q24, 0],
                &cells[1..],
                encoder(),
                generation()?,
            )?,
            CellHeadError::CellNotInBatch,
        ),
        (
            batch(
                "request:binding",
                vec![Q24],
                &cells,
                encoder(),
                generation()?,
            )?,
            CellHeadError::FeatureWidthMismatch,
        ),
    ] {
        assert_eq!(
            group.evaluate(&input),
            Err(CellCircuitRouteErrorV1::Head(error))
        );
        assert_eq!(group.evaluate(&good)?, expected);
    }
    Ok(())
}

#[test]
fn routing_leaves_poisoned_children_unexecuted_and_selected_failures_local() -> Result<()> {
    let router = head("cell:router", [Q24 / 8, 0, 0, 0], /*uncertainty*/ 0)?;
    let group = CellCircuitRouterGroupV1::new(vec![
        policy_with_children(
            router.clone(),
            "safe",
            Margin::Greedy,
            [
                head("cell:safe:a", [0; 4], /*uncertainty*/ 0)?,
                head("cell:safe:b", [8 * Q24; 4], /*uncertainty*/ 0)?,
            ],
        )?,
        policy_with_children(
            router,
            "poison",
            Margin::Greedy,
            [
                head("cell:poison:a", [8 * Q24; 4], /*uncertainty*/ 0)?,
                head("cell:poison:b", [0; 4], /*uncertainty*/ 0)?,
            ],
        )?,
    ])?;
    let input = batch(
        "request:poison",
        vec![8 * Q24, 8 * Q24],
        &roster(&["safe", "poison"])?,
        encoder(),
        generation()?,
    )?;
    let decisions = group.evaluate(&input)?;
    let safe = group.evaluate_selected(/*policy_index*/ 0, &decisions[0], &input)?;
    assert!(safe.is_some());
    assert_eq!(
        group.evaluate_selected(/*policy_index*/ 1, &decisions[1], &input),
        Err(CellCircuitRouteErrorV1::Head(
            CellHeadError::OutputRangeViolation
        ))
    );
    assert_eq!(group.evaluate(&input)?, decisions);
    assert_eq!(
        group.evaluate_selected(/*policy_index*/ 0, &decisions[0], &input)?,
        safe
    );
    Ok(())
}

#[test]
fn immutable_group_can_be_reused_concurrently_without_cross_batch_outputs() -> Result<()> {
    let router = head("cell:router", [Q24, 0, 0, Q24], /*uncertainty*/ 0)?;
    let policies = vec![
        policy(&router, "first", Margin::Greedy)?,
        policy(&router, "second", Margin::Strict(1))?,
    ];
    let group = CellCircuitRouterGroupV1::new(policies.clone())?;
    let cells = roster(&["first", "second"])?;
    let inputs = [
        batch(
            "request:left",
            vec![Q24, 0],
            &cells,
            encoder(),
            generation()?,
        )?,
        batch(
            "request:right",
            vec![0, Q24],
            &cells,
            encoder(),
            generation()?,
        )?,
    ];
    let expected = inputs
        .iter()
        .map(|input| CellCircuitRoutePolicyV1::evaluate_routes_shared_router(&policies, input))
        .collect::<std::result::Result<Vec<_>, _>>()?;
    std::thread::scope(|scope| {
        let handles = inputs
            .iter()
            .map(|input| {
                let group = &group;
                scope.spawn(move || group.evaluate(input))
            })
            .collect::<Vec<_>>();
        for (handle, expected) in handles.into_iter().zip(expected) {
            let actual = match handle.join() {
                Ok(value) => value,
                Err(_) => panic!("routing thread failed"),
            };
            assert_eq!(actual, Ok(expected));
        }
    });
    Ok(())
}
