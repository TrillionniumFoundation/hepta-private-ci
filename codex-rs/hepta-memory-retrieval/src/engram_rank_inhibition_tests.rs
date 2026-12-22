//! Frozen scalar/sparse algorithms and explicit raw expectations for rank inhibition.
//! These ordinary tests do not claim native ABI or HIA execution qualification.

use super::*;

#[derive(Clone, Copy, Debug)]
enum RankLayout {
    OnePopulation,
    Interleaved,
}

fn rank_nodes(count: usize, layout: RankLayout) -> Vec<EngramNodeV1> {
    (0..count)
        .map(|index| {
            let population = match layout {
                RankLayout::OnePopulation => EngramPopulationV1::ALL[0],
                RankLayout::Interleaved => {
                    EngramPopulationV1::ALL[index % EngramPopulationV1::ALL.len()]
                }
            };
            node(
                &format!("{}{index:04}", "n".repeat(/*n*/ 124)),
                population,
                vec![support(/*number*/ 1)],
                FixedQ32::ZERO,
            )
        })
        .collect()
}

#[test]
fn rank_inhibition_matches_frozen_wide_arithmetic_at_every_bounded_rank() {
    let raw_values = [
        i64::MIN,
        i64::MIN + 1,
        -FixedQ32::ONE.raw() - 1,
        -FixedQ32::ONE.raw(),
        -1,
        0,
        1,
        FixedQ32::ONE.raw() - 1,
        FixedQ32::ONE.raw(),
        i64::MAX - 1,
        i64::MAX,
    ];
    for rank in 0..MAX_ACTIVE_PER_POPULATION {
        let mut cases = raw_values.to_vec();
        if rank != 0 {
            let divisor = i64::try_from(rank).unwrap_or_else(|error| panic!("{error}"));
            let lowest = i64::MIN / divisor;
            let highest = i64::MAX / divisor;
            cases.extend([lowest, highest]);
            if let Some(value) = lowest.checked_sub(/*rhs*/ 1) {
                cases.push(value);
            }
            if let Some(value) = highest.checked_add(/*rhs*/ 1) {
                cases.push(value);
            }
        }
        for raw in cases {
            let value = FixedQ32::from_raw(raw);
            assert_eq!(
                crate::engram::rank_inhibition::for_rank(value, rank),
                frozen_scalar_mul(value, rank),
                "raw={raw}, rank={rank}"
            );
        }
    }
    for (raw, rank, expected) in [
        (i64::MIN, 0, Ok(FixedQ32::ZERO)),
        (i64::MIN, 1, Ok(FixedQ32::from_raw(i64::MIN))),
        (i64::MAX, 1, Ok(FixedQ32::from_raw(i64::MAX))),
        (1, 63, Ok(FixedQ32::from_raw(/*raw*/ 63))),
        (-1, 63, Ok(FixedQ32::from_raw(/*raw*/ -63))),
        (i64::MIN, 2, Err(EngramErrorV1::Arithmetic)),
        (i64::MAX, 2, Err(EngramErrorV1::Arithmetic)),
    ] {
        assert_eq!(
            crate::engram::rank_inhibition::for_rank(FixedQ32::from_raw(raw), rank),
            expected
        );
    }
}

#[test]
fn rank_inhibition_keeps_wide_usize_inputs_and_exact_zero_products() {
    for rank in [64, 65, 4095, usize::MAX] {
        for raw in [i64::MIN, -1, 0, 1, i64::MAX] {
            let value = FixedQ32::from_raw(raw);
            assert_eq!(
                crate::engram::rank_inhibition::for_rank(value, rank),
                frozen_scalar_mul(value, rank),
                "raw={raw}, rank={rank}"
            );
            assert_eq!(
                crate::engram::scalar_mul(value, rank),
                frozen_scalar_mul(value, rank)
            );
        }
    }
    assert_eq!(
        crate::engram::rank_inhibition::for_rank(FixedQ32::ZERO, usize::MAX),
        Ok(FixedQ32::ZERO)
    );
    if let Ok(rank) = usize::try_from(u32::MAX) {
        assert_eq!(
            crate::engram::rank_inhibition::for_rank(FixedQ32::from_raw(/*raw*/ 1), rank),
            Ok(FixedQ32::from_raw(i64::from(u32::MAX)))
        );
    }
    if let Ok(rank) = usize::try_from(1_u64 << 63) {
        assert_eq!(
            crate::engram::rank_inhibition::for_rank(FixedQ32::from_raw(/*raw*/ -1), rank),
            Ok(FixedQ32::from_raw(i64::MIN))
        );
    }
}

#[test]
fn rank_inhibition_preserves_complete_sparse_results_and_invalid_cutoffs()
-> Result<(), EngramErrorV1> {
    for (count, layout, per_population, total, inhibition) in [
        (0, RankLayout::OnePopulation, 64, 448, FixedQ32::ONE.raw()),
        (1, RankLayout::OnePopulation, 64, 448, FixedQ32::ONE.raw()),
        (64, RankLayout::OnePopulation, 64, 448, 1),
        (
            448,
            RankLayout::Interleaved,
            64,
            448,
            FixedQ32::ONE.raw() / 64,
        ),
        (
            4096,
            RankLayout::OnePopulation,
            64,
            448,
            FixedQ32::ONE.raw(),
        ),
        (4096, RankLayout::Interleaved, 64, 448, 1),
        (65, RankLayout::OnePopulation, 65, 65, 1),
        (65, RankLayout::OnePopulation, 0, 448, i64::MAX),
        (65, RankLayout::OnePopulation, 65, 0, 1),
        (65, RankLayout::OnePopulation, u32::MAX, u32::MAX, -1),
    ] {
        let nodes = rank_nodes(count, layout);
        // The 65-node private cases retain every row, exercising rank 64.
        let raw = (0..count)
            .map(|index| {
                if count == 65 {
                    FixedQ32::ONE
                } else {
                    FixedQ32::from_raw(
                        [FixedQ32::ONE.raw(), FixedQ32::ONE.raw() / 2, 1, 0, -1][index % 5],
                    )
                }
            })
            .collect::<Vec<_>>();
        let mut policy = EngramDynamicsPolicyV1::product_default()?;
        policy.maximum_active_per_population = per_population;
        policy.maximum_active_nodes = total;
        policy.lateral_inhibition = FixedQ32::from_raw(inhibition);
        let initial = vec![FixedQ32::from_raw(/*raw*/ 17); count];
        let mut expected = initial.clone();
        let mut expected_rows = Vec::new();
        frozen_sparse_select_with(&nodes, &raw, &mut expected, &policy, |rows| {
            expected_rows = rows.to_vec();
            rows.sort_unstable();
            Ok(())
        })?;
        let mut actual = initial;
        let mut callback_count = 0;
        crate::engram::sparse_select_with(&nodes, &raw, &mut actual, &policy, |rows| {
            callback_count += 1;
            assert_eq!(&*rows, expected_rows.as_slice());
            rows.sort_unstable();
            Ok(())
        })?;
        assert_eq!(callback_count, 1);
        assert_eq!(
            actual, expected,
            "count={count}, layout={layout:?}, cutoff={per_population}"
        );
    }
    Ok(())
}

#[test]
fn rank_inhibition_preserves_policy_overflow_and_callback_error_order() -> Result<(), EngramErrorV1>
{
    let cue = cue();
    let union = build_candidate_union(
        &cue,
        &retrieval_policy(/*maximum_results*/ 1),
        vec![candidate(/*number*/ 1, FixedQ32::ONE.raw())],
    )
    .map_err(EngramErrorV1::Recall)?;
    let nodes = rank_nodes(/*count*/ 65, RankLayout::OnePopulation);
    let snapshot = EngramSnapshotV1::new(
        cue.snapshot_key.vector_digest,
        digest("rank-inhibition"),
        nodes,
        Vec::new(),
    )?;
    let mut policy = EngramDynamicsPolicyV1::product_default()?;
    policy.maximum_active_per_population = 65;
    policy.lateral_inhibition = FixedQ32::from_raw(i64::MAX);
    assert_eq!(
        crate::engram::settle_engram(&cue, &union, &snapshot, &policy),
        Err(EngramErrorV1::ActivePopulationLimitExceeded)
    );
    policy.maximum_active_per_population = 64;
    assert_eq!(
        crate::engram::settle_engram(&cue, &union, &snapshot, &policy),
        Err(EngramErrorV1::ScoreOutOfRange("lateral_inhibition"))
    );

    // Rank 2 fails in the bounded path; rank 64 fails in the preserved wide path.
    for (count, per_population, raw_inhibition) in [(3, 64, i64::MAX), (65, 65, i64::MAX / 64 + 1)]
    {
        policy.maximum_active_per_population = per_population;
        policy.lateral_inhibition = FixedQ32::from_raw(raw_inhibition);
        let nodes = &snapshot.nodes[..count];
        let raw = vec![FixedQ32::ONE; count];
        let before = vec![FixedQ32::from_raw(/*raw*/ 17); count];
        let mut expected = before.clone();
        let expected_result =
            frozen_sparse_select_with(nodes, &raw, &mut expected, &policy, |_| {
                panic!("arithmetic must reject before the original order callback")
            });
        let mut actual = before.clone();
        let result = crate::engram::sparse_select_with(nodes, &raw, &mut actual, &policy, |_| {
            panic!("arithmetic must reject before the current order callback")
        });
        assert_eq!(expected_result, Err(EngramErrorV1::Arithmetic));
        assert_eq!(result, expected_result);
        assert_eq!(expected, before);
        assert_eq!(actual, before);
    }

    policy = EngramDynamicsPolicyV1::product_default()?;
    policy.maximum_active_nodes = 0;
    let raw = vec![FixedQ32::ONE; snapshot.nodes.len()];
    let before = vec![FixedQ32::from_raw(/*raw*/ 17); raw.len()];
    let mut expected = before.clone();
    let mut expected_rows = Vec::new();
    let expected_error =
        frozen_sparse_select_with(&snapshot.nodes, &raw, &mut expected, &policy, |rows| {
            expected_rows = rows.to_vec();
            rows.reverse();
            Err(EngramErrorV1::NonCanonical("rank-order-callback"))
        });
    let mut actual = before.clone();
    let mut callback_count = 0;
    let actual_error =
        crate::engram::sparse_select_with(&snapshot.nodes, &raw, &mut actual, &policy, |rows| {
            callback_count += 1;
            assert_eq!(&*rows, expected_rows.as_slice());
            rows.reverse();
            Err(EngramErrorV1::NonCanonical("rank-order-callback"))
        });
    assert_eq!(callback_count, 1);
    assert_eq!(
        expected_error,
        Err(EngramErrorV1::NonCanonical("rank-order-callback"))
    );
    assert_eq!(actual_error, expected_error);
    assert_eq!(expected, before);
    assert_eq!(actual, before);
    Ok(())
}

// The following original functions are copied from the published 93f source.
// Only function names and the scalar callee name differ; no current adapter is used.
fn frozen_scalar_mul(value: FixedQ32, scalar: usize) -> Result<FixedQ32, EngramErrorV1> {
    let raw = i128::from(value.raw())
        .checked_mul(i128::try_from(scalar).map_err(|_| EngramErrorV1::Arithmetic)?)
        .ok_or(EngramErrorV1::Arithmetic)?;
    Ok(FixedQ32::from_raw(
        i64::try_from(raw).map_err(|_| EngramErrorV1::Arithmetic)?,
    ))
}

fn frozen_sparse_select_with(
    nodes: &[EngramNodeV1],
    raw: &[FixedQ32],
    activation: &mut [FixedQ32],
    policy: &EngramDynamicsPolicyV1,
    order: impl FnOnce(&mut [(std::cmp::Reverse<FixedQ32>, usize)]) -> Result<(), EngramErrorV1>,
) -> Result<(), EngramErrorV1> {
    use std::cmp::Reverse;

    let mut groups = EngramPopulationV1::ALL.map(|_| Vec::new());
    for (id, (node, value)) in nodes.iter().zip(raw).enumerate() {
        if *value > FixedQ32::ZERO {
            let population = usize::from(population_code(node.population));
            groups[population].push((Reverse(*value), id));
        }
    }
    let maximum = usize::try_from(policy.maximum_active_per_population).unwrap_or(usize::MAX);
    let mut ranked = Vec::new();
    for mut group in groups {
        // The node ordinal breaks ties exactly as StableId did. Partition
        // before sorting to keep work bounded by the population cutoff.
        if group.len() > maximum {
            group.select_nth_unstable(maximum);
            group.truncate(maximum);
        }
        group.sort_unstable();
        for (rank, (Reverse(value), id)) in group.into_iter().enumerate() {
            let inhibition = frozen_scalar_mul(policy.lateral_inhibition, rank)?;
            let inhibited = value
                .checked_sub(inhibition)
                .unwrap_or(FixedQ32::ZERO)
                .clamp(FixedQ32::ZERO, FixedQ32::ONE)
                .map_err(|_| EngramErrorV1::Arithmetic)?;
            ranked.push((Reverse(inhibited), id));
        }
    }
    order(&mut ranked)?;
    ranked.truncate(usize::try_from(policy.maximum_active_nodes).unwrap_or(usize::MAX));
    activation.fill(FixedQ32::ZERO);
    for (Reverse(value), id) in ranked {
        activation[id] = value;
    }
    Ok(())
}
