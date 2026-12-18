use std::cell::Cell;

use pretty_assertions::assert_eq;

use super::*;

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
    MemoryCellArtifactV1::from_bytes(&raw).expect("valid original artifact")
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
        assert_eq!(
            model.predict_q12(&[feature]),
            Ok(MemoryCellReadoutV1 {
                value,
                logits_q24: vec![hidden, -hidden]
            })
        );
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
    assert_eq!(layout(&model).first_bytes, 1_048_576);
    assert_eq!(layout(&model).workspace_bytes, 283_208);
    assert_eq!(transient_buffer_bytes(&model), 283_496);
}

#[test]
fn malformed_features_are_refused_before_native_execution() {
    let model = artifact(/*n*/ 1, /*h*/ 1, /*b*/ 1, &[1, 0, 1, 0]);
    let calls = Cell::new(0);
    for features in [vec![], vec![0, 0], vec![-4097], vec![4097]] {
        let result = predict_with(&model, &features, |_, _, _| {
            calls.set(calls.get() + 1);
            Err(NativeAbiError::InvalidRequest)
        });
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
    let result = predict_with(&model, &[2048], |_, _, _| {
        Err(NativeAbiError::InvalidResult(u64::MAX))
    });
    assert_eq!(result, Err(MemoryCellModelError::NativeBoundary));
}

fn overwrite(bytes: &mut [u8], index: usize, value: u64) {
    bytes[index * 8..(index + 1) * 8].copy_from_slice(&value.to_le_bytes());
}

#[test]
fn altered_native_reply_or_input_prefix_is_never_published_as_a_readout() {
    let model = artifact(
        /*n*/ 1,
        /*h*/ 1,
        /*b*/ 2,
        &[1, 0, 1, -1, 0, 0],
    );
    let shape = layout(&model);
    for mutation in 0..18 {
        let result = predict_with(&model, &[2048], |source, output, workspace| {
            let written = codex_utils_hia_native::memory_cell_q12(source, output, workspace)?;
            match mutation {
                0 => return Ok(written - 1),
                1 => overwrite(output, /*index*/ 0, /*value*/ 2),
                2 => overwrite(output, /*index*/ 1, /*value*/ 3),
                3 => overwrite(output, /*index*/ 2, /*value*/ 2),
                4 => overwrite(output, /*index*/ 2, /*value*/ 1 << 32),
                5 => overwrite(output, /*index*/ 3, /*value*/ 1),
                6 => overwrite(output, /*index*/ 4, /*value*/ i64::MIN as u64),
                7 => overwrite(workspace, /*index*/ 0, /*value*/ 0),
                8 => overwrite(workspace, /*index*/ 8, /*value*/ 0),
                9 => overwrite(workspace, /*index*/ 9, /*value*/ 1),
                10 => overwrite(workspace, shape.prefix_words, 4097),
                11 => overwrite(workspace, shape.prefix_words + 1, 4095),
                12 => overwrite(workspace, shape.prefix_words + 2, 0),
                13 => overwrite(output, /*index*/ 4, /*value*/ 0),
                14 => return Ok(u32::MAX),
                15 => overwrite(workspace, /*index*/ 10, /*value*/ 0),
                16 => overwrite(output, /*index*/ 1, /*value*/ 0),
                17 => {
                    overwrite(output, /*index*/ 4, /*value*/ u64::MAX);
                    overwrite(workspace, shape.prefix_words + 2, u64::MAX);
                }
                _ => unreachable!(),
            }
            Ok(written)
        });
        assert_eq!(
            result,
            Err(MemoryCellModelError::NativeBoundary),
            "mutation {mutation}"
        );
    }
}
