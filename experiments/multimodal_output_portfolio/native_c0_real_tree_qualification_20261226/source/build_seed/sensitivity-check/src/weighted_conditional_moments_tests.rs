use super::*;
use crate::NduCoefficientProfileV1;
use crate::NduCovarianceProfileV1;
use crate::NduZConversionProfileV1;
use crate::ZCoordinateConventionV1;
use crate::admit_covariance_profile;
use crate::admit_ndu_coefficient_profile;
use crate::admit_z_conversion_profile;
use crate::estimate_conditional_moments;
use crate::project_z_estimate_to_coefficient_q24;
use crate::solve_backward_regression;
use pretty_assertions::assert_eq;

fn checked<T, E: std::fmt::Debug>(result: Result<T, E>) -> T {
    match result {
        Ok(value) => value,
        Err(error) => panic!("fixture failed: {error:?}"),
    }
}
fn profile(d: usize, u: usize, convention: CovarianceConventionV1) -> AdmittedCovarianceProfileV1 {
    checked(admit_covariance_profile(NduCovarianceProfileV1 {
        units_digest: Digest32::of_bytes(b"finite-law-units"),
        driver_dimension: d,
        utility_dimension: u,
        convention,
        minimum_increment_eigenvalue: 1e-12,
        maximum_condition: 1e6,
        maximum_absolute_sample: 1e12,
        maximum_absolute_z: 1e6,
        maximum_relative_residual: 1e-10,
    }))
}
fn atom(weight: f64, increment: Vec<f64>, utility: Vec<f64>) -> FiniteConditionalLawAtomV1 {
    FiniteConditionalLawAtomV1 {
        weight,
        sample: ConditionalMomentSampleV1 {
            conditioning_digest: Digest32::of_bytes(b"pre-boundary"),
            duration_micros: 1_000_000,
            increment,
            utility,
        },
    }
}
fn estimate(
    atoms: &[FiniteConditionalLawAtomV1],
    p: &AdmittedCovarianceProfileV1,
) -> (ConditionalMomentsV1, FiniteConditionalLawReceiptV1) {
    checked(estimate_finite_conditional_law_moments_v1(
        atoms,
        Digest32::of_bytes(b"source"),
        p,
    ))
}
fn close(actual: f64, expected: f64) {
    assert!(
        (actual - expected).abs() <= 2e-12 * expected.abs().max(1.0),
        "actual {actual}, expected {expected}"
    );
}
fn nonlinear() -> Vec<FiniteConditionalLawAtomV1> {
    vec![
        atom(/*weight*/ 1.0, vec![-1.0], vec![1.0]),
        atom(/*weight*/ 2.0, vec![0.0], vec![0.0]),
        atom(/*weight*/ 1.0, vec![2.0], vec![4.0]),
    ]
}

#[test]
fn weighted_non_linear_law_matches_independent_population_fractions() {
    let p = profile(
        /*d*/ 1,
        /*u*/ 1,
        CovarianceConventionV1::Increment,
    );
    let atoms = nonlinear();
    let before = atoms.clone();
    let (moments, receipt) = estimate(&atoms, &p);
    // Direct hand calculation: E x=1/4, E u=5/4, E x²=5/4, E ux=7/4.
    assert_eq!(moments.mean_increment, vec![0.25]);
    assert_eq!(moments.mean_utility, vec![1.25]);
    assert_eq!(moments.covariance, vec![vec![19.0 / 16.0]]);
    assert_eq!(moments.cross_moment, vec![vec![23.0 / 16.0]]);
    close(
        checked(solve_backward_regression(&moments, &p)).z[0][0],
        23.0 / 19.0,
    );
    let equal = checked(estimate_conditional_moments(
        &atoms.iter().map(|a| a.sample.clone()).collect::<Vec<_>>(),
        Digest32::of_bytes(b"equal-source"),
        &p,
    ));
    close(
        checked(solve_backward_regression(&equal, &p)).z[0][0],
        8.0 / 7.0,
    );
    assert_eq!(receipt.normalized_weights, vec![0.25, 0.5, 0.25]);
    assert_eq!(receipt.authority, AuthorityPosture::DENY_ALL);
    assert_eq!(moments.source_digest, receipt.law_digest);
    assert_eq!(atoms, before);
}

#[test]
fn asymmetric_two_point_unit_law_and_rate_keep_actual_probability() {
    for convention in [
        CovarianceConventionV1::Increment,
        CovarianceConventionV1::RatePerSecond,
    ] {
        let p = profile(/*d*/ 1, /*u*/ 1, convention);
        let root3 = 3.0_f64.sqrt();
        let mut atoms = vec![
            atom(/*weight*/ 0.75, vec![-0.5 / root3], vec![2.0]),
            atom(/*weight*/ 0.25, vec![0.5 * root3], vec![6.0]),
        ];
        for a in &mut atoms {
            a.sample.duration_micros = 250_000;
        }
        let (m, _) = estimate(&atoms, &p);
        close(m.mean_increment[0], 0.0);
        close(m.mean_utility[0], 3.0);
        close(
            m.covariance[0][0],
            match convention {
                CovarianceConventionV1::Increment => 0.25,
                CovarianceConventionV1::RatePerSecond => 1.0,
            },
        );
        close(m.cross_moment[0][0], root3 / 2.0);
        close(
            checked(solve_backward_regression(&m, &p)).z[0][0],
            2.0 * root3,
        );
    }
}

#[test]
fn correlated_multiple_utilities_reuse_regression_and_q24_projection() {
    let p = profile(
        /*d*/ 2,
        /*u*/ 2,
        CovarianceConventionV1::Increment,
    );
    let mut atoms = Vec::new();
    // Independent a in {-1,1}, P(a=1)=1/4; b in {-2,2}, P(b=2)=3/4.
    // x=a+b, y=b: covariance [[15/4,3],[3,3]].
    for (a, wa) in [(-1.0, 3.0), (1.0, 1.0)] {
        for (b, wb) in [(-2.0, 1.0), (2.0, 3.0)] {
            let (x, y) = (a + b, b);
            atoms.push(atom(
                wa * wb,
                vec![x + 1024.0, y - 2048.0],
                vec![2.0 * x - y + 5.0, -3.0 * x + 4.0 * y - 2.0],
            ));
        }
    }
    let (m, receipt) = estimate(&atoms, &p);
    // Scaling masses by 9 introduces non-dyadic ratios; use the existing
    // numerical tolerance for these independent exact population goldens.
    for (actual, expected) in [
        (m.mean_increment[0], 1024.5),
        (m.mean_increment[1], -2047.0),
        (m.mean_utility[0], 5.0),
        (m.mean_utility[1], 0.5),
        (m.covariance[0][0], 3.75),
        (m.covariance[0][1], 3.0),
        (m.covariance[1][0], 3.0),
        (m.covariance[1][1], 3.0),
        (m.cross_moment[0][0], 4.5),
        (m.cross_moment[0][1], 3.0),
        (m.cross_moment[1][0], 0.75),
        (m.cross_moment[1][1], 3.0),
    ] {
        close(actual, expected);
    }
    let z = checked(solve_backward_regression(&m, &p));
    for (row, expected) in z.z.iter().zip([[2.0, -1.0], [-3.0, 4.0]]) {
        for (value, want) in row.iter().zip(expected) {
            close(*value, want);
        }
    }
    let conversion = checked(admit_z_conversion_profile(NduZConversionProfileV1 {
        units_digest: p.specification.units_digest,
        driver_dimension: 2,
        utility_dimension: 2,
        source_coordinates: ZCoordinateConventionV1::OriginalIncrement,
        whitening_lower: Vec::new(),
        maximum_absolute_z: 16.0,
    }));
    let coefficient = checked(admit_ndu_coefficient_profile(
        NduCoefficientProfileV1 {
            artifact_manifest_digest: Digest32::of_bytes(b"numeric-fixture-not-production"),
            normalization_digest: Digest32::of_bytes(b"normalization"),
            runtime_tuple_digest: Digest32::of_bytes(b"runtime"),
            covariance_profile_digest: p.digest(),
            z_conversion_profile_digest: conversion.digest(),
            units_digest: p.specification.units_digest,
            driver_dimension: 2,
            utility_dimension: 2,
            expires_unix_ms: 1000,
        },
        &p,
        &conversion,
    ));
    let projected = checked(project_z_estimate_to_coefficient_q24(
        &z,
        &coefficient,
        &conversion,
        /*now_unix_ms*/ 10,
    ));
    assert_eq!(
        projected.q24_raw,
        vec![vec![2 << 24, -(1 << 24)], vec![-(3 << 24), 4 << 24]]
    );
    assert_eq!(projected.authority, AuthorityPosture::DENY_ALL);
    assert_eq!(z.authority, receipt.authority);
}

#[test]
fn zero_mass_is_validated_and_degeneracy_reaches_existing_solver_gate() {
    let p = profile(
        /*d*/ 1,
        /*u*/ 1,
        CovarianceConventionV1::Increment,
    );
    let mut atoms = vec![
        atom(/*weight*/ 0.0, vec![-4.0], vec![9.0]),
        atom(/*weight*/ 1.0, vec![2.0], vec![3.0]),
    ];
    let (m, receipt) = estimate(&atoms, &p);
    assert_eq!(m.mean_increment, vec![2.0]);
    assert_eq!(m.covariance, vec![vec![0.0]]);
    assert_eq!(receipt.positive_support_count, 1);
    assert_eq!(
        solve_backward_regression(&m, &p),
        Err(CovarianceError::NotPositiveDefinite)
    );
    atoms[0].weight = -0.0;
    let (negative_zero, negative_receipt) = estimate(&atoms, &p);
    assert_eq!(negative_zero.covariance, m.covariance);
    assert_ne!(negative_receipt.law_digest, receipt.law_digest);
    atoms[0].sample.utility[0] = f64::NAN;
    assert_eq!(
        estimate_finite_conditional_law_moments_v1(&atoms, Digest32::of_bytes(b"s"), &p),
        Err(FiniteConditionalLawErrorV1::Covariance(
            CovarianceError::NonFinite
        ))
    );
}

#[test]
fn mass_scaling_avoids_overflow_and_rejects_positive_mass_loss() {
    let p = profile(
        /*d*/ 1,
        /*u*/ 1,
        CovarianceConventionV1::Increment,
    );
    let atoms = nonlinear();
    let (m, receipt) = estimate(&atoms, &p);
    let scaled: Vec<_> = atoms
        .iter()
        .cloned()
        .map(|mut a| {
            a.weight *= 2.0_f64.powi(/*n*/ 900);
            a
        })
        .collect();
    let (other, other_receipt) = estimate(&scaled, &p);
    assert_eq!(other.covariance, m.covariance);
    assert_eq!(other.cross_moment, m.cross_moment);
    assert_ne!(receipt.law_digest, other_receipt.law_digest);
    let maximum = vec![
        atom(f64::MAX, vec![-1.0], vec![1.0]),
        atom(f64::MAX, vec![1.0], vec![3.0]),
    ];
    assert_eq!(estimate(&maximum, &p).0.covariance, vec![vec![1.0]]);
    let scaling_loss = vec![
        atom(f64::from_bits(1), vec![0.0], vec![0.0]),
        atom(f64::MAX, vec![1.0], vec![1.0]),
    ];
    assert_eq!(
        estimate_finite_conditional_law_moments_v1(&scaling_loss, Digest32::of_bytes(b"s"), &p),
        Err(FiniteConditionalLawErrorV1::PositiveMassUnderflow)
    );
    let normalization_loss = vec![
        atom(f64::from_bits(1), vec![0.0], vec![0.0]),
        atom(/*weight*/ 1.0, vec![1.0], vec![1.0]),
        atom(/*weight*/ 1.0, vec![2.0], vec![2.0]),
    ];
    assert_eq!(
        estimate_finite_conditional_law_moments_v1(
            &normalization_loss,
            Digest32::of_bytes(b"s"),
            &p
        ),
        Err(FiniteConditionalLawErrorV1::PositiveMassUnderflow)
    );
}

#[test]
fn invalid_weights_and_source_domains_fail_without_clipping() {
    use FiniteConditionalLawErrorV1 as E;
    let p = profile(
        /*d*/ 1,
        /*u*/ 1,
        CovarianceConventionV1::Increment,
    );
    let source = Digest32::of_bytes(b"source");
    for weight in [-1.0, f64::NAN, f64::INFINITY, f64::NEG_INFINITY] {
        let mut a = nonlinear();
        a[0].weight = weight;
        assert_eq!(
            estimate_finite_conditional_law_moments_v1(&a, source, &p),
            Err(E::InvalidWeight)
        );
    }
    let mut zero = nonlinear();
    for a in &mut zero {
        a.weight = 0.0;
    }
    assert_eq!(
        estimate_finite_conditional_law_moments_v1(&zero, source, &p),
        Err(E::ZeroMass)
    );
    for count in [0, 1, 513] {
        let a = vec![nonlinear()[0].clone(); count];
        assert_eq!(
            estimate_finite_conditional_law_moments_v1(&a, source, &p),
            Err(E::Covariance(CovarianceError::SampleCount))
        );
    }
    for case in 0..5 {
        let mut a = nonlinear();
        let want = match case {
            0 => {
                a[1].sample.conditioning_digest = Digest32::of_bytes(b"another-history");
                CovarianceError::ConditioningMismatch
            }
            1 => {
                a[1].sample.duration_micros = 250_000;
                CovarianceError::Duration
            }
            2 => {
                a[1].sample.increment.clear();
                CovarianceError::Dimension
            }
            3 => {
                a[1].sample.utility[0] = f64::INFINITY;
                CovarianceError::NonFinite
            }
            _ => {
                a[1].sample.utility[0] = 1e13;
                CovarianceError::SampleBound
            }
        };
        assert_eq!(
            estimate_finite_conditional_law_moments_v1(&a, source, &p),
            Err(E::Covariance(want))
        );
    }
    assert_eq!(
        estimate_finite_conditional_law_moments_v1(&nonlinear(), Digest32::ZERO, &p),
        Err(E::Covariance(CovarianceError::MissingDigest))
    );
}

#[test]
fn raw_law_and_source_identity_are_bound_even_when_moments_agree() {
    let p = profile(
        /*d*/ 1,
        /*u*/ 1,
        CovarianceConventionV1::Increment,
    );
    let atoms = nonlinear();
    let (m, r) = estimate(&atoms, &p);
    let (same, repeat) = estimate(&atoms, &p);
    assert_eq!((same, repeat), (m.clone(), r.clone()));
    let (changed, r2) = checked(estimate_finite_conditional_law_moments_v1(
        &atoms,
        Digest32::of_bytes(b"other-source"),
        &p,
    ));
    assert_eq!(changed.covariance, m.covariance);
    assert_ne!(r2.law_digest, r.law_digest);
    assert_ne!(
        checked(solve_backward_regression(&changed, &p)).evidence_digest,
        checked(solve_backward_regression(&m, &p)).evidence_digest
    );
    let mut reversed = atoms;
    reversed.reverse();
    let (mr, rr) = estimate(&reversed, &p);
    assert_eq!(mr.covariance, m.covariance);
    assert_ne!(rr.law_digest, r.law_digest);
}

#[test]
fn support_cap_is_not_iid_count_and_translation_is_centered() {
    let p = profile(
        /*d*/ 1,
        /*u*/ 1,
        CovarianceConventionV1::Increment,
    );
    let mut atoms = Vec::new();
    for i in 0..512 {
        let x = if i % 2 == 0 { -1.0 } else { 1.0 };
        atoms.push(atom(
            /*weight*/ 1.0,
            vec![x + 2.0_f64.powi(/*n*/ 30)],
            vec![3.0 * x - 2.0_f64.powi(/*n*/ 30)],
        ));
    }
    let (m, r) = estimate(&atoms, &p);
    assert_eq!(
        (m.sample_count, r.support_count, r.positive_support_count),
        (512, 512, 512)
    );
    assert_eq!(m.covariance, vec![vec![1.0]]);
    assert_eq!(m.cross_moment, vec![vec![3.0]]);
    close(checked(solve_backward_regression(&m, &p)).z[0][0], 3.0);
}
