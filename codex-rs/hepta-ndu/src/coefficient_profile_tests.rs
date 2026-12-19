use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use pretty_assertions::assert_eq;

use super::NduCoefficientProfileError;
use super::NduCoefficientProfileV1;
use super::admit_ndu_coefficient_profile;
use super::project_z_estimate_to_coefficient_q24;
use crate::ConditionalMomentSampleV1;
use crate::CovarianceConventionV1;
use crate::NduCovarianceProfileV1;
use crate::NduZConversionProfileV1;
use crate::ZCoordinateConventionV1;
use crate::ZEstimateV1;
use crate::admit_covariance_profile;
use crate::admit_z_conversion_profile;
use crate::convert_z_to_original_q24;
use crate::estimate_conditional_moments;
use crate::solve_backward_regression;

fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

fn covariance() -> crate::AdmittedCovarianceProfileV1 {
    admit_covariance_profile(NduCovarianceProfileV1 {
        units_digest: digest("driver-units"),
        driver_dimension: 2,
        utility_dimension: 1,
        convention: CovarianceConventionV1::Increment,
        minimum_increment_eigenvalue: 1e-8,
        maximum_condition: 1e6,
        maximum_absolute_sample: 1e6,
        maximum_absolute_z: 100.0,
        maximum_relative_residual: 1e-10,
    })
    .expect("covariance")
}

fn conversion() -> crate::AdmittedZConversionProfileV1 {
    admit_z_conversion_profile(NduZConversionProfileV1 {
        units_digest: digest("driver-units"),
        driver_dimension: 2,
        utility_dimension: 1,
        source_coordinates: ZCoordinateConventionV1::OriginalIncrement,
        whitening_lower: Vec::new(),
        maximum_absolute_z: 100.0,
    })
    .expect("conversion")
}

fn specification(
    covariance: &crate::AdmittedCovarianceProfileV1,
    conversion: &crate::AdmittedZConversionProfileV1,
) -> NduCoefficientProfileV1 {
    NduCoefficientProfileV1 {
        artifact_manifest_digest: digest("artifact-manifest"),
        normalization_digest: digest("normalization"),
        runtime_tuple_digest: digest("runtime"),
        covariance_profile_digest: covariance.digest(),
        z_conversion_profile_digest: conversion.digest(),
        units_digest: digest("driver-units"),
        driver_dimension: 2,
        utility_dimension: 1,
        expires_unix_ms: 10_000,
    }
}

#[test]
fn coefficient_profile_binds_covariance_conversion_units_and_dimensions() {
    let covariance = covariance();
    let conversion = conversion();
    let admitted = admit_ndu_coefficient_profile(
        specification(&covariance, &conversion),
        &covariance,
        &conversion,
    )
    .expect("profile");

    assert_eq!(admitted.covariance_profile_digest(), covariance.digest());
    assert_eq!(admitted.z_conversion_profile_digest(), conversion.digest());
    assert_eq!(admitted.units_digest(), digest("driver-units"));

    let mut wrong = specification(&covariance, &conversion);
    wrong.z_conversion_profile_digest = digest("wrong-conversion");
    assert_eq!(
        admit_ndu_coefficient_profile(wrong, &covariance, &conversion).expect_err("profile drift"),
        NduCoefficientProfileError::ProfileMismatch
    );
}

#[test]
fn q24_projection_requires_exact_covariance_provenance() {
    let covariance = covariance();
    let conversion = conversion();
    let admitted = admit_ndu_coefficient_profile(
        specification(&covariance, &conversion),
        &covariance,
        &conversion,
    )
    .expect("profile");
    let estimate = ZEstimateV1 {
        z: vec![vec![3.0, -1.0]],
        covariance_profile_digest: covariance.digest(),
        condition_estimate: 1.0,
        increment_eigenvalue_lower_estimate: 1.0,
        maximum_relative_residual: 0.0,
        evidence_digest: digest("z-estimate"),
        authority: AuthorityPosture::DENY_ALL,
    };
    let projected = project_z_estimate_to_coefficient_q24(&estimate, &admitted, &conversion, 5_000)
        .expect("projection");

    assert_eq!(projected.q24_raw, vec![vec![3 * (1 << 24), -(1 << 24)]]);
    assert_eq!(projected.coefficient_profile_digest, admitted.digest());
    assert!(!projected.output_digest.is_zero());
    assert!(!projected.authority.grants_any());

    let wrong = ZEstimateV1 {
        covariance_profile_digest: digest("other-covariance"),
        ..estimate
    };
    assert_eq!(
        project_z_estimate_to_coefficient_q24(&wrong, &admitted, &conversion, 5_000)
            .expect_err("wrong covariance"),
        NduCoefficientProfileError::ProfileMismatch
    );
}

#[test]
fn expired_coefficient_profile_rejects_projection() {
    let covariance = covariance();
    let conversion = conversion();
    let mut spec = specification(&covariance, &conversion);
    spec.expires_unix_ms = 5_000;
    let admitted = admit_ndu_coefficient_profile(spec, &covariance, &conversion).expect("profile");
    let estimate = ZEstimateV1 {
        z: vec![vec![0.0, 0.0]],
        covariance_profile_digest: covariance.digest(),
        condition_estimate: 1.0,
        increment_eigenvalue_lower_estimate: 1.0,
        maximum_relative_residual: 0.0,
        evidence_digest: digest("z-estimate"),
        authority: AuthorityPosture::DENY_ALL,
    };
    assert_eq!(
        project_z_estimate_to_coefficient_q24(&estimate, &admitted, &conversion, 5_000)
            .expect_err("expiry"),
        NduCoefficientProfileError::Expiry
    );
}

fn solved_original_estimate(
    convention: CovarianceConventionV1,
) -> (crate::AdmittedCovarianceProfileV1, ZEstimateV1) {
    let mut spec = covariance().specification;
    spec.convention = convention;
    let covariance = admit_covariance_profile(spec).expect("covariance convention");
    let mut samples = Vec::new();
    for a in [-1.0, 1.0] {
        for b in [-1.0, 1.0] {
            for c in [-1.0, 1.0] {
                let x = a + b;
                let y = a + c;
                samples.push(ConditionalMomentSampleV1 {
                    conditioning_digest: digest("pre-boundary-stratum"),
                    duration_micros: 250_000,
                    increment: vec![x + 10.0, y + 20.0],
                    utility: vec![3.0 * x - y + 7.0],
                });
            }
        }
    }
    let moments = estimate_conditional_moments(&samples, digest("training-fold"), &covariance)
        .expect("conditional moments");
    let estimate = solve_backward_regression(&moments, &covariance).expect("regression");
    (covariance, estimate)
}

#[test]
fn solved_regression_projects_original_coordinates_for_increment_and_rate_profiles() {
    for convention in [
        CovarianceConventionV1::Increment,
        CovarianceConventionV1::RatePerSecond,
    ] {
        let (covariance, estimate) = solved_original_estimate(convention);
        let conversion = conversion();
        let admitted = admit_ndu_coefficient_profile(
            specification(&covariance, &conversion),
            &covariance,
            &conversion,
        )
        .expect("profile");
        let projected =
            project_z_estimate_to_coefficient_q24(&estimate, &admitted, &conversion, 5_000)
                .expect("original-coordinate projection");

        assert_eq!(projected.q24_raw, vec![vec![3 * (1 << 24), -(1 << 24)]]);
        assert_eq!(projected.source_evidence_digest, estimate.evidence_digest);
        assert_eq!(projected.authority, AuthorityPosture::DENY_ALL);
    }
}

#[test]
fn solved_regression_rejects_whitened_profile_without_disabling_whitened_conversion() {
    let (covariance, estimate) = solved_original_estimate(CovarianceConventionV1::Increment);
    let whitened = admit_z_conversion_profile(NduZConversionProfileV1 {
        units_digest: digest("driver-units"),
        driver_dimension: 2,
        utility_dimension: 1,
        source_coordinates: ZCoordinateConventionV1::WhitenedIncrement,
        whitening_lower: vec![vec![2.0, 0.0], vec![1.0, 3.0]],
        maximum_absolute_z: 100.0,
    })
    .expect("whitened conversion");
    let admitted = admit_ndu_coefficient_profile(
        specification(&covariance, &whitened),
        &covariance,
        &whitened,
    )
    .expect("generic coefficient profile");

    assert_eq!(
        project_z_estimate_to_coefficient_q24(&estimate, &admitted, &whitened, 5_000),
        Err(NduCoefficientProfileError::ProfileMismatch)
    );

    let converted =
        convert_z_to_original_q24(&[vec![5.0, -3.0]], digest("whitened-head"), &whitened)
            .expect("independently whitened coefficients");
    assert_eq!(converted.q24_raw(), &[vec![3 * (1 << 24), -(1 << 24)]]);
    assert_eq!(converted.authority(), AuthorityPosture::DENY_ALL);
}
