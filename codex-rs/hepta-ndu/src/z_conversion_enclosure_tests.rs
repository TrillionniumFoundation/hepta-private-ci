use codex_hepta_types::Digest32;
use pretty_assertions::assert_eq;

use super::super::AdmittedZConversionProfileV1;
use super::super::NduZConversionProfileV1;
use super::super::ZConversionError;
use super::super::ZCoordinateConventionV1;
use super::super::admit_z_conversion_profile;
use super::super::convert_z_to_original_q24;
use super::Endpoint;
use super::Operation;
use super::ZEnclosureDispositionV1;
use super::ZTransformIntervalV1;
use super::enclose_z_to_original_q24;
use super::outward;

fn checked<T, E: std::fmt::Debug>(result: Result<T, E>) -> T {
    match result {
        Ok(value) => value,
        Err(error) => panic!("enclosure fixture failed: {error:?}"),
    }
}

fn whitened(lower: Vec<Vec<f64>>) -> AdmittedZConversionProfileV1 {
    checked(admit_z_conversion_profile(NduZConversionProfileV1 {
        units_digest: Digest32::of_bytes(b"enclosure-test-units"),
        driver_dimension: lower.len(),
        utility_dimension: 1,
        source_coordinates: ZCoordinateConventionV1::WhitenedIncrement,
        whitening_lower: lower,
        maximum_absolute_z: 100.0,
    }))
}

fn original(driver_dimension: usize) -> AdmittedZConversionProfileV1 {
    checked(admit_z_conversion_profile(NduZConversionProfileV1 {
        units_digest: Digest32::of_bytes(b"enclosure-test-units"),
        driver_dimension,
        utility_dimension: 1,
        source_coordinates: ZCoordinateConventionV1::OriginalIncrement,
        whitening_lower: Vec::new(),
        maximum_absolute_z: 100.0,
    }))
}

#[test]
fn cancellation_is_unresolved_instead_of_returning_the_shadow_zero() {
    let a = f64::from_bits(/*bits*/ 0x3d70_0000_0000_0000);
    let r = f64::from_bits(/*bits*/ 0x3fd5_5555_5555_5555);
    let profile = whitened(vec![vec![a, 0.0], vec![1.0, 3.0]]);
    let source = vec![vec![r, 1.0]];
    let digest = Digest32::of_bytes(b"cancellation");
    let old = checked(convert_z_to_original_q24(&source, digest, &profile));
    assert_eq!(old.q24_raw(), &[vec![0, 5_592_405]]);
    let result = checked(enclose_z_to_original_q24(&source, digest, &profile));
    assert_eq!(
        (
            result.disposition,
            result.q24_raw.clone(),
            result.maximum_absolute_total_error_upper,
        ),
        (ZEnclosureDispositionV1::UnresolvedRounding, None, None)
    );
    let Some(interval) = result.intervals[0][0] else {
        panic!("complete finite enclosure expected");
    };
    assert!(interval.lower < -1.0 / 49_152.0 && interval.upper > 0.0);
    assert_eq!(
        (result.profile_digest(), result.source_digest()),
        (profile.digest(), digest)
    );
}

#[test]
fn non_dyadic_internal_solution_keeps_signed_half_boundaries_unresolved() {
    let profile = whitened(vec![vec![1.0, 0.0], vec![3.0, 3.0]]);
    let scale = 16_777_216.0;
    for numerator in [1.0, 3.0, -1.0, -3.0] {
        let half = numerator / (2.0 * scale);
        let result = checked(enclose_z_to_original_q24(
            &[vec![1.0 + half, 1.0]],
            Digest32::of_bytes(b"half-boundary"),
            &profile,
        ));
        let Some(interval) = result.intervals[0][0] else {
            panic!("finite half-boundary enclosure expected");
        };
        assert!(interval.lower < half && half < interval.upper);
        assert_eq!(
            (
                result.disposition,
                result.q24_raw,
                result.maximum_absolute_total_error_upper,
            ),
            (ZEnclosureDispositionV1::UnresolvedRounding, None, None)
        );
    }
}

#[test]
fn original_words_preserve_identity_signed_ties_zeros_and_subnormals() {
    let profile = original(/*driver_dimension*/ 8);
    let tiny = f64::from_bits(/*bits*/ 1);
    let half = 0.5 / 16_777_216.0;
    let source = vec![vec![
        half,
        -half,
        3.0 * half,
        -3.0 * half,
        0.0,
        -0.0,
        tiny,
        -tiny,
    ]];
    let result = checked(enclose_z_to_original_q24(
        &source,
        Digest32::of_bytes(b"original-identity"),
        &profile,
    ));
    let expected_intervals: Vec<Vec<_>> = source
        .iter()
        .map(|row| {
            row.iter()
                .map(|value| {
                    Some(ZTransformIntervalV1 {
                        lower: *value,
                        upper: *value,
                    })
                })
                .collect()
        })
        .collect();
    assert_eq!(result.intervals, expected_intervals);
    let word_pairs: Vec<_> = result.intervals[0]
        .iter()
        .map(|cell| {
            let Some(interval) = cell else {
                panic!("original word singleton expected");
            };
            [interval.lower.to_bits(), interval.upper.to_bits()]
        })
        .collect();
    let expected_pairs: Vec<_> = source[0].iter().map(|value| [value.to_bits(); 2]).collect();
    assert_eq!(word_pairs, expected_pairs);
    assert_eq!(
        (
            result.disposition,
            result.q24_raw,
            result.maximum_absolute_total_error_upper,
            result.endpoint_requests,
            result.floating_operations,
        ),
        (
            ZEnclosureDispositionV1::UniqueQ24,
            Some(vec![vec![0, 0, 2, -2, 0, 0, 0, 0]]),
            Some(half),
            0,
            0,
        )
    );
}

#[test]
fn partial_and_whole_domain_violations_are_distinct_and_never_clipped() {
    for (diagonal, expected) in [
        (1.0, ZEnclosureDispositionV1::UnresolvedDomain),
        (0.5, ZEnclosureDispositionV1::ProvenOutOfDomain),
    ] {
        let profile = whitened(vec![vec![diagonal]]);
        let result = checked(enclose_z_to_original_q24(
            &[vec![100.0]],
            Digest32::of_bytes(b"domain-boundary"),
            &profile,
        ));
        assert_eq!(
            (
                result.disposition,
                result.q24_raw,
                result.maximum_absolute_total_error_upper,
            ),
            (expected, None, None)
        );
    }
}

#[test]
fn large_zero_and_tiny_diagonals_keep_original_domain_and_partial_work() {
    let profile = whitened(vec![vec![1_000_000_000_000.0]]);
    let result = checked(enclose_z_to_original_q24(
        &[vec![1.0]],
        Digest32::of_bytes(b"large-diagonal"),
        &profile,
    ));
    assert_eq!(
        (result.disposition, result.q24_raw),
        (ZEnclosureDispositionV1::UniqueQ24, Some(vec![vec![0]]))
    );
    let mut invalid = profile.specification;
    invalid.whitening_lower[0][0] = 0.0;
    assert_eq!(
        admit_z_conversion_profile(invalid),
        Err(ZConversionError::SingularTransform)
    );

    let tiny = f64::from_bits(/*bits*/ 1);
    let profile = whitened(vec![vec![tiny, 0.0], vec![0.0, 1.0]]);
    let result = checked(enclose_z_to_original_q24(
        &[vec![1.0, 0.0]],
        Digest32::of_bytes(b"tiny-diagonal"),
        &profile,
    ));
    assert_eq!(
        (
            result.disposition,
            result.q24_raw,
            result.stopped_at,
            result.intervals,
        ),
        (
            ZEnclosureDispositionV1::UnresolvedArithmetic,
            None,
            Some((0, 0)),
            vec![vec![
                None,
                Some(ZTransformIntervalV1 {
                    lower: 0.0,
                    upper: 0.0
                })
            ]],
        )
    );
}

#[test]
fn normal_overflow_and_underflow_are_unresolved_with_no_environment_changes() {
    let profile = whitened(vec![vec![f64::MIN_POSITIVE]]);
    let result = checked(enclose_z_to_original_q24(
        &[vec![100.0]],
        Digest32::of_bytes(b"normal-overflow"),
        &profile,
    ));
    assert_eq!(
        (result.disposition, result.q24_raw, result.stopped_at),
        (
            ZEnclosureDispositionV1::UnresolvedArithmetic,
            None,
            Some((0, 0))
        )
    );
    let mut requests = 0;
    let mut operations = 0;
    let underflow = outward(
        f64::MIN_POSITIVE,
        /*right*/ 0.5,
        Operation::Multiply,
        Endpoint::Lower,
        &mut requests,
        &mut operations,
    );
    assert_eq!((underflow, requests, operations), (None, 1, 1));
}

#[test]
fn new_entry_preserves_shape_finiteness_source_bound_and_identity_rejections() {
    let profile = original(/*driver_dimension*/ 2);
    let digest = Digest32::of_bytes(b"invalid-inputs");
    for (source, identity, expected) in [
        (vec![vec![1.0]], digest, ZConversionError::Dimension),
        (
            vec![vec![f64::NAN, 0.0]],
            digest,
            ZConversionError::NonFinite,
        ),
        (
            vec![vec![101.0, 0.0]],
            digest,
            ZConversionError::CoefficientBound,
        ),
        (
            vec![vec![1.0, 0.0]],
            Digest32::ZERO,
            ZConversionError::MissingDigest,
        ),
    ] {
        assert_eq!(
            enclose_z_to_original_q24(&source, identity, &profile),
            Err(expected)
        );
    }
}
