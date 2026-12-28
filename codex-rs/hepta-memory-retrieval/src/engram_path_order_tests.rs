//! Final-path payload and real host-codec regression fixtures.
//! Injected permutation replies do not establish HIA or native execution.

use std::cell::Cell;
use std::cmp::Reverse;

use super::*;

fn original_indices(paths: &[(usize, FixedQ32)]) -> Vec<usize> {
    let mut order = (0..paths.len()).collect::<Vec<_>>();
    order.sort_unstable_by_key(|index| {
        (
            Reverse(paths[*index].1.raw().unsigned_abs()),
            paths[*index].0,
        )
    });
    order
}

fn apply_reply(rows: &mut [(i64, usize, FixedQ32)], order: &[usize]) -> Result<(), RecallErrorV1> {
    let count = rows.len();
    let mut expected_source = 1_u64.to_le_bytes().to_vec();
    expected_source.extend_from_slice(&(count as u64).to_le_bytes());
    for row in rows.iter() {
        expected_source.extend_from_slice(&row.0.to_le_bytes());
    }
    let mut reply = 1_u64.to_le_bytes().to_vec();
    reply.extend_from_slice(&(count as u64).to_le_bytes());
    for index in order {
        reply.extend_from_slice(&(*index as u64).to_le_bytes());
    }
    crate::generation_bound::order_admitted_scores_with(
        rows,
        |row| row.0,
        |input, output, workspace| {
            assert_eq!(input, expected_source);
            assert_eq!(output.len(), 16 + 8 * count);
            assert_eq!(workspace.len(), 8 * count);
            output.copy_from_slice(&reply);
            Ok(reply.len() as u32)
        },
    )
}

fn order_through_codec(paths: &mut [(usize, FixedQ32)]) -> Result<(), EngramErrorV1> {
    let order = original_indices(paths);
    path_order::order_paths_with(paths, |rows| apply_reply(rows, &order))
}

struct PathFixture {
    cue: MemoryCueV1,
    retrieval: RetrievalPolicyV1,
    candidates: Vec<RetrievalChannelCandidateV1>,
    union: CandidateUnionV1,
    snapshot: EngramSnapshotV1,
    policy: EngramDynamicsPolicyV1,
}

fn path_fixture(edge_count: usize) -> Result<PathFixture, EngramErrorV1> {
    let cue = cue();
    let retrieval = retrieval_policy(/*maximum_results*/ 1);
    let candidates = vec![candidate(/*number*/ 1, FixedQ32::ONE.raw())];
    let union = build_candidate_union(&cue, &retrieval, candidates.clone())
        .map_err(EngramErrorV1::Recall)?;
    let names = (0..9)
        .map(|index| format!("{}{index:04}", "n".repeat(/*n*/ 124)))
        .collect::<Vec<_>>();
    let nodes = names
        .iter()
        .map(|name| {
            node(
                name,
                EngramPopulationV1::SemanticConcept,
                vec![support(/*number*/ 1)],
                FixedQ32::ZERO,
            )
        })
        .collect();
    let mut edges = Vec::new();
    for source in &names {
        for target in &names {
            if source == target {
                continue;
            }
            for relation in [SynapseRelationV1::Temporal, SynapseRelationV1::Supports] {
                let raw = [1, -1, 2, -2][edges.len() % 4];
                edges.push(synapse(source, target, relation, FixedQ32::from_raw(raw)));
            }
        }
    }
    edges.truncate(edge_count);
    assert_eq!(edges.len(), edge_count);
    let snapshot = EngramSnapshotV1::new(
        cue.snapshot_key.vector_digest,
        digest("final-path-order"),
        nodes,
        edges,
    )?;
    let mut policy = EngramDynamicsPolicyV1::product_default()?;
    policy.maximum_settling_steps = 2;
    policy.maximum_graph_hops = 0;
    policy.leak = FixedQ32::ZERO;
    policy.lateral_inhibition = FixedQ32::ZERO;
    policy.minimum_activation = FixedQ32::ZERO;
    Ok(PathFixture {
        cue,
        retrieval,
        candidates,
        union,
        snapshot,
        policy,
    })
}

#[test]
fn path_keys_keep_signed_payload_full_edge_ordinals_and_a_three_cycle() -> Result<(), EngramErrorV1>
{
    let top = 1_i64 << 47;
    for (pairs, keys, order) in [
        (
            vec![(32767, 1), (0, 0), (32766, -2)],
            vec![32768, 32767, 65537],
            vec![2, 0, 1],
        ),
        (
            vec![
                (0, FixedQ32::ONE.raw() - 1),
                (32767, -FixedQ32::ONE.raw()),
                (1, FixedQ32::ONE.raw()),
                (32766, -1),
            ],
            vec![top - 1, top, top + 32766, 32769],
            vec![2, 1, 0, 3],
        ),
        (
            vec![(0, -FixedQ32::ONE.raw()), (32767, 0)],
            vec![top + 32767, 0],
            vec![0, 1],
        ),
    ] {
        let mut paths = pairs
            .into_iter()
            .map(|(i, raw)| (i, FixedQ32::from_raw(raw)))
            .collect::<Vec<_>>();
        assert_eq!(original_indices(&paths), order);
        let expected = order.iter().map(|index| paths[*index]).collect::<Vec<_>>();
        path_order::order_paths_with(&mut paths, |rows| {
            assert_eq!(rows.iter().map(|row| row.0).collect::<Vec<_>>(), keys);
            apply_reply(rows, &order)
        })?;
        assert_eq!(paths, expected);
    }
    for count in [0, 1, MAX_ACTIVATION_PATHS] {
        let mut paths = (0..count)
            .map(|i| {
                (
                    32767 - i,
                    FixedQ32::from_raw([1, -1, FixedQ32::ONE.raw(), -FixedQ32::ONE.raw()][i % 4]),
                )
            })
            .collect::<Vec<_>>();
        let order = original_indices(&paths);
        let expected = order.iter().map(|index| paths[*index]).collect::<Vec<_>>();
        order_through_codec(&mut paths)?;
        assert_eq!(paths, expected);
    }
    Ok(())
}

#[test]
fn path_domain_and_late_reply_refusal_leave_every_original_payload_unchanged() {
    for mut paths in [
        vec![(MAX_ENGRAM_SYNAPSES, FixedQ32::ONE)],
        vec![(0, FixedQ32::from_raw(FixedQ32::ONE.raw() + 1))],
        vec![(0, FixedQ32::from_raw(-FixedQ32::ONE.raw() - 1))],
        vec![(0, FixedQ32::from_raw(i64::MIN))],
        vec![(0, FixedQ32::ONE); MAX_ACTIVATION_PATHS + 1],
    ] {
        let before = paths.clone();
        let called = Cell::new(/*value*/ false);
        let result = path_order::order_paths_with(&mut paths, |_| {
            called.set(/*val*/ true);
            Err(RecallErrorV1::Arithmetic)
        });
        assert_eq!(result, Err(EngramErrorV1::Arithmetic));
        assert!(!called.get());
        assert_eq!(paths, before);
    }
    let mut paths = (0..MAX_ACTIVATION_PATHS)
        .map(|i| {
            (
                MAX_ENGRAM_SYNAPSES - 1 - i,
                FixedQ32::from_raw(if i % 2 == 0 { 1 } else { -1 }),
            )
        })
        .collect::<Vec<_>>();
    let before = paths.clone();
    let mut order = original_indices(&paths);
    let count = order.len();
    order.swap(count - 2, count - 1);
    assert_eq!(
        path_order::order_paths_with(&mut paths, |rows| apply_reply(rows, &order)),
        Err(EngramErrorV1::Recall(RecallErrorV1::NativeBoundary))
    );
    assert_eq!(paths, before);
    for (failure, expected) in [
        (RecallErrorV1::Arithmetic, EngramErrorV1::Arithmetic),
        (
            RecallErrorV1::NativeBoundary,
            EngramErrorV1::Recall(RecallErrorV1::NativeBoundary),
        ),
    ] {
        assert_eq!(
            path_order::order_paths_with(&mut paths, |rows| {
                rows.swap(/*a*/ 0, /*b*/ 1);
                Err(failure)
            }),
            Err(expected)
        );
        assert_eq!(paths, before);
    }
}

#[test]
fn final_path_order_preserves_full_receipts_packets_and_the_preexisting_partition()
-> Result<(), EngramErrorV1> {
    for (edge_count, limit) in [(0, 64), (1, 1), (64, 64), (65, 64), (144, 1), (144, 64)] {
        let mut fixture = path_fixture(edge_count)?;
        fixture.policy.maximum_activation_paths = limit;
        let before = (
            fixture.union.clone(),
            fixture.snapshot.clone(),
            fixture.policy.clone(),
        );
        let expected = reference::settle_engram(
            &fixture.cue,
            &fixture.union,
            &fixture.snapshot,
            &fixture.policy,
        )?;
        // Every node is a seeded ONE at step one. Thus the final-step delta
        // equals the stored signed weight; its complete identity order is
        // derived below without the new key encoder, kernel or receipt validator.
        let mut expected_paths = fixture
            .snapshot
            .synapses
            .iter()
            .map(|edge| EngramActivationPathV1 {
                source_node_id: edge.source_node_id.clone(),
                target_node_id: edge.target_node_id.clone(),
                relation: edge.relation,
                contribution: edge.weight,
            })
            .collect::<Vec<_>>();
        expected_paths.sort_by(|a, b| {
            b.contribution
                .raw()
                .unsigned_abs()
                .cmp(&a.contribution.raw().unsigned_abs())
                .then_with(|| a.source_node_id.cmp(&b.source_node_id))
                .then_with(|| a.target_node_id.cmp(&b.target_node_id))
                .then_with(|| a.relation.cmp(&b.relation))
        });
        expected_paths.truncate(limit as usize);
        assert_eq!(expected.activation_paths, expected_paths);
        let called = Cell::new(/*value*/ 0);
        let actual = settle_engram_with_path_order(
            &fixture.cue,
            &fixture.union,
            &fixture.snapshot,
            &fixture.policy,
            |paths| {
                called.set(called.get() + 1);
                assert_eq!(paths.len(), edge_count.min(limit as usize));
                order_through_codec(paths)
            },
        )?;
        assert_eq!(called.get(), 1);
        assert_eq!(actual, expected);
        assert_eq!(
            settle_engram(
                &fixture.cue,
                &fixture.union,
                &fixture.snapshot,
                &fixture.policy
            )?,
            expected
        );
        let expected_packet = reference::recall_with_engram(
            &fixture.cue,
            &fixture.retrieval,
            fixture.candidates.clone(),
            &fixture.snapshot,
            &fixture.policy,
        )?;
        let packet = recall_with_engram(
            &fixture.cue,
            &fixture.retrieval,
            fixture.candidates,
            &fixture.snapshot,
            &fixture.policy,
        )?;
        assert_eq!(packet.engram.as_ref(), Some(&actual));
        assert_eq!(packet, expected_packet);
        assert_eq!((fixture.union, fixture.snapshot, fixture.policy), before);
    }
    Ok(())
}

#[test]
fn path_order_keeps_earlier_validation_priority_and_fails_before_receipt_construction()
-> Result<(), EngramErrorV1> {
    let fixture = path_fixture(/*edge_count*/ 65)?;
    let mut invalid_snapshot = fixture.snapshot.clone();
    invalid_snapshot.nodes.swap(/*a*/ 0, /*b*/ 1);
    let mut invalid_policy = fixture.policy.clone();
    invalid_policy.maximum_activation_paths = 0;
    for (snapshot, policy, expected) in [
        (
            &invalid_snapshot,
            &invalid_policy,
            EngramErrorV1::NonCanonical("nodes"),
        ),
        (
            &fixture.snapshot,
            &invalid_policy,
            EngramErrorV1::ActivationPathLimitExceeded,
        ),
    ] {
        let called = Cell::new(/*value*/ false);
        let result =
            settle_engram_with_path_order(&fixture.cue, &fixture.union, snapshot, policy, |_| {
                called.set(/*val*/ true);
                Err(EngramErrorV1::Arithmetic)
            });
        assert_eq!(result, Err(expected.clone()));
        assert_eq!(
            reference::settle_engram(&fixture.cue, &fixture.union, snapshot, policy),
            Err(expected)
        );
        assert!(!called.get());
    }
    let before = (
        fixture.union.clone(),
        fixture.snapshot.clone(),
        fixture.policy.clone(),
    );
    enum Refusal {
        Invocation,
        MalformedReply,
    }

    for refusal in [Refusal::Invocation, Refusal::MalformedReply] {
        let calls = Cell::new(/*value*/ 0);
        let result = settle_engram_with_path_order(
            &fixture.cue,
            &fixture.union,
            &fixture.snapshot,
            &fixture.policy,
            |paths| {
                calls.set(calls.get() + 1);
                let before = paths.to_vec();
                let mut order = original_indices(paths);
                let count = order.len();
                order.swap(count - 2, count - 1);
                let result = path_order::order_paths_with(paths, |rows| match refusal {
                    Refusal::Invocation => crate::generation_bound::order_admitted_scores_with(
                        rows,
                        |row| row.0,
                        |_, _, _| Err(RecallErrorV1::NativeBoundary),
                    ),
                    Refusal::MalformedReply => apply_reply(rows, &order),
                });
                assert_eq!(&*paths, before.as_slice());
                result
            },
        );
        assert_eq!(calls.get(), 1);
        assert_eq!(
            result,
            Err(EngramErrorV1::Recall(RecallErrorV1::NativeBoundary))
        );
        assert_eq!(
            (&fixture.union, &fixture.snapshot, &fixture.policy),
            (&before.0, &before.1, &before.2)
        );
    }
    Ok(())
}
