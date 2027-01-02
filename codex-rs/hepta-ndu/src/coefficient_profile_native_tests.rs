use super::*;
use crate::CovarianceConventionV1;
use crate::NduCovarianceProfileV1;
use crate::NduZConversionProfileV1;
use crate::ZCoordinateConventionV1;
use crate::admit_covariance_profile;
use crate::admit_z_conversion_profile;
use pretty_assertions::assert_eq;

fn fixture() -> (
    NduCoefficientProfileV1,
    AdmittedCovarianceProfileV1,
    AdmittedZConversionProfileV1,
) {
    let units = Digest32::of_bytes(b"coefficient-native-units");
    let covariance = admit_covariance_profile(NduCovarianceProfileV1 {
        units_digest: units,
        driver_dimension: 2,
        utility_dimension: 1,
        convention: CovarianceConventionV1::Increment,
        minimum_increment_eigenvalue: 1e-8,
        maximum_condition: 1e6,
        maximum_absolute_sample: 1e6,
        maximum_absolute_z: 100.0,
        maximum_relative_residual: 1e-10,
    })
    .expect("original covariance profile");
    let conversion = admit_z_conversion_profile(NduZConversionProfileV1 {
        units_digest: units,
        driver_dimension: 2,
        utility_dimension: 1,
        source_coordinates: ZCoordinateConventionV1::OriginalIncrement,
        whitening_lower: Vec::new(),
        maximum_absolute_z: 100.0,
    })
    .expect("original conversion profile");
    let specification = NduCoefficientProfileV1 {
        artifact_manifest_digest: Digest32::of_bytes(b"coefficient-native-artifact"),
        normalization_digest: Digest32::of_bytes(b"coefficient-native-normalization"),
        runtime_tuple_digest: Digest32::of_bytes(b"coefficient-native-runtime"),
        covariance_profile_digest: covariance.digest(),
        z_conversion_profile_digest: conversion.digest(),
        units_digest: units,
        driver_dimension: 2,
        utility_dimension: 1,
        expires_unix_ms: 10_000,
    };
    (specification, covariance, conversion)
}

fn same_as_original(
    specification: NduCoefficientProfileV1,
    covariance: &AdmittedCovarianceProfileV1,
    conversion: &AdmittedZConversionProfileV1,
) {
    let expected = super::super::admit_ndu_coefficient_profile_rust(
        specification.clone(),
        covariance,
        conversion,
    );
    assert_eq!(admit(specification, covariance, conversion), expected);
}

#[test]
fn admission_matches_original_for_all_fields_and_error_precedence() {
    let (specification, covariance, conversion) = fixture();
    same_as_original(specification.clone(), &covariance, &conversion);
    for index in 0..6 {
        let mut changed = specification.clone();
        let slot = match index {
            0 => &mut changed.artifact_manifest_digest,
            1 => &mut changed.normalization_digest,
            2 => &mut changed.runtime_tuple_digest,
            3 => &mut changed.covariance_profile_digest,
            4 => &mut changed.z_conversion_profile_digest,
            5 => &mut changed.units_digest,
            _ => unreachable!(),
        };
        *slot = Digest32::ZERO;
        same_as_original(changed, &covariance, &conversion);
    }
    for index in 0..8 {
        let mut covariance = covariance.clone();
        let mut conversion = conversion.clone();
        match index {
            0 => covariance.digest = Digest32::ZERO,
            1 => conversion.digest = Digest32::ZERO,
            2 => covariance.specification.units_digest = Digest32::ZERO,
            3 => conversion.specification.units_digest = Digest32::ZERO,
            4 => covariance.specification.driver_dimension += 1,
            5 => covariance.specification.utility_dimension += 1,
            6 => conversion.specification.driver_dimension += 1,
            7 => conversion.specification.utility_dimension += 1,
            _ => unreachable!(),
        }
        same_as_original(specification.clone(), &covariance, &conversion);
    }
    for mask in 0_u8..16 {
        let mut changed = specification.clone();
        if mask & 1 != 0 {
            changed.artifact_manifest_digest = Digest32::ZERO;
        }
        if mask & 2 != 0 {
            changed.covariance_profile_digest = Digest32::of_bytes(b"wrong-covariance");
        }
        if mask & 4 != 0 {
            changed.driver_dimension += 1;
        }
        if mask & 8 != 0 {
            changed.expires_unix_ms = 0;
        }
        same_as_original(changed, &covariance, &conversion);
    }
}

#[test]
fn encoding_preserves_full_original_usize_and_expiry_domain() {
    let (specification, covariance, conversion) = fixture();
    // Crate-private fixtures exercise the helper's complete existing type domain.
    // They do not change the public covariance/conversion profile admission rules.
    for driver in [0, 1, 2, 32, usize::MAX / 2, usize::MAX] {
        for utility in [0, 1, 8, usize::MAX] {
            for expiry in [1, 255, 256, u64::MAX] {
                let mut specification = specification.clone();
                let mut covariance = covariance.clone();
                let mut conversion = conversion.clone();
                specification.driver_dimension = driver;
                specification.utility_dimension = utility;
                specification.expires_unix_ms = expiry;
                covariance.specification.driver_dimension = driver;
                covariance.specification.utility_dimension = utility;
                conversion.specification.driver_dimension = driver;
                conversion.specification.utility_dimension = utility;
                same_as_original(specification, &covariance, &conversion);
            }
        }
    }
}

#[test]
fn every_reply_byte_and_unused_output_tail_are_admitted_before_hashing() {
    let (specification, covariance, conversion) = fixture();
    let source = request(&specification, &covariance, &conversion);
    let mut output = [SENTINEL; REPLY_BYTES + GUARD_BYTES];
    let written = codex_utils_hia_native::ndu_coefficient_profile(&source, &mut output, &mut [])
        .expect("actual HIA reply");
    let payload = decode(&source, &output, written).expect("canonical reply");
    let expected =
        super::super::admit_ndu_coefficient_profile_rust(specification, &covariance, &conversion)
            .expect("original admission");
    assert_eq!(Digest32::of_bytes(payload), expected.digest());
    for index in 0..output.len() {
        let mut changed = output;
        changed[index] ^= 1;
        assert_eq!(
            decode(&source, &changed, written),
            Err(NduCoefficientProfileError::NativeBoundary),
            "reply or guard byte {index}"
        );
    }
    assert_eq!(
        decode(&source, &output, written - 1),
        Err(NduCoefficientProfileError::NativeBoundary)
    );
}

#[test]
fn native_failure_never_constructs_an_admitted_profile_or_uses_a_fallback() {
    let (specification, covariance, conversion) = fixture();
    for error in [
        NativeAbiError::InvalidRequest,
        NativeAbiError::InsufficientBuffer,
        NativeAbiError::InvalidResult(u64::MAX),
    ] {
        let mut calls = 0;
        let result = admit_with(
            specification.clone(),
            &covariance,
            &conversion,
            |_, _, _| {
                calls += 1;
                Err(error)
            },
        );
        assert_eq!(result, Err(NduCoefficientProfileError::NativeBoundary));
        assert_eq!(calls, 1);
    }
    let result = admit_with(
        specification,
        &covariance,
        &conversion,
        |source, output, workspace| {
            let written =
                codex_utils_hia_native::ndu_coefficient_profile(source, output, workspace)?;
            output[PAYLOAD_AT] ^= 1;
            Ok(written)
        },
    );
    assert_eq!(result, Err(NduCoefficientProfileError::NativeBoundary));
}
