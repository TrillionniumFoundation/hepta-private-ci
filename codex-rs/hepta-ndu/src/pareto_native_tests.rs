use std::collections::BTreeMap;

use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::StableId;
use codex_utils_hia_native::NativeAbiError;
use pretty_assertions::assert_eq;

use super::frontier;
use super::frontier_with;
use crate::AxisDirection;
use crate::AxisValue;
use crate::CandidateUtility;
use crate::NduError;

fn rows(values: &[Vec<i64>]) -> Vec<CandidateUtility> {
    values
        .iter()
        .enumerate()
        .map(|(row, values)| CandidateUtility {
            candidate_id: StableId::new(format!("candidate-{row:03}")).expect("valid row identity"),
            utility: values
                .iter()
                .enumerate()
                .map(|(axis, value)| AxisValue {
                    axis: StableId::new(format!("axis-{axis:02}")).expect("valid axis identity"),
                    value: FixedQ32::from_raw(*value),
                })
                .collect(),
            risk: vec![],
            resource: vec![],
            uncertainty: vec![],
            support_digest: Digest32::of_bytes(&row.to_le_bytes()),
            scalar_score: None,
        })
        .collect()
}

#[test]
fn full_signed_range_and_tolerance_match_the_original_complete_rows() {
    let extremes = [i64::MIN, i64::MIN + 1, -1, 0, 1, i64::MAX - 1, i64::MAX];
    let axis = StableId::new("axis-00").expect("valid axis");
    for direction in [AxisDirection::Maximize, AxisDirection::Minimize] {
        let dimensions = vec![(axis.clone(), direction)];
        for tolerance in [0, 1, i64::MAX] {
            let tolerances = BTreeMap::from([(axis.clone(), FixedQ32::from_raw(tolerance))]);
            for left in extremes {
                for right in extremes {
                    let candidates = rows(&[vec![left], vec![right]]);
                    assert_eq!(
                        frontier(&candidates, &dimensions, &tolerances).expect("native frontier"),
                        crate::scoring::pareto_frontier(&candidates, &dimensions, &tolerances),
                    );
                }
            }
        }
    }
}

#[test]
fn tolerant_tradeoffs_and_maximum_shape_preserve_input_order_and_payloads() {
    for values in [
        vec![vec![0, 0, 0], vec![2, 1, 0], vec![0, 2, 1], vec![1, 0, 2]],
        (0..128)
            .map(|i| (0..8).map(|a| i64::from(i * (a + 1))).collect())
            .collect(),
    ] {
        let candidates = rows(&values);
        let dimensions: Vec<_> = candidates[0]
            .utility
            .iter()
            .enumerate()
            .map(|(i, value)| {
                (
                    value.axis.clone(),
                    if i % 2 == 0 {
                        AxisDirection::Maximize
                    } else {
                        AxisDirection::Minimize
                    },
                )
            })
            .collect();
        let tolerances = dimensions
            .iter()
            .map(|(axis, _)| (axis.clone(), FixedQ32::from_raw(1)))
            .collect();
        assert_eq!(
            frontier(&candidates, &dimensions, &tolerances).expect("native frontier"),
            crate::scoring::pareto_frontier(&candidates, &dimensions, &tolerances),
        );
    }
}

#[test]
fn empty_candidate_set_has_an_empty_native_frontier() {
    let axis = StableId::new("axis-00").expect("valid axis");
    assert_eq!(
        frontier(
            &[],
            &[(axis.clone(), AxisDirection::Maximize)],
            &BTreeMap::from([(axis, FixedQ32::ZERO)]),
        )
        .expect("empty native frontier"),
        Vec::<CandidateUtility>::new(),
    );
}

#[test]
fn native_boundary_failures_do_not_recompute_a_rust_frontier() {
    let candidates = rows(&[vec![1]]);
    let axis = candidates[0].utility[0].axis.clone();
    let dimensions = vec![(axis.clone(), AxisDirection::Maximize)];
    let tolerances = BTreeMap::from([(axis, FixedQ32::ZERO)]);
    let result = frontier_with(&candidates, &dimensions, &tolerances, |_, _, _| {
        Err(NativeAbiError::InvalidRequest)
    });
    assert!(matches!(result, Err(NduError::NativeBoundary(_))));
    for reply in [[2_u64, 1, 1], [1, 2, 1], [1, 1, 2], [1, 1, 0]] {
        let result = frontier_with(&candidates, &dimensions, &tolerances, |_, output, _| {
            for (chunk, value) in output.chunks_exact_mut(8).zip(reply) {
                chunk.copy_from_slice(&value.to_le_bytes());
            }
            Ok(24)
        });
        assert!(matches!(result, Err(NduError::NativeBoundary(_))));
    }
    let result = frontier_with(&candidates, &dimensions, &tolerances, |_, _, _| Ok(16));
    assert!(matches!(result, Err(NduError::NativeBoundary(_))));
}
