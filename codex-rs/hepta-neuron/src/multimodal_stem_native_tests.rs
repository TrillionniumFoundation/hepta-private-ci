use super::super::affine_tests::projector;
use super::*;
use std::panic::AssertUnwindSafe;
use std::panic::catch_unwind;

#[test]
fn actual_entry_runs_each_row_within_the_locked_buffer_limit() {
    for (width, rows) in [(4096, 64), (256, 1024)] {
        let projector = projector(width, vec![0; width * rows], vec![3; rows]);
        let features = vec![1; width];
        let mut calls = 0;
        let output = project_with(&projector, &features, |source, output, workspace| {
            calls += 1;
            assert_eq!(source.len(), 24 + width * 16);
            assert!(source.len() <= 65_560);
            assert_eq!(output.len(), 32);
            assert!(workspace.is_empty());
            codex_utils_hia_native::neuron_multimodal_affine(source, output, workspace)
        });
        assert_eq!(output, Ok(vec![3; rows]));
        assert_eq!(calls, rows);
    }
}

#[test]
fn actual_entry_stops_at_the_first_output_error() {
    let projector = projector(1, vec![0, 1, MAX_MULTIMODAL_Q24_V1, 0], vec![0; 4]);
    let mut calls = 0;
    let output = project_with(
        &projector,
        &[MAX_MULTIMODAL_Q24_V1],
        |source, output, workspace| {
            calls += 1;
            codex_utils_hia_native::neuron_multimodal_affine(source, output, workspace)
        },
    );
    assert!(matches!(
        output,
        Err(MultimodalStemError::OutputRangeViolation { .. })
    ));
    assert_eq!(calls, 3);
}

#[test]
fn malformed_native_replies_never_fall_back() {
    let projector = projector(1, vec![1], vec![0]);
    for fault in 0..7 {
        let mut calls = 0;
        let failed = catch_unwind(AssertUnwindSafe(|| {
            project_with(&projector, &[1], |source, output, workspace| {
                calls += 1;
                let written =
                    codex_utils_hia_native::neuron_multimodal_affine(source, output, workspace)?;
                match fault {
                    0 => return Err(NativeAbiError::InvalidRequest),
                    1 => return Ok(written - 1),
                    2 => output[0..8].copy_from_slice(&2_u64.to_le_bytes()),
                    3 => output[8..16].copy_from_slice(&2_u64.to_le_bytes()),
                    4 => output[16..24].copy_from_slice(&2_u64.to_le_bytes()),
                    5 => output[24..32].copy_from_slice(&(MAX_MULTIMODAL_Q24_V1 + 1).to_le_bytes()),
                    6 => {
                        output[16..24].copy_from_slice(&1_u64.to_le_bytes());
                        output[24..32].copy_from_slice(&1_u64.to_le_bytes());
                    }
                    _ => unreachable!(),
                }
                Ok(written)
            })
        }));
        assert!(
            failed.is_err(),
            "fault {fault} escaped complete reply admission"
        );
        assert_eq!(calls, 1, "fault {fault} retried");
    }
}
