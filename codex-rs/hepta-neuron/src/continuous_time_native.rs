//! Fixed-size integer interval admission. Identity, profile validation,
//! digest encoding and checkpoint publication remain with the caller.
use super::*;

fn word(bytes: &[u8], index: usize) -> u64 {
    let mut raw = [0; 8];
    raw.copy_from_slice(&bytes[index * 8..index * 8 + 8]);
    u64::from_le_bytes(raw)
}

pub(super) fn plan(
    profile: &HcsnTimeProfileV1,
    sequence: u64,
    start_micros: u64,
    end_micros: u64,
) -> Result<(u64, u64, u32), HcsnTimeError> {
    let (mode, step, limit) = match profile.integration {
        HcsnIntegrationV1::ValueKernel => (0, 0, 0),
        HcsnIntegrationV1::PopulationGrid {
            step_micros,
            max_substeps,
        } => (1, step_micros, u64::from(max_substeps)),
        HcsnIntegrationV1::PopulationAge {
            max_step_micros,
            max_substeps,
        } => (2, max_step_micros, u64::from(max_substeps)),
    };
    let values = [
        1,
        mode,
        sequence,
        start_micros,
        end_micros,
        profile.maximum_gap_micros,
        profile.forecast_horizon_micros,
        step,
        limit,
        0,
        0,
        0,
    ];
    let mut source = [0; 96];
    for (bytes, value) in source.chunks_exact_mut(8).zip(values) {
        bytes.copy_from_slice(&value.to_le_bytes());
    }
    let mut output = [0xa5; 128];
    let written = codex_utils_hia_native::neuron_interval_plan(&source, &mut output, &mut [])
        .unwrap_or_else(|error| panic!("HIA interval ABI failed: {error}"));
    assert!(
        written as usize == output.len()
            && word(&output, /*index*/ 0) == 1
            && values[1..9]
                .iter()
                .enumerate()
                .all(|(index, value)| word(&output, index + 5) == *value)
            && [13, 14, 15]
                .into_iter()
                .all(|index| word(&output, index) == 0),
        "HIA interval reply framing differs"
    );
    let status = word(&output, /*index*/ 1);
    let result = (
        word(&output, /*index*/ 2),
        word(&output, /*index*/ 3),
        word(&output, /*index*/ 4),
    );
    if status != 0 {
        assert_eq!(result, (0, 0, 0), "HIA interval error carried a result");
    }
    match status {
        0 => {
            assert!(
                (1..=profile.maximum_gap_micros).contains(&result.0)
                    && (1..=profile.maximum_gap_micros).contains(&result.1)
                    && (1..=u64::from(MAX_SUBSTEPS)).contains(&result.2),
                "HIA interval result escaped validated bounds"
            );
            Ok((result.0, result.1, result.2 as u32))
        }
        1 => Err(HcsnTimeError::Arithmetic),
        2 => Err(HcsnTimeError::NonIncreasingTime),
        3 => Err(HcsnTimeError::GapExceeded),
        4 => Err(HcsnTimeError::GridMisaligned),
        5 => Err(HcsnTimeError::SubstepLimit),
        status => panic!("HIA interval returned an unknown status: {status}"),
    }
}
