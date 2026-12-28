//! Fixed-size boundary for the original calibration-profile numeric validation.
use super::*;

fn word(bytes: &[u8], index: usize) -> u64 {
    let mut raw = [0; 8];
    raw.copy_from_slice(&bytes[index * 8..index * 8 + 8]);
    u64::from_le_bytes(raw)
}

pub(super) fn invalid(profile: &NeuronCalibrationProfileV1, generation: Generation) -> bool {
    let values = [
        1,
        profile.generation.get(),
        generation.get(),
        profile.valid_from_sequence,
        profile.expires_after_sequence,
        profile.zero_confidence_error_q24 as u64,
        profile.maximum_in_domain_error_q24 as u64,
        u64::from(profile.minimum_confidence_ppm),
        u64::from(profile.maximum_ood_ppm),
        u64::from(profile.minimum_active_ppm),
        u64::from(profile.maximum_active_ppm),
        u64::from(profile.measured_ece_ppm),
        u64::from(profile.maximum_ece_ppm),
        u64::from(profile.measured_false_acceptance_ppm),
        u64::from(profile.maximum_false_acceptance_ppm),
        0,
    ];
    let mut source = [0; 128];
    for (bytes, value) in source.chunks_exact_mut(8).zip(values) {
        bytes.copy_from_slice(&value.to_le_bytes());
    }
    let mut output = [0xa5; 160];
    let written = codex_utils_hia_native::neuron_calibration_profile(&source, &mut output, &mut [])
        .unwrap_or_else(|error| panic!("HIA calibration-profile ABI failed: {error}"));
    assert!(
        written as usize == output.len()
            && word(&output, /*index*/ 0) == 1
            && values[1..15]
                .iter()
                .enumerate()
                .all(|(index, value)| word(&output, index + 2) == *value)
            && (16..20).all(|index| word(&output, index) == 0),
        "HIA calibration-profile reply framing differs"
    );
    match word(&output, /*index*/ 1) {
        0 => false,
        1 => true,
        status => panic!("HIA calibration-profile returned an unknown status: {status}"),
    }
}
