//! Settled active-node ordering against the unchanged original full receipt.
//!
//! Explicit Rust replies exercise the real shared host codec. They do not run
//! or qualify the HIA kernel. The default production settle path is also run.

use super::*;

struct ActiveOrderFixture {
    cue: MemoryCueV1,
    union: CandidateUnionV1,
    snapshot: EngramSnapshotV1,
    policy: EngramDynamicsPolicyV1,
}

fn active_order_fixture(
    count: usize,
    activations: &[i64],
) -> Result<ActiveOrderFixture, EngramErrorV1> {
    let cue = cue();
    let union = build_candidate_union(
        &cue,
        &retrieval_policy(/*maximum_results*/ 16),
        vec![candidate(/*number*/ 1, FixedQ32::ONE.raw())],
    )
    .map_err(EngramErrorV1::Recall)?;
    let mut nodes = Vec::with_capacity(count);
    for index in 0..count {
        let activation = activations[index % activations.len()];
        let outside = u64::try_from(index).map_err(|_| EngramErrorV1::Arithmetic)? + 2;
        nodes.push(node(
            &format!("{}{index:03}", "n".repeat(/*n*/ 125)),
            EngramPopulationV1::ALL[index % EngramPopulationV1::ALL.len()],
            vec![support(/*number*/ 1), support(outside)],
            FixedQ32::from_raw(FixedQ32::ONE.raw() - activation),
        ));
    }
    let snapshot = EngramSnapshotV1::new(
        cue.snapshot_key.vector_digest,
        digest("active-node-order"),
        nodes,
        Vec::new(),
    )?;
    let mut policy = EngramDynamicsPolicyV1::product_default()?;
    policy.maximum_settling_steps = 1;
    policy.maximum_graph_hops = 0;
    policy.leak = FixedQ32::ZERO;
    policy.lateral_inhibition = FixedQ32::ZERO;
    policy.minimum_activation = FixedQ32::ZERO;
    Ok(ActiveOrderFixture {
        cue,
        union,
        snapshot,
        policy,
    })
}

fn active_score_frame(rows: &[ActiveEngramNodeV1]) -> Vec<u8> {
    let mut source = 1_u64.to_le_bytes().to_vec();
    source.extend_from_slice(&(rows.len() as u64).to_le_bytes());
    for row in rows {
        source.extend_from_slice(&row.activation.raw().to_le_bytes());
    }
    source
}

fn active_reply_frame(order: &[usize]) -> Vec<u8> {
    let mut reply = 1_u64.to_le_bytes().to_vec();
    reply.extend_from_slice(&(order.len() as u64).to_le_bytes());
    for index in order {
        reply.extend_from_slice(&(*index as u64).to_le_bytes());
    }
    reply
}

#[test]
fn active_node_order_preserves_original_complete_receipts_and_single_bits_at_448()
-> Result<(), EngramErrorV1> {
    let activations = [1, 2, FixedQ32::ONE.raw() - 1, FixedQ32::ONE.raw()];
    let below_threshold = [1_i64];
    for (node_count, values, minimum_activation) in [
        (0, activations.as_slice(), FixedQ32::ZERO),
        (1, activations.as_slice(), FixedQ32::ZERO),
        (MAX_ACTIVE_NODES, activations.as_slice(), FixedQ32::ZERO),
        (1, below_threshold.as_slice(), FixedQ32::ONE),
    ] {
        let mut fixture = active_order_fixture(node_count, values)?;
        fixture.policy.minimum_activation = minimum_activation;
        let expected = reference::settle_engram(
            &fixture.cue,
            &fixture.union,
            &fixture.snapshot,
            &fixture.policy,
        )?;
        let actual = settle_engram(
            &fixture.cue,
            &fixture.union,
            &fixture.snapshot,
            &fixture.policy,
        )?;
        assert_eq!(actual, expected);
        let actual_by_id = actual
            .active_nodes
            .iter()
            .map(|node| (node.node_id.clone(), node.activation.raw()))
            .collect::<BTreeMap<_, _>>();
        let expected_by_id = fixture
            .snapshot
            .nodes
            .iter()
            .enumerate()
            .filter_map(|(index, node)| {
                let activation = values[index % values.len()];
                (activation >= minimum_activation.raw())
                    .then_some((node.node_id.clone(), activation))
            })
            .collect::<BTreeMap<_, _>>();
        assert_eq!(actual_by_id, expected_by_id);

        let mut rows = actual.active_nodes.clone();
        rows.sort_by(|left, right| left.node_id.cmp(&right.node_id));
        let count = rows.len();
        let input_rank = rows
            .iter()
            .enumerate()
            .map(|(index, node)| (node.node_id.clone(), index))
            .collect::<BTreeMap<_, _>>();
        let order = expected
            .active_nodes
            .iter()
            .map(|node| input_rank[&node.node_id])
            .collect::<Vec<_>>();
        let source = active_score_frame(&rows);
        let reply = active_reply_frame(&order);
        crate::generation_bound::order_admitted_scores_with(
            &mut rows,
            |node| node.activation.raw(),
            |input, output, workspace| {
                assert_eq!(input, source);
                assert_eq!(output.len(), 16 + 8 * count);
                assert_eq!(workspace.len(), 8 * count);
                output.copy_from_slice(&reply);
                Ok(reply.len() as u32)
            },
        )
        .map_err(EngramErrorV1::Recall)?;
        let mut codec_receipt = actual;
        codec_receipt.active_nodes = rows;
        assert_eq!(codec_receipt, expected);
    }
    Ok(())
}

#[test]
fn active_node_codec_refuses_the_last_tie_reversal_without_mutating_any_object()
-> Result<(), EngramErrorV1> {
    let fixture = active_order_fixture(MAX_ACTIVE_NODES, &[FixedQ32::ONE.raw()])?;
    let receipt = settle_engram(
        &fixture.cue,
        &fixture.union,
        &fixture.snapshot,
        &fixture.policy,
    )?;
    let mut rows = receipt.active_nodes;
    rows.sort_by(|left, right| left.node_id.cmp(&right.node_id));
    assert_eq!(rows.len(), MAX_ACTIVE_NODES);
    let before = rows.clone();
    let source = active_score_frame(&rows);
    let mut order = (0..rows.len()).collect::<Vec<_>>();
    order.swap(MAX_ACTIVE_NODES - 2, MAX_ACTIVE_NODES - 1);
    let reply = active_reply_frame(&order);
    let result = crate::generation_bound::order_admitted_scores_with(
        &mut rows,
        |node| node.activation.raw(),
        |input, output, workspace| {
            assert_eq!(input, source);
            assert_eq!(workspace.len(), 8 * MAX_ACTIVE_NODES);
            output.copy_from_slice(&reply);
            Ok(reply.len() as u32)
        },
    );
    assert_eq!(result, Err(RecallErrorV1::NativeBoundary));
    assert_eq!(rows, before);
    Ok(())
}

#[test]
fn active_node_settling_retains_snapshot_before_policy_error_priority() -> Result<(), EngramErrorV1>
{
    let fixture = active_order_fixture(/*count*/ 2, &[FixedQ32::ONE.raw()])?;
    let mut invalid_snapshot = fixture.snapshot.clone();
    invalid_snapshot.nodes.swap(/*a*/ 0, /*b*/ 1);
    let mut invalid_policy = fixture.policy.clone();
    invalid_policy.maximum_active_nodes =
        u32::try_from(MAX_ACTIVE_NODES + 1).map_err(|_| EngramErrorV1::Arithmetic)?;
    for (snapshot, expected) in [
        (&invalid_snapshot, EngramErrorV1::NonCanonical("nodes")),
        (&fixture.snapshot, EngramErrorV1::ActiveNodeLimitExceeded),
    ] {
        assert_eq!(
            settle_engram(&fixture.cue, &fixture.union, snapshot, &invalid_policy),
            Err(expected.clone()),
        );
        assert_eq!(
            settle_engram_with_orders(
                &fixture.cue,
                &fixture.union,
                snapshot,
                &invalid_policy,
                |_| panic!("invalid source reached active ordering"),
                |_| panic!("invalid source reached path ordering"),
            ),
            Err(expected.clone()),
        );
        assert_eq!(
            reference::settle_engram(&fixture.cue, &fixture.union, snapshot, &invalid_policy),
            Err(expected),
        );
    }
    Ok(())
}

#[test]
fn active_node_boundary_refusal_reaches_recall_without_partial_packet() -> Result<(), EngramErrorV1>
{
    let fixture = active_order_fixture(MAX_ACTIVE_NODES, &[FixedQ32::ONE.raw()])?;
    let retrieval = retrieval_policy(/*maximum_results*/ 16);
    let candidates = vec![candidate(/*number*/ 1, FixedQ32::ONE.raw())];
    let baseline = recall_with_engram(
        &fixture.cue,
        &retrieval,
        candidates.clone(),
        &fixture.snapshot,
        &fixture.policy,
    )?;
    assert_eq!(baseline.disposition, RecallDispositionV1::Recalled);
    assert_eq!(
        baseline
            .engram
            .as_ref()
            .expect("receipt")
            .active_nodes
            .len(),
        MAX_ACTIVE_NODES
    );
    let before = (
        fixture.cue.clone(),
        fixture.union.clone(),
        fixture.snapshot.clone(),
        fixture.policy.clone(),
        retrieval.clone(),
        candidates.clone(),
    );
    enum Refusal {
        Invocation,
        MalformedReply,
        Domain,
    }

    for refusal in [
        Refusal::Invocation,
        Refusal::MalformedReply,
        Refusal::Domain,
    ] {
        let calls = std::cell::Cell::new(/*value*/ 0);
        let path_called = std::cell::Cell::new(/*value*/ false);
        let actual = recall_with_engram_with(
            &fixture.cue,
            &retrieval,
            candidates.clone(),
            &fixture.snapshot,
            &fixture.policy,
            |cue, union, snapshot, policy| {
                assert_eq!(union, &fixture.union);
                settle_engram_with_orders(
                    cue,
                    union,
                    snapshot,
                    policy,
                    |rows| {
                        assert_eq!(rows.len(), MAX_ACTIVE_NODES);
                        let original = rows.to_vec();
                        let source = active_score_frame(rows);
                        let mut order = (0..rows.len()).collect::<Vec<_>>();
                        order.swap(MAX_ACTIVE_NODES - 2, MAX_ACTIVE_NODES - 1);
                        let reply = active_reply_frame(&order);
                        let result = crate::generation_bound::order_admitted_scores_with(
                            rows,
                            |node| node.activation.raw(),
                            |input, output, workspace| {
                                calls.set(calls.get() + 1);
                                assert_eq!(input, source);
                                assert_eq!(workspace.len(), 8 * MAX_ACTIVE_NODES);
                                match refusal {
                                    Refusal::Invocation => Err(RecallErrorV1::NativeBoundary),
                                    Refusal::MalformedReply => {
                                        output.copy_from_slice(&reply);
                                        Ok(u32::try_from(reply.len()).expect("bounded reply"))
                                    }
                                    Refusal::Domain => Err(RecallErrorV1::Arithmetic),
                                }
                            },
                        );
                        assert_eq!(&*rows, original.as_slice());
                        result
                    },
                    |_| {
                        path_called.set(/*val*/ true);
                        Ok(())
                    },
                )
            },
            select_engram_candidates,
        );
        let expected = match refusal {
            Refusal::Invocation | Refusal::MalformedReply => {
                EngramErrorV1::Recall(RecallErrorV1::NativeBoundary)
            }
            Refusal::Domain => EngramErrorV1::Arithmetic,
        };
        assert_eq!(calls.get(), 1);
        assert!(!path_called.get());
        assert_eq!(actual, Err(expected));
        assert_eq!(
            (
                &fixture.cue,
                &fixture.union,
                &fixture.snapshot,
                &fixture.policy,
                &retrieval,
                &candidates
            ),
            (
                &before.0, &before.1, &before.2, &before.3, &before.4, &before.5
            )
        );
    }
    Ok(())
}
