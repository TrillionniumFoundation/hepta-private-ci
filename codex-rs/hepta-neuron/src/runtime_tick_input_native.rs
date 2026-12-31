//! Bounded framing for the original tick-input predicate.
use super::*;

fn word(bytes: &[u8], index: usize) -> u64 {
    let mut raw = [0; 8];
    raw.copy_from_slice(&bytes[index * 8..index * 8 + 8]);
    u64::from_le_bytes(raw)
}

pub(super) fn invalid(input: &NeuronTickInputV1) -> bool {
    let Ok(feature_count) = u64::try_from(input.feature_vector_q24.len()) else {
        return true;
    };
    let values = [
        1,
        input.logical_sequence,
        input.monotonic_time_micros,
        feature_count,
        u64::from(input.checkpoint_digest.is_zero()),
        u64::from(input.objective_digest.is_zero()),
        u64::from(input.ndu_snapshot_digest.is_zero()),
        u64::from(input.modulator_digest.is_some_and(Digest32::is_zero)),
    ];
    let mut source = [0; 64 + MAX_INPUT_FEATURES * 8];
    for (bytes, value) in source[..64].chunks_exact_mut(8).zip(values) {
        bytes.copy_from_slice(&value.to_le_bytes());
    }
    for (bytes, value) in source[64..]
        .chunks_exact_mut(8)
        .zip(&input.feature_vector_q24)
    {
        bytes.copy_from_slice(&value.to_le_bytes());
    }
    let mut output = [0xa5; 96];
    let written = codex_utils_hia_native::neuron_tick_input(&source, &mut output, &mut [])
        .unwrap_or_else(|error| panic!("HIA tick-input ABI failed: {error}"));
    assert!(
        written as usize == output.len()
            && word(&output, /*index*/ 0) == 1
            && values[1..]
                .iter()
                .enumerate()
                .all(|(index, value)| word(&output, index + 2) == *value)
            && (9..12).all(|index| word(&output, index) == 0),
        "HIA tick-input reply framing differs"
    );
    match word(&output, /*index*/ 1) {
        0 => false,
        1 => true,
        status => panic!("HIA tick-input returned an unknown status: {status}"),
    }
}
