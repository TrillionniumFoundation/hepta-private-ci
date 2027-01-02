//! Complete coefficient-profile admission and encoding through the HIA boundary.
//! The original typed profile and standard digest algorithm remain unchanged.

use codex_hepta_types::Digest32;
use codex_utils_hia_native::NativeAbiError;

use super::AdmittedNduCoefficientProfileV1;
use super::NduCoefficientProfileError;
use super::NduCoefficientProfileV1;
use crate::AdmittedCovarianceProfileV1;
use crate::AdmittedZConversionProfileV1;

const SOURCE_BYTES: usize = 392;
const REPLY_BYTES: usize = 705;
const GUARD_BYTES: usize = 16;
const PAYLOAD_AT: usize = 456;
const PAYLOAD_BYTES: usize = 249;
const SENTINEL: u8 = 0xa5;
const DOMAIN: &[u8] = b"hepta.ndu.coefficient-profile.v2\0";

pub(super) fn admit(
    specification: NduCoefficientProfileV1,
    covariance: &AdmittedCovarianceProfileV1,
    conversion: &AdmittedZConversionProfileV1,
) -> Result<AdmittedNduCoefficientProfileV1, NduCoefficientProfileError> {
    admit_with(
        specification,
        covariance,
        conversion,
        codex_utils_hia_native::ndu_coefficient_profile,
    )
}

fn admit_with(
    specification: NduCoefficientProfileV1,
    covariance: &AdmittedCovarianceProfileV1,
    conversion: &AdmittedZConversionProfileV1,
    invoke: impl FnOnce(&[u8], &mut [u8], &mut [u8]) -> Result<u32, NativeAbiError>,
) -> Result<AdmittedNduCoefficientProfileV1, NduCoefficientProfileError> {
    let source = request(&specification, covariance, conversion);
    let before = source;
    let mut output = [SENTINEL; REPLY_BYTES + GUARD_BYTES];
    let written = invoke(&source, &mut output, &mut [])
        .map_err(|_| NduCoefficientProfileError::NativeBoundary)?;
    if source != before {
        return Err(NduCoefficientProfileError::NativeBoundary);
    }
    let payload = decode(&source, &output, written)?;
    Ok(AdmittedNduCoefficientProfileV1 {
        specification,
        digest: Digest32::of_bytes(payload),
    })
}

fn request(
    specification: &NduCoefficientProfileV1,
    covariance: &AdmittedCovarianceProfileV1,
    conversion: &AdmittedZConversionProfileV1,
) -> [u8; SOURCE_BYTES] {
    let mut source = [0_u8; SOURCE_BYTES];
    source[..8].copy_from_slice(&1_u64.to_le_bytes());
    let digests = [
        specification.artifact_manifest_digest,
        specification.normalization_digest,
        specification.runtime_tuple_digest,
        specification.covariance_profile_digest,
        specification.z_conversion_profile_digest,
        specification.units_digest,
        covariance.digest,
        conversion.digest,
        covariance.specification.units_digest,
        conversion.specification.units_digest,
    ];
    for (index, digest) in digests.iter().enumerate() {
        let start = 16 + index * 32;
        source[start..start + 32].copy_from_slice(digest.as_array());
    }
    let words = [
        specification.driver_dimension as u64,
        specification.utility_dimension as u64,
        specification.expires_unix_ms,
        covariance.specification.driver_dimension as u64,
        covariance.specification.utility_dimension as u64,
        conversion.specification.driver_dimension as u64,
        conversion.specification.utility_dimension as u64,
    ];
    for (index, word) in words.iter().enumerate() {
        let start = 336 + index * 8;
        source[start..start + 8].copy_from_slice(&word.to_le_bytes());
    }
    source
}

fn decode<'a>(
    source: &[u8; SOURCE_BYTES],
    output: &'a [u8; REPLY_BYTES + GUARD_BYTES],
    written: u32,
) -> Result<&'a [u8], NduCoefficientProfileError> {
    let boundary = NduCoefficientProfileError::NativeBoundary;
    if written as usize != REPLY_BYTES
        || output[REPLY_BYTES..].iter().any(|byte| *byte != SENTINEL)
        || output[64..PAYLOAD_AT] != source[..]
    {
        return Err(boundary);
    }
    for (offset, expected) in [
        (0, 1),
        (16, SOURCE_BYTES as u64),
        (32, 0),
        (40, 0),
        (48, 0),
        (56, 0),
    ] {
        if word(output, offset, ByteOrder::Little)? != expected {
            return Err(boundary);
        }
    }
    let status = word(output, /*offset*/ 8, ByteOrder::Little)?;
    let payload_length = word(output, /*offset*/ 24, ByteOrder::Little)?;
    let payload = &output[PAYLOAD_AT..REPLY_BYTES];
    if status != 0 {
        if payload_length != 0 || payload.iter().any(|byte| *byte != 0) {
            return Err(boundary);
        }
        return Err(match status {
            1 => NduCoefficientProfileError::MissingDigest,
            2 => NduCoefficientProfileError::ProfileMismatch,
            3 => NduCoefficientProfileError::Dimension,
            4 => NduCoefficientProfileError::Expiry,
            _ => boundary,
        });
    }
    if payload_length != PAYLOAD_BYTES as u64
        || payload[..DOMAIN.len()] != *DOMAIN
        || payload[DOMAIN.len()..DOMAIN.len() + 192] != source[16..208]
    {
        return Err(boundary);
    }
    for index in 0..3 {
        if word(payload, DOMAIN.len() + 192 + index * 8, ByteOrder::Big)?
            != word(source, 336 + index * 8, ByteOrder::Little)?
        {
            return Err(boundary);
        }
    }
    Ok(payload)
}

enum ByteOrder {
    Little,
    Big,
}

fn word(
    bytes: &[u8],
    offset: usize,
    byte_order: ByteOrder,
) -> Result<u64, NduCoefficientProfileError> {
    let raw: [u8; 8] = bytes
        .get(offset..offset + 8)
        .ok_or(NduCoefficientProfileError::NativeBoundary)?
        .try_into()
        .map_err(|_| NduCoefficientProfileError::NativeBoundary)?;
    Ok(match byte_order {
        ByteOrder::Big => u64::from_be_bytes(raw),
        ByteOrder::Little => u64::from_le_bytes(raw),
    })
}

#[cfg(test)]
#[path = "coefficient_profile_native_tests.rs"]
mod tests;
