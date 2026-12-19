//! Fixed-size implementation of the existing runtime numeric configuration contract.
use super::*;

fn word(bytes: &[u8], index: usize) -> u64 {
    let mut raw = [0; 8];
    raw.copy_from_slice(&bytes[index * 8..index * 8 + 8]);
    u64::from_le_bytes(raw)
}

pub(super) fn numeric_contract_invalid(
    config: &NeuronRuntimeConfigV1,
    native_width: usize,
) -> bool {
    let values = [
        1,
        config.state_width as u64,
        native_width as u64,
        config.input_feature_dimension as u64,
        config.modulator_dimension as u64,
        config.resource_envelope.p95_latency_micros,
        config.resource_envelope.p99_latency_micros,
        config.resource_envelope.transient_allocation_bytes,
        config.resource_envelope.checkpoint_bytes,
        u64::from(config.resource_envelope.write_amplification_ppm),
        0,
        0,
    ];
    let mut source = [0; 96];
    for (bytes, value) in source.chunks_exact_mut(8).zip(values) {
        bytes.copy_from_slice(&value.to_le_bytes());
    }
    let mut output = [0xa5; 128];
    let written = codex_utils_hia_native::neuron_runtime_config(&source, &mut output, &mut [])
        .unwrap_or_else(|error| panic!("HIA runtime configuration ABI failed: {error}"));
    assert!(
        written as usize == output.len()
            && word(&output, 0) == 1
            && values[1..10]
                .iter()
                .enumerate()
                .all(|(index, value)| word(&output, index + 2) == *value)
            && (11..16).all(|index| word(&output, index) == 0),
        "HIA runtime configuration reply framing differs"
    );
    match word(&output, 1) {
        0 => false,
        1 => true,
        status => panic!("HIA runtime configuration returned an unknown status: {status}"),
    }
}
