use super::admit_psd_raw;

use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::StableId;

use crate::resource_portfolio::ActionCovarianceEntryV1;
use crate::resource_portfolio::ActionRiskEntryV1;
use crate::resource_portfolio::ActionRiskPolicyV1;
use crate::resource_portfolio::ActionRiskProfileV1;
use crate::resource_portfolio::CovarianceMissingPolicyV1;
use crate::resource_portfolio::ResourceCostBasisV1;
use crate::resource_portfolio::ResourcePortfolioError;
use crate::resource_portfolio::canonical_action_risk_profile_digest;
use crate::resource_portfolio::validate_action_risk_profile_v1;

fn profile(matrix: &[&[i64]]) -> ActionRiskProfileV1 {
    let digest = Digest32::of_bytes(b"covariance-admission-test");
    let ids: Vec<_> = (0..matrix.len())
        .map(|index| StableId::new(format!("action:{index:02}")))
        .collect::<Result<_, _>>()
        .unwrap_or_else(|error| panic!("test ID: {error}"));
    let entries = ids
        .iter()
        .enumerate()
        .map(|(index, action_id)| ActionRiskEntryV1 {
            action_id: action_id.clone(),
            variance_q32: FixedQ32::from_raw(matrix[index][index]),
            support_digest: digest,
        })
        .collect();
    let mut covariance = Vec::new();
    for left in 0..ids.len() {
        for right in left + 1..ids.len() {
            covariance.push(ActionCovarianceEntryV1 {
                left_action_id: ids[left].clone(),
                right_action_id: ids[right].clone(),
                covariance_q32: FixedQ32::from_raw(matrix[left][right]),
                support_digest: digest,
            });
        }
    }
    let mut value = ActionRiskProfileV1 {
        profile_id: ids[0].clone(),
        objective_digest: digest,
        state_digest: digest,
        model_tuple_digest: digest,
        candidate_set_digest: digest,
        pricing_batch_digest: digest,
        baseline_id: ids[0].clone(),
        valid_until_unix_ms: 2,
        policy: ActionRiskPolicyV1 {
            risk_aversion_q32: FixedQ32::ZERO,
            downside_weight_q32: FixedQ32::ZERO,
            max_abs_covariance_q32: FixedQ32::from_raw(i64::MAX),
            missing_policy: CovarianceMissingPolicyV1::RejectMissing,
            cost_basis: ResourceCostBasisV1::IncrementalOnly,
        },
        entries,
        covariance,
        source_evidence_digest: digest,
        profile_digest: Digest32::ZERO,
    };
    value.profile_digest = canonical_action_risk_profile_digest(&value);
    value
}

#[test]
fn public_profile_rejects_impossible_pair_and_incomplete_matrix() {
    let quarter = 1_i64 << 30;
    let request = profile(&[&[quarter, 8_i64 << 32], &[8_i64 << 32, quarter]]);
    assert_eq!(
        validate_action_risk_profile_v1(&request, /*now_unix_ms*/ 1),
        Err(ResourcePortfolioError::InvalidCovariance(
            "action:00".to_string(),
            "action:01".to_string(),
        ))
    );
    let mut incomplete = profile(&[&[1, 0], &[0, 1]]);
    incomplete.covariance.clear();
    incomplete.profile_digest = canonical_action_risk_profile_digest(&incomplete);
    assert_eq!(
        validate_action_risk_profile_v1(&incomplete, /*now_unix_ms*/ 1),
        Err(ResourcePortfolioError::MissingCovariance(
            "action:00".to_string(),
            "action:01".to_string(),
        ))
    );
}

#[test]
fn pairwise_valid_indefinite_matrix_is_rejected_with_zero_risk_weight() {
    // Every 2x2 principal minor is positive, but determinant is -25.
    let request = profile(&[&[3, 2, 2], &[2, 3, -2], &[2, -2, 3]]);
    assert_eq!(
        validate_action_risk_profile_v1(&request, /*now_unix_ms*/ 1),
        Err(ResourcePortfolioError::NonPositiveSemidefiniteCovariance)
    );
}

#[test]
fn singular_and_zero_variance_profiles_are_admitted_exactly() {
    for matrix in [
        vec![vec![1, 1, 0], vec![1, 1, 0], vec![0, 0, 1]],
        vec![vec![0, 0, 0], vec![0, 4, -2], vec![0, -2, 1]],
        vec![vec![0, 0, 0], vec![0, 0, 0], vec![0, 0, 0]],
        vec![
            vec![2, 2, 0, 0],
            vec![2, 2, 0, 0],
            vec![0, 0, 3, 1],
            vec![0, 0, 1, 3],
        ],
    ] {
        let rows: Vec<_> = matrix.iter().map(Vec::as_slice).collect();
        assert_eq!(
            validate_action_risk_profile_v1(&profile(&rows), /*now_unix_ms*/ 1),
            Ok(())
        );
    }
}

#[test]
fn one_raw_unit_beyond_the_singular_boundary_is_rejected() {
    let scale = 1_i64 << 61;
    let valid = profile(&[&[scale, scale - 1], &[scale - 1, scale]]);
    assert_eq!(
        validate_action_risk_profile_v1(&valid, /*now_unix_ms*/ 1),
        Ok(())
    );
    let invalid = profile(&[&[scale, scale + 1], &[scale + 1, scale]]);
    assert!(matches!(
        validate_action_risk_profile_v1(&invalid, /*now_unix_ms*/ 1),
        Err(ResourcePortfolioError::InvalidCovariance(_, _))
    ));
}

#[test]
fn arithmetic_exhaustion_rejects_without_changing_the_input_profile() {
    let scale = 1_i64 << 60;
    let request = profile(&[
        &[scale, 1, 1],
        &[1, scale + 1, 1],
        &[1, 1, scale + 2],
    ]);
    let unchanged = request.clone();
    assert_eq!(
        validate_action_risk_profile_v1(&request, /*now_unix_ms*/ 1),
        Err(ResourcePortfolioError::Arithmetic)
    );
    assert_eq!(request, unchanged);
}

#[test]
fn all_small_symmetric_three_by_three_matrices_match_principal_minors() {
    // Independent criterion: all seven principal minors are nonnegative.
    // This checks 4^3 * 7^3 = 21,952 matrices, including singular pivots.
    for a in 0_i128..=3 {
        for b in 0_i128..=3 {
            for c in 0_i128..=3 {
                for d in -3_i128..=3 {
                    for e in -3_i128..=3 {
                        for f in -3_i128..=3 {
                            let expected = a * b >= d * d
                                && a * c >= e * e
                                && b * c >= f * f
                                && a * b * c + 2 * d * e * f
                                    - a * f * f - b * e * e - c * d * d >= 0;
                            let mut matrix = vec![vec![a, d, e], vec![d, b, f], vec![e, f, c]];
                            assert_eq!(admit_psd_raw(&mut matrix).is_ok(), expected);
                        }
                    }
                }
            }
        }
    }
}
