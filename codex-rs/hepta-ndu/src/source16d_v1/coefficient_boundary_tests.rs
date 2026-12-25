use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;

use crate::CovarianceConventionV1;
use crate::NduCovarianceProfileV1;
use crate::ZEstimateV1;
use crate::admit_covariance_profile;
use crate::source16d_v1 as source;

fn digest(label: &str) -> Digest32 {
    Digest32::of_bytes(label.as_bytes())
}

#[test]
fn source_whitened_projection_is_explicit_and_current_keeps_original_coordinates()
-> Result<(), Box<dyn std::error::Error>> {
    let covariance = admit_covariance_profile(NduCovarianceProfileV1 {
        units_digest: digest("source-profile-units"),
        driver_dimension: 2,
        utility_dimension: 1,
        convention: CovarianceConventionV1::Increment,
        minimum_increment_eigenvalue: 1e-8,
        maximum_condition: 1e6,
        maximum_absolute_sample: 1e6,
        maximum_absolute_z: 100.0,
        maximum_relative_residual: 1e-10,
    })?;
    let source_conversion = source::admit_z_conversion_profile(source::NduZConversionProfileV1 {
        units_digest: digest("source-profile-units"),
        driver_dimension: 2,
        utility_dimension: 1,
        source_coordinates: source::ZCoordinateConventionV1::WhitenedIncrement,
        whitening_lower: vec![vec![2.0, 0.0], vec![0.0, 2.0]],
        maximum_absolute_z: 100.0,
    })?;
    let current_conversion = crate::admit_z_conversion_profile(crate::NduZConversionProfileV1 {
        units_digest: digest("source-profile-units"),
        driver_dimension: 2,
        utility_dimension: 1,
        source_coordinates: crate::ZCoordinateConventionV1::WhitenedIncrement,
        whitening_lower: vec![vec![2.0, 0.0], vec![0.0, 2.0]],
        maximum_absolute_z: 100.0,
    })?;
    let current = crate::admit_ndu_coefficient_profile(
        crate::NduCoefficientProfileV1 {
            artifact_manifest_digest: digest("source-profile-artifact"),
            normalization_digest: digest("source-profile-normalization"),
            runtime_tuple_digest: digest("source-profile-runtime"),
            covariance_profile_digest: covariance.digest(),
            z_conversion_profile_digest: current_conversion.digest(),
            units_digest: digest("source-profile-units"),
            driver_dimension: 2,
            utility_dimension: 1,
            expires_unix_ms: 1_000,
        },
        &covariance,
        &current_conversion,
    );
    assert_eq!(
        current,
        Err(crate::NduCoefficientProfileError::ProfileMismatch)
    );
    let admitted = source::admit_ndu_coefficient_profile(
        source::NduCoefficientProfileV1 {
            artifact_manifest_digest: digest("source-profile-artifact"),
            normalization_digest: digest("source-profile-normalization"),
            runtime_tuple_digest: digest("source-profile-runtime"),
            covariance_profile_digest: covariance.digest(),
            z_conversion_profile_digest: source_conversion.digest(),
            units_digest: digest("source-profile-units"),
            driver_dimension: 2,
            utility_dimension: 1,
            expires_unix_ms: 1_000,
        },
        &covariance,
        &source_conversion,
    )?;
    let estimate = ZEstimateV1 {
        z: vec![vec![3.0, -1.0]],
        covariance_profile_digest: covariance.digest(),
        condition_estimate: 1.0,
        increment_eigenvalue_lower_estimate: 1.0,
        maximum_relative_residual: 0.0,
        evidence_digest: digest("source-profile-estimate"),
        authority: AuthorityPosture::DENY_ALL,
    };
    let projection = source::project_z_estimate_to_coefficient_q24(
        &estimate,
        &admitted,
        &source_conversion,
        500,
    )?;
    assert_eq!(projection.q24_raw, vec![vec![3 * (1 << 23), -(1 << 23)]]);
    assert_eq!(projection.authority, AuthorityPosture::DENY_ALL);
    source::validate_ndu_coefficient_projection_v1(&admitted, &projection)?;
    let mut mutated = projection;
    mutated.q24_raw[0][0] ^= 1;
    assert_eq!(
        source::validate_ndu_coefficient_projection_v1(&admitted, &mutated),
        Err(source::NduCoefficientProfileError::ProfileMismatch)
    );
    Ok(())
}
