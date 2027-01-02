use super::*;
use pretty_assertions::assert_eq;
use std::cell::Cell;

fn artifact(n: u16, h: u16, b: u16, weights: &[i16]) -> MemoryCellArtifactV1 {
    let mut raw = b"HMCELL3\0".to_vec();
    for value in [1, n, h, b] {
        raw.extend_from_slice(&value.to_le_bytes());
    }
    raw.extend_from_slice(&4096_u32.to_le_bytes());
    raw.extend_from_slice(&(weights.len() as u32).to_le_bytes());
    for value in weights {
        raw.extend_from_slice(&value.to_le_bytes());
    }
    match MemoryCellArtifactV1::from_bytes(&raw) {
        Ok(value) => value,
        Err(error) => panic!("valid original artifact: {error:?}"),
    }
}

#[test]
fn typed_forward_preserves_signed_half_rounding_and_bit_order() {
    let model = artifact(
        /*n*/ 1,
        /*h*/ 1,
        /*b*/ 2,
        &[1, 0, 1, -1, 0, 0],
    );
    for (feature, hidden, value) in [
        (-2049, -1, 2),
        (-2048, 0, 3),
        (-2047, 0, 3),
        (2047, 0, 3),
        (2048, 1, 1),
        (4096, 1, 1),
    ] {
        let original = [feature];
        assert_eq!(
            model.predict_q12(&original),
            Ok(MemoryCellReadoutV1 {
                value,
                logits_q24: vec![hidden, -hidden]
            })
        );
        assert_eq!(original, [feature]);
    }
}

#[test]
fn original_maximum_shape_fits_the_existing_native_buffer_limit() {
    let count = (512 + 1) * 1024 + (1024 + 1) * 32;
    let model = artifact(
        /*n*/ 512,
        /*h*/ 1024,
        /*b*/ 32,
        &vec![0; count],
    );
    assert_eq!(
        model.predict_q12(&[0; 512]),
        Ok(MemoryCellReadoutV1 {
            value: u32::MAX,
            logits_q24: vec![0; 32]
        })
    );
    assert_eq!(512 * 1024 * 2, 1_048_576);
    assert_eq!(transient_buffer_bytes(&model), 8_200);
    let mut features = [0_i16; 512];
    assert_eq!(
        predict_owned(&model, &mut features, |_| 0),
        model.predict_q12(&[0; 512])
    );
    assert_eq!(features, [0; 512]);
}

#[test]
fn malformed_features_are_refused_before_native_execution() {
    let model = artifact(/*n*/ 1, /*h*/ 1, /*b*/ 1, &[1, 0, 1, 0]);
    let calls = Cell::new(0);
    for mut features in [vec![], vec![0, 0], vec![-4097], vec![4097]] {
        let result = predict_with(
            &model,
            &mut features,
            |_| 0,
            |_, _, _| {
                calls.set(calls.get() + 1);
                Err(NativeAbiError::InvalidRequest)
            },
            |_, _| {
                calls.set(calls.get() + 1);
                Err(NativeAbiError::InvalidRequest)
            },
            |_, _, _| {
                calls.set(calls.get() + 1);
                Err(NativeAbiError::InvalidRequest)
            },
        );
        assert_eq!(result, Err(MemoryCellModelError::InvalidInput));
    }
    assert_eq!(calls.get(), 0);
}

#[test]
fn native_invocation_failure_never_falls_back_to_the_rust_algorithm() {
    let model = artifact(
        /*n*/ 1,
        /*h*/ 1,
        /*b*/ 2,
        &[1, 0, 1, -1, 0, 0],
    );
    for failed_phase in 0..3 {
        let calls = Cell::new(0);
        let result = predict_with(
            &model,
            &mut [2048],
            |_| 2048,
            |s, o, w| {
                calls.set(calls.get() + 1);
                if failed_phase == 0 {
                    Err(NativeAbiError::InvalidResult(u64::MAX))
                } else {
                    codex_utils_hia_native::memory_cell_q12_dot(s, o, w)
                }
            },
            |s, o| {
                calls.set(calls.get() + 1);
                if failed_phase == 1 {
                    Err(NativeAbiError::InvalidResult(u64::MAX))
                } else {
                    codex_utils_hia_native::memory_cell_q12_clip(s, o)
                }
            },
            |s, o, w| {
                calls.set(calls.get() + 1);
                if failed_phase == 2 {
                    Err(NativeAbiError::InvalidResult(u64::MAX))
                } else {
                    codex_utils_hia_native::memory_cell_q12_logits(s, o, w)
                }
            },
        );
        assert_eq!(result, Err(MemoryCellModelError::NativeBoundary));
        assert_eq!(calls.get(), failed_phase + 1);
    }
}

#[test]
fn altered_native_reply_or_input_prefix_is_never_published_as_a_readout() {
    let model = artifact(
        /*n*/ 1,
        /*h*/ 1,
        /*b*/ 2,
        &[1, 0, 1, -1, 0, 0],
    );
    for mutation in 0..13 {
        let result = predict_with(
            &model,
            &mut [2048],
            |_| 2048,
            |s, o, w| {
                let written = codex_utils_hia_native::memory_cell_q12_dot(s, o, w)?;
                match mutation {
                    0 => return Ok(written - 1),
                    1 => w[0] = 2047,
                    2 => o[0] = 0,
                    3 => o[1] = 1,
                    _ => {}
                }
                Ok(written)
            },
            |s, o| {
                let written = codex_utils_hia_native::memory_cell_q12_clip(s, o)?;
                match mutation {
                    4 => return Ok(written - 1),
                    5 => o[0] = 4097,
                    6 => o[1] = 0,
                    _ => {}
                }
                Ok(written)
            },
            |s, o, w| {
                let written = codex_utils_hia_native::memory_cell_q12_logits(s, o, w)?;
                match mutation {
                    7 => return Ok(written - 1),
                    8 => w[0] = 2,
                    9 => w[1] ^= 1,
                    10 => w[1] = -1,
                    11 => o[0] = i64::MAX,
                    12 => o[0] = -o[0],
                    _ => {}
                }
                Ok(written)
            },
        );
        assert_eq!(
            result,
            Err(MemoryCellModelError::NativeBoundary),
            "mutation {mutation}"
        );
    }
}
