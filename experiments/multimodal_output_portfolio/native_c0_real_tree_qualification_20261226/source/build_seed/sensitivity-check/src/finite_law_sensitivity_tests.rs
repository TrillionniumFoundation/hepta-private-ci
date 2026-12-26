use super::*;
use crate::ConditionalMomentSampleV1;
use crate::NduCovarianceProfileV1;
use crate::admit_covariance_profile;
use crate::solve_backward_regression;

// Fixed before execution. Expected fractions come from the independent exact
// polynomial verification, not from this Rust implementation.
const TOL: f64 = 2e-12;
fn checked<T: std::fmt::Debug, E: std::fmt::Debug>(result: Result<T, E>) -> T {
    eprintln!("COMPLETE_RETURN {result:?}");
    match result {
        Ok(value) => value,
        Err(error) => panic!("sensitivity fixture: {error:?}"),
    }
}
fn rejected<T: std::fmt::Debug>(
    result: Result<T, FiniteLawSensitivityErrorV1>,
    expected: FiniteLawSensitivityErrorV1,
) {
    eprintln!("COMPLETE_RETURN {result:?}");
    assert_eq!(result.err(), Some(expected));
}
fn close(actual: f64, expected: f64) {
    eprintln!("EXACT_EXPECTATION actual={actual:?} expected={expected:?}");
    assert!(
        (actual - expected).abs() <= TOL,
        "{actual:?} != {expected:?}"
    );
}
fn matrix_close(actual: &[Vec<f64>], expected: &[Vec<f64>]) {
    assert_eq!(actual.len(), expected.len());
    for (a, b) in actual.iter().zip(expected) {
        assert_eq!(a.len(), b.len());
        for (x, y) in a.iter().zip(b) {
            close(*x, *y);
        }
    }
}
fn profile(d: usize, u: usize, convention: CovarianceConventionV1) -> AdmittedCovarianceProfileV1 {
    checked(admit_covariance_profile(NduCovarianceProfileV1 {
        units_digest: Digest32::of_bytes(b"finite-law-sensitivity-fixed-units"),
        driver_dimension: d,
        utility_dimension: u,
        convention,
        minimum_increment_eigenvalue: 1e-12,
        maximum_condition: 1e6,
        maximum_absolute_sample: 1e6,
        maximum_absolute_z: 1e6,
        maximum_relative_residual: 1e-10,
    }))
}
fn bounds() -> FiniteLawSensitivityBoundsV1 {
    FiniteLawSensitivityBoundsV1 {
        maximum_absolute_direction: 1e12,
        maximum_absolute_output: 1e12,
    }
}
fn atom(weight: f64, x: Vec<f64>, y: Vec<f64>) -> FiniteConditionalLawAtomV1 {
    FiniteConditionalLawAtomV1 {
        weight,
        sample: ConditionalMomentSampleV1 {
            conditioning_digest: Digest32::of_bytes(b"fixed-pre-boundary-finite-law"),
            duration_micros: 500_000,
            increment: x,
            utility: y,
        },
    }
}
fn scalar() -> (
    Vec<FiniteConditionalLawAtomV1>,
    Vec<FiniteLawAtomDirectionV1>,
) {
    (
        vec![
            atom(1.0, vec![-1.0], vec![7.0 / 8.0]),
            atom(2.0, vec![0.0], vec![-3.0 / 8.0]),
            atom(1.0, vec![2.0], vec![27.0 / 8.0]),
        ],
        vec![
            FiniteLawAtomDirectionV1 {
                raw_weight: 1.0,
                increment: vec![1.0],
                utility: vec![-9.0 / 8.0],
            },
            FiniteLawAtomDirectionV1 {
                raw_weight: -1.0,
                increment: vec![0.5],
                utility: vec![-15.0 / 8.0],
            },
            FiniteLawAtomDirectionV1 {
                raw_weight: 2.0,
                increment: vec![-1.0],
                utility: vec![-5.0 / 4.0],
            },
        ],
    )
}
fn linearize(
    atoms: &[FiniteConditionalLawAtomV1],
    p: &AdmittedCovarianceProfileV1,
) -> FiniteLawLinearizationV1 {
    checked(linearize_finite_conditional_law_v1(
        atoms,
        Digest32::of_bytes(b"frozen-exact-polynomial-example"),
        p,
        bounds(),
    ))
}
fn zeros(atoms: &[FiniteConditionalLawAtomV1]) -> Vec<FiniteLawAtomDirectionV1> {
    atoms
        .iter()
        .map(|a| FiniteLawAtomDirectionV1 {
            raw_weight: 0.0,
            increment: vec![0.0; a.sample.increment.len()],
            utility: vec![0.0; a.sample.utility.len()],
        })
        .collect()
}
fn inner(a: &[Vec<f64>], b: &[Vec<f64>]) -> f64 {
    a.iter()
        .zip(b)
        .flat_map(|(a, b)| a.iter().zip(b).map(|(x, y)| x * y))
        .sum()
}
fn pair_atoms(bars: &FiniteLawVjpV1, dirs: &[FiniteLawAtomDirectionV1], dh: f64) -> f64 {
    let mut out = bars.duration_seconds * dh;
    for (a, b) in bars.atoms.iter().zip(dirs) {
        out += a.raw_weight * b.raw_weight;
        out += a
            .increment
            .iter()
            .zip(&b.increment)
            .map(|(x, y)| x * y)
            .sum::<f64>();
        out += a
            .utility
            .iter()
            .zip(&b.utility)
            .map(|(x, y)| x * y)
            .sum::<f64>();
    }
    out
}
#[test]
fn nonuniform_scalar_jvp_matches_independent_fraction_oracle() {
    let (atoms, dirs) = scalar();
    let tape = linearize(&atoms, &profile(1, 1, CovarianceConventionV1::Increment));
    let result = checked(tape.jvp(&dirs, 0.25));
    close(tape.moments().mean_increment[0], 1.0 / 4.0);
    close(tape.moments().mean_utility[0], 7.0 / 8.0);
    close(tape.moments().covariance[0][0], 19.0 / 16.0);
    close(tape.moments().cross_moment[0][0], 5.0 / 4.0);
    close(tape.estimate().z[0][0], 20.0 / 19.0);
    close(result.moments.mean_increment[0], 7.0 / 8.0);
    close(result.moments.mean_utility[0], 1.0 / 32.0);
    close(result.moments.covariance[0][0], -5.0 / 16.0);
    close(result.moments.cross_moment[0][0], 75.0 / 128.0);
    close(result.z[0][0], 2225.0 / 2888.0);
}
#[test]
fn four_direction_channels_and_common_fee_are_distinct() {
    let (atoms, full) = scalar();
    let p = profile(1, 1, CovarianceConventionV1::Increment);
    let tape = linearize(&atoms, &p);
    let continuation = [-1.0, -2.0, -1.0];
    let negative_fee = [-1.0 / 8.0, 1.0 / 8.0, -1.0 / 4.0];
    let expected = [125.0 / 1444.0, 235.0 / 361.0, 2.0 / 19.0, -11.0 / 152.0];
    let mut sum = 0.0;
    for channel in 0..4 {
        let mut dirs = zeros(&atoms);
        for i in 0..dirs.len() {
            match channel {
                0 => dirs[i].raw_weight = full[i].raw_weight,
                1 => dirs[i].increment = full[i].increment.clone(),
                2 => dirs[i].utility[0] = continuation[i],
                3 => dirs[i].utility[0] = negative_fee[i],
                _ => unreachable!(),
            }
        }
        let result = checked(tape.jvp(&dirs, 0.0));
        close(result.z[0][0], expected[channel]);
        assert!(result.z[0][0].abs() > 1e-3);
        sum += result.z[0][0];
    }
    close(sum, 2225.0 / 2888.0);
    let mut shifted = atoms.clone();
    let mut shifted_direction = full.clone();
    for i in 0..shifted.len() {
        shifted[i].sample.utility[0] -= 2.0 / 7.0;
        shifted_direction[i].utility[0] -= 3.0 / 11.0;
    }
    let changed = linearize(&shifted, &p);
    let result = checked(changed.jvp(&shifted_direction, 0.0));
    close(result.z[0][0], 2225.0 / 2888.0);
    close(changed.moments().mean_utility[0], 7.0 / 8.0 - 2.0 / 7.0);
    close(result.moments.mean_utility[0], 1.0 / 32.0 - 3.0 / 11.0);
}
#[test]
fn reverse_includes_moment_seeds_and_explicit_rate_clock() {
    let (atoms, dirs) = scalar();
    let tape = linearize(
        &atoms,
        &profile(1, 1, CovarianceConventionV1::RatePerSecond),
    );
    let mut seed = tape.zero_cotangent();
    seed.mean_increment[0] = 1.0 / 3.0;
    seed.mean_utility[0] = -2.0 / 5.0;
    seed.covariance[0][0] = 3.0 / 7.0;
    seed.cross_moment[0][0] = 2.0 / 11.0;
    seed.z[0][0] = 5.0 / 13.0;
    let bars = checked(tape.vjp(&seed));
    let expected = (1.0 / 3.0) * (7.0 / 8.0)
        + (-2.0 / 5.0) * (1.0 / 32.0)
        + (3.0 / 7.0) * (-29.0 / 16.0)
        + (2.0 / 11.0) * (75.0 / 128.0)
        + (5.0 / 13.0) * (2225.0 / 2888.0);
    close(pair_atoms(&bars, &dirs, 0.25), expected);
    close(bars.duration_seconds, -57.0 / 28.0);
    let mut only_z = tape.zero_cotangent();
    only_z.z[0][0] = 1.0;
    let z_bars = checked(tape.vjp(&only_z));
    assert_eq!(z_bars.duration_seconds, 0.0);
    close(pair_atoms(&z_bars, &dirs, 0.25), 2225.0 / 2888.0);
}

#[test]
fn matrix_jvp_and_vjp_match_raw_polynomial_reference() {
    let atoms = vec![
        atom(1.0, vec![-1.0, 0.0], vec![7.0 / 8.0, -1.0 / 4.0]),
        atom(2.0, vec![0.0, 1.0], vec![5.0 / 8.0, -1.0 / 8.0]),
        atom(1.0, vec![2.0, -1.0], vec![19.0 / 8.0, -19.0 / 8.0]),
        atom(3.0, vec![1.0, 2.0], vec![11.0 / 4.0, 3.0 / 2.0]),
    ];
    let dirs = vec![
        FiniteLawAtomDirectionV1 {
            raw_weight: 1.0,
            increment: vec![1.0, 0.0],
            utility: vec![-17.0 / 16.0, 17.0 / 8.0],
        },
        FiniteLawAtomDirectionV1 {
            raw_weight: -1.0,
            increment: vec![0.5, -1.0],
            utility: vec![-23.0 / 8.0, 23.0 / 16.0],
        },
        FiniteLawAtomDirectionV1 {
            raw_weight: 2.0,
            increment: vec![-1.0, 1.0 / 3.0],
            utility: vec![-11.0 / 12.0, 35.0 / 48.0],
        },
        FiniteLawAtomDirectionV1 {
            raw_weight: -1.0,
            increment: vec![0.25, 1.0],
            utility: vec![33.0 / 16.0, 35.0 / 8.0],
        },
    ];
    let tape = linearize(&atoms, &profile(2, 2, CovarianceConventionV1::Increment));
    let result = checked(tape.jvp(&dirs, 0.0));
    matrix_close(
        &result.z,
        &[
            vec![35731.0 / 30720.0, 30809.0 / 30720.0],
            vec![-4313.0 / 7680.0, 7493.0 / 7680.0],
        ],
    );
    let mut seed = tape.zero_cotangent();
    seed.z = vec![vec![2.0, -1.0], vec![3.0, 0.5]];
    seed.mean_increment = vec![1.0 / 3.0, -2.0 / 5.0];
    seed.mean_utility = vec![2.0 / 7.0, 3.0 / 11.0];
    let bars = checked(tape.vjp(&seed));
    let forward_pair = inner(&seed.z, &result.z)
        + seed
            .mean_increment
            .iter()
            .zip(&result.moments.mean_increment)
            .map(|(a, b)| a * b)
            .sum::<f64>()
        + seed
            .mean_utility
            .iter()
            .zip(&result.moments.mean_utility)
            .map(|(a, b)| a * b)
            .sum::<f64>();
    close(forward_pair, 22628467.0 / 23181312.0);
    close(pair_atoms(&bars, &dirs, 0.0), 22628467.0 / 23181312.0);
    close(
        bars.atoms
            .iter()
            .zip(&atoms)
            .map(|(bar, a)| bar.raw_weight * a.weight)
            .sum(),
        0.0,
    );
}
#[test]
fn rate_and_increment_directions_use_both_time_sides() {
    let (atoms, dirs) = scalar();
    let increment = linearize(&atoms, &profile(1, 1, CovarianceConventionV1::Increment));
    let rate = linearize(
        &atoms,
        &profile(1, 1, CovarianceConventionV1::RatePerSecond),
    );
    let a = checked(increment.jvp(&dirs, 0.25));
    let b = checked(rate.jvp(&dirs, 0.25));
    close(a.moments.covariance[0][0], -5.0 / 16.0);
    close(b.moments.covariance[0][0], -29.0 / 16.0);
    close(b.moments.cross_moment[0][0], 75.0 / 128.0);
    matrix_close(&a.z, &b.z);
    let time_only = checked(rate.jvp(&zeros(&atoms), 0.25));
    close(time_only.moments.covariance[0][0], -19.0 / 16.0);
    assert_eq!(time_only.z, vec![vec![0.0]]);
    assert_eq!(time_only.moments.cross_moment, vec![vec![0.0]]);
}
#[test]
fn standardized_two_point_retains_probability_increment_chain() {
    let atoms = vec![
        atom(4.0 / 5.0, vec![-0.5], vec![-0.25]),
        atom(1.0 / 5.0, vec![2.0], vec![0.75]),
    ];
    let dirs = vec![
        FiniteLawAtomDirectionV1 {
            raw_weight: -3.0 / 50.0,
            increment: vec![-3.0 / 32.0],
            utility: vec![1.0 / 7.0],
        },
        FiniteLawAtomDirectionV1 {
            raw_weight: 3.0 / 50.0,
            increment: vec![-3.0 / 8.0],
            utility: vec![-2.0 / 7.0],
        },
    ];
    let tape = linearize(&atoms, &profile(1, 1, CovarianceConventionV1::Increment));
    let full = checked(tape.jvp(&dirs, 0.0));
    close(tape.moments().covariance[0][0], 1.0);
    close(full.moments.covariance[0][0], 0.0);
    close(full.z[0][0], -177.0 / 1400.0);
    let mut missing_dx = dirs.clone();
    for d in &mut missing_dx {
        d.increment[0] = 0.0;
    }
    let omitted = checked(tape.jvp(&missing_dx, 0.0));
    close(omitted.z[0][0], -6.0 / 35.0);
    assert!((full.z[0][0] - omitted.z[0][0]).abs() > 0.01);
}
#[test]
fn two_atoms_cannot_admit_a_two_dimensional_factor() {
    let atoms = vec![
        atom(1.0, vec![0.0, 0.0], vec![0.0]),
        atom(3.0, vec![1.0, 2.0], vec![1.0]),
    ];
    rejected(
        linearize_finite_conditional_law_v1(
            &atoms,
            Digest32::of_bytes(b"rank-refusal"),
            &profile(2, 1, CovarianceConventionV1::Increment),
            bounds(),
        ),
        FiniteLawSensitivityErrorV1::Covariance(CovarianceError::NotPositiveDefinite),
    );
}

#[test]
fn finite_bounded_shape_and_fixed_support_admission() {
    let (mut atoms, dirs) = scalar();
    let p = profile(1, 1, CovarianceConventionV1::Increment);
    rejected(
        linearize_finite_conditional_law_v1(
            &atoms,
            Digest32::of_bytes(b"invalid-bound"),
            &p,
            FiniteLawSensitivityBoundsV1 {
                maximum_absolute_direction: f64::INFINITY,
                maximum_absolute_output: 1.0,
            },
        ),
        FiniteLawSensitivityErrorV1::InvalidBounds,
    );
    let tape = linearize(&atoms, &p);
    rejected(
        tape.jvp(&dirs[..2], 0.0),
        FiniteLawSensitivityErrorV1::Dimension,
    );
    let mut invalid = dirs.clone();
    invalid[0].raw_weight = f64::NAN;
    rejected(
        tape.jvp(&invalid, 0.0),
        FiniteLawSensitivityErrorV1::NonFinite,
    );
    invalid[0].raw_weight = 1e13;
    rejected(
        tape.jvp(&invalid, 0.0),
        FiniteLawSensitivityErrorV1::DirectionBound,
    );
    let mut seed = tape.zero_cotangent();
    seed.z[0][0] = f64::INFINITY;
    rejected(tape.vjp(&seed), FiniteLawSensitivityErrorV1::NonFinite);
    seed.z[0][0] = 1e13;
    rejected(tape.vjp(&seed), FiniteLawSensitivityErrorV1::DirectionBound);
    seed.z[0] = vec![];
    rejected(tape.vjp(&seed), FiniteLawSensitivityErrorV1::Dimension);
    atoms.push(atom(0.0, vec![0.5], vec![0.25]));
    let with_zero = linearize(&atoms, &p);
    let mut change_support = zeros(&atoms);
    change_support[3].raw_weight = 0.1;
    rejected(
        with_zero.jvp(&change_support, 0.0),
        FiniteLawSensitivityErrorV1::SupportChange,
    );
    change_support[3].raw_weight = 0.0;
    change_support[3].increment[0] = 1.0;
    let zero_effect = checked(with_zero.jvp(&change_support, 0.0));
    assert_eq!(zero_effect.z, vec![vec![0.0]]);
}
#[test]
fn scaling_loss_and_output_bounds_are_explicit_refusals() {
    let (mut atoms, dirs) = scalar();
    for a in &mut atoms {
        a.weight *= 5e307;
    }
    let p = profile(1, 1, CovarianceConventionV1::Increment);
    let tape = linearize(&atoms, &p);
    let mut tiny = zeros(&atoms);
    tiny[0].raw_weight = 1e-200;
    rejected(
        tape.jvp(&tiny, 0.0),
        FiniteLawSensitivityErrorV1::ScaledDirectionUnderflow,
    );
    let (atoms, _) = scalar();
    let strict = checked(linearize_finite_conditional_law_v1(
        &atoms,
        Digest32::of_bytes(b"strict-output"),
        &p,
        FiniteLawSensitivityBoundsV1 {
            maximum_absolute_direction: 1e12,
            maximum_absolute_output: 0.01,
        },
    ));
    rejected(
        strict.jvp(&dirs, 0.0),
        FiniteLawSensitivityErrorV1::OutputBound,
    );
    let mut seed = strict.zero_cotangent();
    seed.z[0][0] = 1.0;
    rejected(
        strict.vjp(&seed),
        FiniteLawSensitivityErrorV1::Covariance(CovarianceError::CoefficientBound),
    );
}
#[test]
fn immutable_primal_identity_and_deny_all_are_preserved() {
    let (mut atoms, dirs) = scalar();
    let p = profile(1, 1, CovarianceConventionV1::Increment);
    let source = Digest32::of_bytes(b"frozen-exact-polynomial-example");
    let (moments, receipt) = checked(estimate_finite_conditional_law_moments_v1(
        &atoms, source, &p,
    ));
    let primal = checked(solve_backward_regression(&moments, &p));
    let tape = linearize(&atoms, &p);
    assert_eq!(tape.moments(), &moments);
    assert_eq!(tape.law_receipt(), &receipt);
    assert_eq!(tape.estimate(), &primal);
    let first = checked(tape.jvp(&dirs, 0.0));
    atoms[0].weight = 99.0;
    atoms[0].sample.increment[0] = 77.0;
    let second = checked(tape.jvp(&dirs, 0.0));
    assert_eq!(first, second);
    let zero = zeros(&atoms);
    let mut negative_zero = zero.clone();
    negative_zero[0].increment[0] = -0.0;
    let a = checked(tape.jvp(&zero, 0.0));
    let b = checked(tape.jvp(&negative_zero, 0.0));
    assert_eq!(a.z, b.z);
    assert_ne!(a.direction_digest, b.direction_digest);
    assert_eq!(a.authority, AuthorityPosture::DENY_ALL);
    let bar = checked(tape.vjp(&tape.zero_cotangent()));
    assert_eq!(bar.authority, AuthorityPosture::DENY_ALL);
    assert_eq!(bar.primal_law_digest, receipt.law_digest);
    assert_eq!(bar.primal_estimate_digest, primal.evidence_digest);
}
