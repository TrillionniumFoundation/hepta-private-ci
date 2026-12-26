use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::StableId;
use codex_utils_hia_native::NativeAbiError;
use pretty_assertions::assert_eq;

use super::score_frontier;
use super::score_frontier_with;
use crate::AxisDirection;
use crate::AxisValue;
use crate::CandidateUtility;
use crate::NduError;
use crate::RequiredOrganSet;
use crate::ScalarizationProfile;
use crate::UtilityProfile;

fn profile(directions: &[AxisDirection]) -> UtilityProfile {
    UtilityProfile {
        profile_id: StableId::new("scalarization-test").expect("valid identity"),
        axis_registry_digest: Digest32::of_bytes(b"axis-registry"),
        normalization_manifest_digest: Digest32::of_bytes(b"normalization"),
        dimensions: directions
            .iter()
            .enumerate()
            .map(|(axis, direction)| {
                (
                    StableId::new(format!("axis-{axis:02}")).expect("valid axis"),
                    *direction,
                )
            })
            .collect(),
        risk_ceilings: vec![],
        resource_ceilings: vec![],
        required_organs: RequiredOrganSet { organ_ids: vec![] },
    }
}

fn weights(profile: &UtilityProfile, values: &[i64]) -> ScalarizationProfile {
    ScalarizationProfile {
        profile_id: StableId::new("weights-test").expect("valid identity"),
        weights: profile
            .dimensions
            .iter()
            .zip(values)
            .map(|((axis, _), value)| AxisValue {
                axis: axis.clone(),
                value: FixedQ32::from_raw(*value),
            })
            .collect(),
    }
}

fn candidates(values: &[Vec<Option<i64>>]) -> Vec<CandidateUtility> {
    values
        .iter()
        .enumerate()
        .map(|(index, values)| CandidateUtility {
            candidate_id: StableId::new(format!("candidate-{index:03}")).expect("valid identity"),
            utility: values
                .iter()
                .enumerate()
                .filter_map(|(axis, value)| {
                    value.map(|value| AxisValue {
                        axis: StableId::new(format!("axis-{axis:02}")).expect("valid axis"),
                        value: FixedQ32::from_raw(value),
                    })
                })
                .collect(),
            risk: vec![],
            resource: vec![],
            uncertainty: vec![],
            support_digest: Digest32::of_bytes(&index.to_le_bytes()),
            scalar_score: Some(FixedQ32::from_raw(100 + index as i64)),
        })
        .collect()
}

#[test]
fn scalarization_full_signed_values_rounding_and_ties_match_original_complete_rows() {
    let extremes = [i64::MIN, i64::MIN + 1, -5, -3, -1, 0, 1, 3, 5, i64::MAX];
    let one = FixedQ32::ONE.raw();
    for directions in [
        [AxisDirection::Maximize, AxisDirection::Maximize],
        [AxisDirection::Maximize, AxisDirection::Minimize],
        [AxisDirection::Minimize, AxisDirection::Maximize],
    ] {
        let profile = profile(&directions);
        for first in [0, 1, one / 2, one - 1, one] {
            let scalarization = weights(&profile, &[first, one - first]);
            for left in extremes {
                for right in extremes {
                    let mut native =
                        candidates(&[vec![Some(left), Some(right)], vec![Some(right), Some(left)]]);
                    let mut original = native.clone();
                    let expected = crate::scoring::score_frontier(
                        &mut original,
                        &profile,
                        scalarization.clone(),
                    );
                    let actual = score_frontier(&mut native, &profile, scalarization.clone());
                    assert_eq!((actual, native), (expected, original));
                }
            }
        }
    }
}

#[test]
fn scalarization_preserves_error_precedence_and_only_commits_completed_candidates() {
    let profile = profile(&[AxisDirection::Minimize]);
    let one = FixedQ32::ONE.raw();
    for values in [
        vec![],
        vec![vec![Some(i64::MIN)], vec![None]],
        vec![vec![Some(7)], vec![Some(i64::MIN)], vec![None]],
        vec![vec![Some(7)], vec![None], vec![Some(i64::MAX)]],
    ] {
        for weight in [i64::MIN, -1, 0, one, one + 1] {
            let scalarization = weights(&profile, &[weight]);
            let mut native = candidates(&values);
            let mut original = native.clone();
            let expected =
                crate::scoring::score_frontier(&mut original, &profile, scalarization.clone());
            let actual = score_frontier(&mut native, &profile, scalarization);
            assert_eq!((actual, native), (expected, original));
        }
    }
}

#[test]
fn normalization_and_weight_lookup_keep_original_typed_errors() {
    let profile = profile(&[AxisDirection::Maximize, AxisDirection::Minimize]);
    let valid = weights(&profile, &[FixedQ32::ONE.raw(), 0]);
    let mut duplicate = valid.clone();
    duplicate.weights[1] = duplicate.weights[0].clone();
    let mut absent = valid;
    absent.weights.pop();
    for scalarization in [duplicate, absent] {
        let mut native = candidates(&[vec![Some(1), Some(2)]]);
        let mut original = native.clone();
        let expected =
            crate::scoring::score_frontier(&mut original, &profile, scalarization.clone());
        let actual = score_frontier_with(&mut native, &profile, scalarization, |_, _, _| {
            panic!("normalization errors must precede native invocation")
        });
        assert_eq!((actual, native), (expected, original));
    }
    for first in [-1, FixedQ32::ONE.raw()] {
        let mut scalarization = weights(&profile, &[first, 0]);
        scalarization.weights[1].axis = StableId::new("unknown-axis").expect("valid identity");
        let mut native = candidates(&[vec![Some(i64::MIN), None]]);
        let mut original = native.clone();
        let expected =
            crate::scoring::score_frontier(&mut original, &profile, scalarization.clone());
        let actual = score_frontier(&mut native, &profile, scalarization);
        assert_eq!((actual, native), (expected, original));
    }
}

#[test]
fn scalarization_boundary_errors_leave_every_original_score_and_payload_unchanged() {
    let profile = profile(&[AxisDirection::Maximize]);
    let scalarization = weights(&profile, &[FixedQ32::ONE.raw()]);
    let initial = candidates(&[vec![Some(10)], vec![Some(20)], vec![Some(30)]]);
    let reply = [1_u64, 3, 1, 0, 3, 3, 1, 3, 1, 10, 20, 30];
    for (field, value) in [
        (0, 2),
        (1, 4),
        (2, 2),
        (3, 99),
        (4, 4),
        (5, 0),
        (6, 0),
        (7, 1),
        (8, 2),
    ] {
        let mut changed = reply;
        changed[field] = value;
        let mut native = initial.clone();
        let result = score_frontier_with(
            &mut native,
            &profile,
            scalarization.clone(),
            |_, output, _| {
                for (chunk, value) in output.chunks_exact_mut(8).zip(changed) {
                    chunk.copy_from_slice(&value.to_le_bytes());
                }
                Ok(output.len() as u32)
            },
        );
        assert!(matches!(result, Err(NduError::NativeBoundary(_))));
        assert_eq!(native, initial);
    }
    for response in [Err(NativeAbiError::InvalidRequest), Ok(8)] {
        let mut native = initial.clone();
        let result =
            score_frontier_with(&mut native, &profile, scalarization.clone(), |_, _, _| {
                response
            });
        assert!(matches!(result, Err(NduError::NativeBoundary(_))));
        assert_eq!(native, initial);
    }
    for reply in [
        [1_u64, 3, 1, 5, 1, 1, 0, 0, 0, 10, 1, 0],
        [1, 3, 1, 5, 1, 2, 0, 0, 0, 10, 0, 0],
        [1, 3, 1, 4, 1, 1, 0, 0, 0, 10, 0, 0],
    ] {
        let mut native = initial.clone();
        let result = score_frontier_with(
            &mut native,
            &profile,
            scalarization.clone(),
            |_, output, _| {
                for (chunk, value) in output.chunks_exact_mut(8).zip(reply) {
                    chunk.copy_from_slice(&value.to_le_bytes());
                }
                Ok(output.len() as u32)
            },
        );
        assert!(matches!(result, Err(NduError::NativeBoundary(_))));
        assert_eq!(native, initial);
    }
}
