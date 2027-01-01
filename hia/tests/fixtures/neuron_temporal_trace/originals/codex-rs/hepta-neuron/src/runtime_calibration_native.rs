//! Fixed-size implementation of the existing integer calibration decision.
use super::*;

fn word(bytes: &[u8], index: usize) -> u64 {
    let mut raw = [0; 8];
    raw.copy_from_slice(&bytes[index * 8..index * 8 + 8]);
    u64::from_le_bytes(raw)
}

pub(super) fn calibrate(
    profile: &NeuronCalibrationProfileV1,
    prediction_error_q24: i64,
    active_fraction_ppm: u32,
    projection_count: u32,
    sequence: u64,
) -> Result<(u32, u32, bool), NeuronRuntimeError> {
    let values = [
        1,
        sequence,
        profile.valid_from_sequence,
        profile.expires_after_sequence,
        prediction_error_q24 as u64,
        profile.zero_confidence_error_q24 as u64,
        profile.maximum_in_domain_error_q24 as u64,
        u64::from(profile.minimum_confidence_ppm),
        u64::from(profile.maximum_ood_ppm),
        u64::from(profile.minimum_active_ppm),
        u64::from(profile.maximum_active_ppm),
        u64::from(profile.maximum_projection_count),
        u64::from(active_fraction_ppm),
        u64::from(projection_count),
        0,
        0,
    ];
    let mut source = [0; 128];
    for (bytes, value) in source.chunks_exact_mut(8).zip(values) {
        bytes.copy_from_slice(&value.to_le_bytes());
    }
    let mut output = [0xa5; 160];
    let written = codex_utils_hia_native::neuron_calibration(&source, &mut output, &mut [])
        .unwrap_or_else(|error| panic!("HIA calibration ABI failed: {error}"));
    assert!(
        written as usize == output.len()
            && word(&output, /*index*/ 0) == 1
            && values[1..14]
                .iter()
                .enumerate()
                .all(|(index, value)| word(&output, index + 5) == *value)
            && [18, 19].into_iter().all(|index| word(&output, index) == 0),
        "HIA calibration reply framing differs"
    );
    let status = word(&output, /*index*/ 1);
    let result = (
        word(&output, /*index*/ 2),
        word(&output, /*index*/ 3),
        word(&output, /*index*/ 4),
    );
    if status != 0 {
        assert_eq!(result, (0, 0, 0), "HIA calibration error carried a result");
    }
    match status {
        0 => {
            assert!(
                result.0 <= PPM && result.1 <= PPM && result.2 <= 1,
                "HIA calibration result escaped original bounds"
            );
            Ok((result.0 as u32, result.1 as u32, result.2 == 1))
        }
        1 => Err(NeuronRuntimeError::Arithmetic),
        // The original private helper panics on an unvalidated zero denominator.
        // Public configuration validation remains in the existing callers.
        2 => panic!("attempt to divide by zero"),
        status => panic!("HIA calibration returned an unknown status: {status}"),
    }
}
