//! Original sparse selection and complete receipts against the real host codec.
//! Explicit permutation replies are protocol fixtures, not native execution.

use std::cell::Cell;
use std::cmp::Reverse;

use super::*;

#[derive(Clone, Copy)]
enum PopulationLayout {
    Interleaved,
    OnePopulation,
}

fn sparse_fixture(
    cue: &MemoryCueV1,
    count: usize,
    values: &[i64],
    layout: PopulationLayout,
) -> Result<(EngramSnapshotV1, Vec<FixedQ32>), EngramErrorV1> {
    let mut nodes = Vec::with_capacity(count);
    let mut raw = Vec::with_capacity(count);
    for index in 0..count {
        let value = FixedQ32::from_raw(values[index % values.len()]);
        let population = match layout {
            PopulationLayout::Interleaved => {
                EngramPopulationV1::ALL[(index * 3 + 1) % EngramPopulationV1::ALL.len()]
            }
            PopulationLayout::OnePopulation => EngramPopulationV1::ALL[0],
        };
        nodes.push(node(
            &format!("{}{index:04}", "n".repeat(/*n*/ 124)),
            population,
            vec![support(/*number*/ 1)],
            FixedQ32::from_raw(FixedQ32::ONE.raw() - value.raw()),
        ));
        raw.push(value);
    }
    let snapshot = EngramSnapshotV1::new(
        cue.snapshot_key.vector_digest,
        digest("sparse-global-order"),
        nodes,
        Vec::new(),
    )?;
    Ok((snapshot, raw))
}

fn original_order(rows: &[(i64, FixedQ32, usize)]) -> Vec<usize> {
    let mut order = (0..rows.len()).collect::<Vec<_>>();
    order.sort_by_key(|index| (Reverse(rows[*index].1), rows[*index].2));
    order
}

fn key_frame(keys: &[i64]) -> Vec<u8> {
    let mut frame = 1_u64.to_le_bytes().to_vec();
    frame.extend_from_slice(&(keys.len() as u64).to_le_bytes());
    for key in keys {
        frame.extend_from_slice(&key.to_le_bytes());
    }
    frame
}

fn apply_reply(
    rows: &mut [(i64, FixedQ32, usize)],
    expected_source: &[u8],
    order: &[usize],
) -> Result<(), RecallErrorV1> {
    let count = rows.len();
    let mut reply = 1_u64.to_le_bytes().to_vec();
    reply.extend_from_slice(&(count as u64).to_le_bytes());
    for index in order {
        reply.extend_from_slice(&(*index as u64).to_le_bytes());
    }
    crate::generation_bound::order_admitted_scores_with(
        rows,
        |row| row.0,
        |source, output, workspace| {
            assert_eq!(source, expected_source);
            assert_eq!(output.len(), 16 + 8 * count);
            assert_eq!(workspace.len(), 8 * count);
            output.copy_from_slice(&reply);
            Ok(reply.len() as u32)
        },
    )
}

#[test]
fn sparse_selection_matches_original_activation_and_receipts_at_both_limits()
-> Result<(), EngramErrorV1> {
    let cue = cue();
    let union = build_candidate_union(
        &cue,
        &retrieval_policy(/*maximum_results*/ 16),
        vec![candidate(/*number*/ 1, FixedQ32::ONE.raw())],
    )
    .map_err(EngramErrorV1::Recall)?;
    let bits = [1, 2, FixedQ32::ONE.raw() - 1, FixedQ32::ONE.raw()];
    let ones = [FixedQ32::ONE.raw()];
    let smallest = [1_i64];
    use PopulationLayout::Interleaved;
    use PopulationLayout::OnePopulation;
    for (count, layout, per_population, total, inhibition, frame_count, values) in [
        (0, Interleaved, 64, 448, FixedQ32::ZERO, 0, bits.as_slice()),
        (1, Interleaved, 1, 1, FixedQ32::ZERO, 1, bits.as_slice()),
        (
            448,
            Interleaved,
            64,
            448,
            FixedQ32::ZERO,
            448,
            bits.as_slice(),
        ),
        (
            448,
            Interleaved,
            64,
            1,
            FixedQ32::ZERO,
            448,
            ones.as_slice(),
        ),
        (
            4096,
            OnePopulation,
            64,
            448,
            FixedQ32::ZERO,
            64,
            bits.as_slice(),
        ),
        (448, Interleaved, 1, 448, FixedQ32::ZERO, 7, bits.as_slice()),
        (
            448,
            Interleaved,
            64,
            448,
            FixedQ32::from_raw(/*raw*/ 1),
            448,
            smallest.as_slice(),
        ),
    ] {
        let (snapshot, raw) = sparse_fixture(&cue, count, values, layout)?;
        let mut policy = EngramDynamicsPolicyV1::product_default()?;
        policy.maximum_settling_steps = 1;
        policy.maximum_graph_hops = 0;
        policy.leak = FixedQ32::ZERO;
        policy.minimum_activation = FixedQ32::ZERO;
        policy.maximum_active_per_population = per_population;
        policy.maximum_active_nodes = total;
        policy.lateral_inhibition = inhibition;
        policy.validate()?;
        let expected_receipt = reference::settle_engram(&cue, &union, &snapshot, &policy)?;
        let actual_receipt = settle_engram(&cue, &union, &snapshot, &policy)?;
        assert_eq!(actual_receipt, expected_receipt);
        let raw_by_id = snapshot
            .nodes
            .iter()
            .zip(&raw)
            .map(|(node, value)| (node.node_id.clone(), *value))
            .collect::<BTreeMap<_, _>>();
        let node_map = snapshot
            .nodes
            .iter()
            .map(|node| (node.node_id.clone(), node))
            .collect::<BTreeMap<_, _>>();
        let expected = original_sparse_select(&raw_by_id, &node_map, &policy)?;
        let expected = snapshot
            .nodes
            .iter()
            .map(|node| expected[&node.node_id])
            .collect::<Vec<_>>();
        let expected_active = snapshot
            .nodes
            .iter()
            .zip(&expected)
            .filter(|(_, value)| **value > FixedQ32::ZERO)
            .map(|(node, value)| (node.node_id.clone(), *value))
            .collect::<BTreeMap<_, _>>();
        let actual_active = actual_receipt
            .active_nodes
            .iter()
            .map(|node| (node.node_id.clone(), node.activation))
            .collect::<BTreeMap<_, _>>();
        assert_eq!(actual_active, expected_active);
        let mut activation = vec![FixedQ32::from_raw(/*raw*/ 17); count];
        let calls = Cell::new(/*value*/ 0);
        sparse_select_with(&snapshot.nodes, &raw, &mut activation, &policy, |ranked| {
            assert_eq!(ranked.len(), frame_count);
            sparse_order::order_ranked_with(ranked, |rows| {
                calls.set(calls.get() + 1);
                let order = original_order(rows);
                let source = key_frame(&rows.iter().map(|row| row.0).collect::<Vec<_>>());
                apply_reply(rows, &source, &order)
            })
        })?;
        assert_eq!(calls.get(), 1);
        assert_eq!(activation, expected);
    }
    Ok(())
}

#[test]
fn sparse_keys_preserve_raw_bit_priority_full_ordinals_and_a_three_cycle()
-> Result<(), EngramErrorV1> {
    let top = 1_i64 << 44;
    for (pairs, keys, order) in [
        (
            vec![(1, 4095), (0, 0), (2, 4094)],
            vec![4096, 4095, 8193],
            vec![2, 0, 1],
        ),
        (
            vec![
                (FixedQ32::ONE.raw() - 1, 0),
                (FixedQ32::ONE.raw(), 4095),
                (FixedQ32::ONE.raw(), 1),
                (0, 4094),
            ],
            vec![top - 1, top, top + 4094, 1],
            vec![2, 1, 0, 3],
        ),
        (
            vec![(FixedQ32::ONE.raw(), 0), (0, 4095)],
            vec![top + 4095, 0],
            vec![0, 1],
        ),
    ] {
        let mut ranked = pairs
            .into_iter()
            .map(|(value, ordinal)| (Reverse(FixedQ32::from_raw(value)), ordinal))
            .collect::<Vec<_>>();
        let mut expected = ranked.clone();
        expected.sort_unstable();
        let source = key_frame(&keys);
        sparse_order::order_ranked_with(&mut ranked, |rows| {
            assert_eq!(original_order(rows), order);
            apply_reply(rows, &source, &order)
        })?;
        assert_eq!(ranked, expected);
    }
    Ok(())
}

#[test]
fn sparse_last_pair_refusal_keeps_every_ranked_value_and_activation() -> Result<(), EngramErrorV1> {
    let cue = cue();
    let (snapshot, raw) = sparse_fixture(
        &cue,
        MAX_ACTIVE_NODES,
        &[FixedQ32::ONE.raw()],
        PopulationLayout::Interleaved,
    )?;
    let policy = EngramDynamicsPolicyV1::product_default()?;
    let mut activation = vec![FixedQ32::from_raw(/*raw*/ 17); snapshot.nodes.len()];
    let before = activation.clone();
    let result = sparse_select_with(&snapshot.nodes, &raw, &mut activation, &policy, |ranked| {
        let before = ranked.to_vec();
        assert_eq!(ranked.len(), MAX_ACTIVE_NODES);
        let result = sparse_order::order_ranked_with(ranked, |rows| {
            let mut order = original_order(rows);
            let count = order.len();
            order.swap(count - 2, count - 1);
            let source = key_frame(&rows.iter().map(|row| row.0).collect::<Vec<_>>());
            apply_reply(rows, &source, &order)
        });
        assert_eq!(&*ranked, before.as_slice());
        result
    });
    assert_eq!(
        result,
        Err(EngramErrorV1::Recall(RecallErrorV1::NativeBoundary))
    );
    assert_eq!(activation, before);
    Ok(())
}

#[test]
fn sparse_original_inhibition_error_precedes_the_order_callback() -> Result<(), EngramErrorV1> {
    let cue = cue();
    let (snapshot, raw) = sparse_fixture(
        &cue,
        /*count*/ 3,
        &[FixedQ32::ONE.raw()],
        PopulationLayout::OnePopulation,
    )?;
    let mut policy = EngramDynamicsPolicyV1::product_default()?;
    // Exercise the existing private arithmetic refusal directly. Public settle
    // still rejects this policy before reaching sparse selection.
    policy.lateral_inhibition = FixedQ32::from_raw(i64::MAX);
    let raw_by_id = snapshot
        .nodes
        .iter()
        .zip(&raw)
        .map(|(node, value)| (node.node_id.clone(), *value))
        .collect::<BTreeMap<_, _>>();
    let node_map = snapshot
        .nodes
        .iter()
        .map(|node| (node.node_id.clone(), node))
        .collect::<BTreeMap<_, _>>();
    assert_eq!(
        original_sparse_select(&raw_by_id, &node_map, &policy),
        Err(EngramErrorV1::Arithmetic)
    );
    let mut activation = vec![FixedQ32::from_raw(/*raw*/ 17); raw.len()];
    let before = activation.clone();
    let called = Cell::new(/*value*/ false);
    let result = sparse_select_with(&snapshot.nodes, &raw, &mut activation, &policy, |_| {
        called.set(/*val*/ true);
        Err(EngramErrorV1::Arithmetic)
    });
    assert_eq!(result, Err(EngramErrorV1::Arithmetic));
    assert!(!called.get());
    assert_eq!(activation, before);
    Ok(())
}

// Frozen original reference; only the function name and indentation differ.
fn original_sparse_select(
    raw: &BTreeMap<StableId, FixedQ32>,
    node_map: &BTreeMap<StableId, &EngramNodeV1>,
    policy: &EngramDynamicsPolicyV1,
) -> Result<BTreeMap<StableId, FixedQ32>, EngramErrorV1> {
    let mut selected = BTreeMap::new();
    let maximum_per_population =
        usize::try_from(policy.maximum_active_per_population).unwrap_or(usize::MAX);
    for population in EngramPopulationV1::ALL {
        let mut group = raw
            .iter()
            .filter_map(|(node_id, value)| {
                node_map
                    .get(node_id)
                    .filter(|node| node.population == population && *value > FixedQ32::ZERO)
                    .map(|_| (node_id.clone(), *value))
            })
            .collect::<Vec<_>>();
        group.sort_by(|left, right| right.1.cmp(&left.1).then_with(|| left.0.cmp(&right.0)));
        group.truncate(maximum_per_population);
        for (rank, (node_id, value)) in group.into_iter().enumerate() {
            let inhibition = scalar_mul(policy.lateral_inhibition, rank)?;
            let inhibited = value
                .checked_sub(inhibition)
                .unwrap_or(FixedQ32::ZERO)
                .clamp(FixedQ32::ZERO, FixedQ32::ONE)
                .map_err(|_| EngramErrorV1::Arithmetic)?;
            selected.insert(node_id, inhibited);
        }
    }
    let mut ranked = selected.into_iter().collect::<Vec<_>>();
    ranked.sort_by(|left, right| right.1.cmp(&left.1).then_with(|| left.0.cmp(&right.0)));
    ranked.truncate(usize::try_from(policy.maximum_active_nodes).unwrap_or(usize::MAX));
    let active = ranked.into_iter().collect::<BTreeMap<_, _>>();
    Ok(raw
        .keys()
        .map(|node_id| {
            (
                node_id.clone(),
                active.get(node_id).copied().unwrap_or(FixedQ32::ZERO),
            )
        })
        .collect())
}

#[test]
fn population_order_matches_original_activation_and_complete_recall_after_cutoffs()
-> Result<(), EngramErrorV1> {
    let cue = cue();
    let retrieval = retrieval_policy(/*maximum_results*/ 16);
    let candidates = vec![candidate(/*number*/ 1, FixedQ32::ONE.raw())];
    let union = build_candidate_union(&cue, &retrieval, candidates.clone())
        .map_err(EngramErrorV1::Recall)?;
    let bits = [1, 2, FixedQ32::ONE.raw() - 1, FixedQ32::ONE.raw()];
    let ones = [FixedQ32::ONE.raw()];
    let smallest = [1_i64];
    use PopulationLayout::Interleaved;
    use PopulationLayout::OnePopulation;
    for (count, layout, per_population, total, inhibition, values) in [
        (0, Interleaved, 64, 448, FixedQ32::ZERO, bits.as_slice()),
        (1, Interleaved, 1, 1, FixedQ32::ZERO, bits.as_slice()),
        (448, Interleaved, 64, 448, FixedQ32::ZERO, bits.as_slice()),
        (448, Interleaved, 64, 1, FixedQ32::ZERO, ones.as_slice()),
        (
            4096,
            OnePopulation,
            64,
            448,
            FixedQ32::ZERO,
            bits.as_slice(),
        ),
        (448, Interleaved, 1, 448, FixedQ32::ZERO, bits.as_slice()),
        (
            448,
            Interleaved,
            64,
            448,
            FixedQ32::from_raw(/*raw*/ 1),
            smallest.as_slice(),
        ),
    ] {
        let (snapshot, raw) = sparse_fixture(&cue, count, values, layout)?;
        let mut policy = EngramDynamicsPolicyV1::product_default()?;
        policy.maximum_settling_steps = 1;
        policy.maximum_graph_hops = 0;
        policy.leak = FixedQ32::ZERO;
        policy.minimum_activation = FixedQ32::ZERO;
        policy.maximum_active_per_population = per_population;
        policy.maximum_active_nodes = total;
        policy.lateral_inhibition = inhibition;
        policy.validate()?;
        let expected_receipt = reference::settle_engram(&cue, &union, &snapshot, &policy)?;
        assert_eq!(
            settle_engram(&cue, &union, &snapshot, &policy)?,
            expected_receipt
        );
        assert_eq!(
            recall_with_engram(&cue, &retrieval, candidates.clone(), &snapshot, &policy)?,
            reference::recall_with_engram(
                &cue,
                &retrieval,
                candidates.clone(),
                &snapshot,
                &policy,
            )?
        );
        let raw_by_id = snapshot
            .nodes
            .iter()
            .zip(&raw)
            .map(|(node, value)| (node.node_id.clone(), *value))
            .collect::<BTreeMap<_, _>>();
        let node_map = snapshot
            .nodes
            .iter()
            .map(|node| (node.node_id.clone(), node))
            .collect::<BTreeMap<_, _>>();
        let expected = original_sparse_select(&raw_by_id, &node_map, &policy)?;
        let expected = snapshot
            .nodes
            .iter()
            .map(|node| expected[&node.node_id])
            .collect::<Vec<_>>();
        let expected_groups = EngramPopulationV1::ALL.map(|population| {
            let mut selected = snapshot
                .nodes
                .iter()
                .zip(&raw)
                .enumerate()
                .filter(|(_, (node, value))| {
                    node.population == population && **value > FixedQ32::ZERO
                })
                .map(|(ordinal, (_, value))| (Reverse(*value), ordinal))
                .collect::<Vec<_>>();
            // Independent full-payload order, before taking the original cut.
            selected.sort_unstable();
            selected.truncate(per_population as usize);
            selected
        });
        let mut activation = vec![FixedQ32::from_raw(/*raw*/ 17); count];
        let mut group_lengths = Vec::new();
        let final_calls = Cell::new(/*value*/ 0);
        sparse_select_with_orders(
            &snapshot.nodes,
            &raw,
            &mut activation,
            &policy,
            |group| {
                let population = group_lengths.len();
                group_lengths.push(group.len());
                let mut observed = group.to_vec();
                observed.sort_unstable();
                assert_eq!(observed, expected_groups[population]);
                sparse_order::order_ranked_with(group, |rows| {
                    let order = original_order(rows);
                    let source = key_frame(&rows.iter().map(|row| row.0).collect::<Vec<_>>());
                    apply_reply(rows, &source, &order)
                })?;
                assert_eq!(&*group, expected_groups[population].as_slice());
                Ok(())
            },
            |ranked| {
                final_calls.set(final_calls.get() + 1);
                sparse_order::order_ranked_with(ranked, |rows| {
                    let order = original_order(rows);
                    let source = key_frame(&rows.iter().map(|row| row.0).collect::<Vec<_>>());
                    apply_reply(rows, &source, &order)
                })
            },
        )?;
        assert_eq!(
            group_lengths,
            expected_groups.iter().map(Vec::len).collect::<Vec<_>>()
        );
        assert_eq!(final_calls.get(), 1);
        assert_eq!(activation, expected);
    }
    Ok(())
}

#[test]
fn population_order_preserves_full_ordinals_after_partition_and_a_three_cycle()
-> Result<(), EngramErrorV1> {
    let cue = cue();
    let mut values = vec![0_i64; MAX_ENGRAM_NODES];
    values[0] = 2;
    values[1] = 1;
    values[2048] = 2;
    values[4095] = 2;
    let (snapshot, raw) = sparse_fixture(
        &cue,
        MAX_ENGRAM_NODES,
        &values,
        PopulationLayout::OnePopulation,
    )?;
    let mut policy = EngramDynamicsPolicyV1::product_default()?;
    policy.maximum_active_per_population = 3;
    policy.maximum_active_nodes = 3;
    policy.minimum_activation = FixedQ32::ZERO;
    policy.lateral_inhibition = FixedQ32::from_raw(/*raw*/ 1);
    policy.validate()?;
    let mut expected = vec![FixedQ32::ZERO; MAX_ENGRAM_NODES];
    expected[0] = FixedQ32::from_raw(/*raw*/ 2);
    expected[2048] = FixedQ32::from_raw(/*raw*/ 1);
    let mut activation = vec![FixedQ32::from_raw(/*raw*/ 17); MAX_ENGRAM_NODES];
    let mut group_calls = 0;
    sparse_select_with_orders(
        &snapshot.nodes,
        &raw,
        &mut activation,
        &policy,
        |group| {
            group_calls += 1;
            if group_calls == 1 {
                let mut observed = group.to_vec();
                observed.sort_unstable();
                assert_eq!(
                    observed,
                    [0, 2048, 4095]
                        .map(|ordinal| (Reverse(FixedQ32::from_raw(/*raw*/ 2)), ordinal))
                );
                // Exercise an allowed retained permutation, independently of
                // the implementation-specific select_nth output arrangement.
                group.sort_unstable();
                group.rotate_left(/*mid*/ 1);
                let before = group.to_vec();
                sparse_order::order_ranked_with(group, |rows| {
                    assert_eq!(
                        rows.iter()
                            .map(|row| (Reverse(row.1), row.2))
                            .collect::<Vec<_>>(),
                        before
                    );
                    apply_reply(rows, &key_frame(&[10239, 8192, 12287]), &[2, 0, 1])
                })
            } else {
                assert!(group.is_empty());
                sparse_order::order_ranked_with(group, |rows| {
                    apply_reply(rows, &key_frame(&[]), &[])
                })
            }
        },
        |ranked| {
            ranked.sort_unstable();
            Ok(())
        },
    )?;
    assert_eq!(group_calls, EngramPopulationV1::ALL.len());
    assert_eq!(activation, expected);
    Ok(())
}

#[test]
fn population_last_group_reply_refusal_keeps_activation_and_skips_final_order()
-> Result<(), EngramErrorV1> {
    #[derive(Clone, Copy)]
    enum Refusal {
        LastPair,
        NativeBridge,
        DomainBridge,
    }

    let cue = cue();
    let (snapshot, raw) = sparse_fixture(
        &cue,
        MAX_ACTIVE_NODES,
        &[FixedQ32::ONE.raw()],
        PopulationLayout::Interleaved,
    )?;
    let policy = EngramDynamicsPolicyV1::product_default()?;
    for refusal in [
        Refusal::LastPair,
        Refusal::NativeBridge,
        Refusal::DomainBridge,
    ] {
        let mut activation = vec![FixedQ32::from_raw(/*raw*/ 17); snapshot.nodes.len()];
        let before = activation.clone();
        let group_calls = Cell::new(/*value*/ 0);
        let successful_groups = Cell::new(/*value*/ 0);
        let final_called = Cell::new(/*value*/ false);
        let result = sparse_select_with_orders(
            &snapshot.nodes,
            &raw,
            &mut activation,
            &policy,
            |group| {
                group_calls.set(group_calls.get() + 1);
                assert_eq!(group.len(), MAX_ACTIVE_PER_POPULATION);
                let before_group = group.to_vec();
                let result = sparse_order::order_ranked_with(group, |rows| {
                    let before_rows = rows.to_vec();
                    let mut order = original_order(rows);
                    let source = key_frame(&rows.iter().map(|row| row.0).collect::<Vec<_>>());
                    if group_calls.get() < EngramPopulationV1::ALL.len() {
                        return apply_reply(rows, &source, &order);
                    }
                    let result = match refusal {
                        Refusal::LastPair => {
                            let count = order.len();
                            order.swap(count - 2, count - 1);
                            apply_reply(rows, &source, &order)
                        }
                        Refusal::NativeBridge | Refusal::DomainBridge => {
                            crate::generation_bound::order_admitted_scores_with(
                                rows,
                                |row| row.0,
                                |actual_source, _, _| {
                                    assert_eq!(actual_source, source);
                                    Err(match refusal {
                                        Refusal::NativeBridge => RecallErrorV1::NativeBoundary,
                                        Refusal::DomainBridge => RecallErrorV1::Arithmetic,
                                        Refusal::LastPair => unreachable!(),
                                    })
                                },
                            )
                        }
                    };
                    assert_eq!(&*rows, before_rows.as_slice());
                    result
                });
                if group_calls.get() == EngramPopulationV1::ALL.len() {
                    assert_eq!(&*group, before_group.as_slice());
                } else {
                    assert_eq!(result, Ok(()));
                    successful_groups.set(successful_groups.get() + 1);
                }
                result
            },
            |_| {
                final_called.set(/*val*/ true);
                Ok(())
            },
        );
        let expected = match refusal {
            Refusal::LastPair | Refusal::NativeBridge => {
                EngramErrorV1::Recall(RecallErrorV1::NativeBoundary)
            }
            Refusal::DomainBridge => EngramErrorV1::Arithmetic,
        };
        assert_eq!(result, Err(expected));
        assert_eq!(group_calls.get(), EngramPopulationV1::ALL.len());
        assert_eq!(successful_groups.get(), EngramPopulationV1::ALL.len() - 1);
        assert!(!final_called.get());
        assert_eq!(activation, before);
    }
    Ok(())
}

#[test]
fn population_order_retains_private_wide_values_and_public_validation_priority()
-> Result<(), EngramErrorV1> {
    let cue = cue();
    let (snapshot, _) = sparse_fixture(
        &cue,
        /*count*/ 65,
        &[FixedQ32::ONE.raw()],
        PopulationLayout::OnePopulation,
    )?;
    let union = build_candidate_union(
        &cue,
        &retrieval_policy(/*maximum_results*/ 16),
        vec![candidate(/*number*/ 1, FixedQ32::ONE.raw())],
    )
    .map_err(EngramErrorV1::Recall)?;
    let mut policy = EngramDynamicsPolicyV1::product_default()?;
    policy.maximum_active_per_population = 65;
    policy.maximum_active_nodes = 65;
    policy.lateral_inhibition = FixedQ32::ZERO;
    assert_eq!(
        policy.validate(),
        Err(EngramErrorV1::ActivePopulationLimitExceeded)
    );
    assert_eq!(
        settle_engram(&cue, &union, &snapshot, &policy),
        Err(EngramErrorV1::ActivePopulationLimitExceeded)
    );
    assert_eq!(
        reference::settle_engram(&cue, &union, &snapshot, &policy),
        Err(EngramErrorV1::ActivePopulationLimitExceeded)
    );
    let mut malformed = snapshot.clone();
    malformed.nodes.swap(/*a*/ 0, /*b*/ 1);
    assert_eq!(
        settle_engram(&cue, &union, &malformed, &policy),
        Err(EngramErrorV1::NonCanonical("nodes"))
    );
    // This deliberately wider private input is not public admission. The old
    // wrapper retains Rust group ordering and the original post-inhibition clamp.
    let raw = vec![FixedQ32::from_raw(2 * FixedQ32::ONE.raw()); snapshot.nodes.len()];
    let raw_by_id = snapshot
        .nodes
        .iter()
        .zip(&raw)
        .map(|(node, value)| (node.node_id.clone(), *value))
        .collect::<BTreeMap<_, _>>();
    let node_map = snapshot
        .nodes
        .iter()
        .map(|node| (node.node_id.clone(), node))
        .collect::<BTreeMap<_, _>>();
    let expected = original_sparse_select(&raw_by_id, &node_map, &policy)?;
    let expected = snapshot
        .nodes
        .iter()
        .map(|node| expected[&node.node_id])
        .collect::<Vec<_>>();
    assert_eq!(expected, vec![FixedQ32::ONE; snapshot.nodes.len()]);
    let mut activation = vec![FixedQ32::from_raw(/*raw*/ 17); snapshot.nodes.len()];
    let final_calls = Cell::new(/*value*/ 0);
    sparse_select_with(&snapshot.nodes, &raw, &mut activation, &policy, |ranked| {
        final_calls.set(final_calls.get() + 1);
        ranked.sort_unstable();
        Ok(())
    })?;
    assert_eq!(final_calls.get(), 1);
    assert_eq!(activation, expected);
    Ok(())
}
