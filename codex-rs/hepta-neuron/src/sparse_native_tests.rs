use super::*;
use super::super::sparse_tick;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_utils_hia_native::NativeBuffer;
use pretty_assertions::assert_eq;

fn fixture() -> (SparseConfig, SparseTick, SparseCheckpoint) {
    let config = SparseConfig {
        model_digest: Digest32::of_bytes(b"native-head"),
        normalization_digest: Digest32::of_bytes(b"native-normalization"),
        generation: Generation::new(/*value*/ 1).expect("valid generation"),
        width: 5,
        top_k: 1,
        temporal_decay_q24: Q / 2,
        inhibition_gain_q24: Q,
        inhibition: vec![],
        activity_decay_q24: 0,
        target_activity_q24: Q / 8,
        threshold_rate_q24: Q / 8,
        threshold_min_q24: -Q,
        threshold_max_q24: Q,
        eligibility_decay_q24: Q / 2,
    };
    let tick = SparseTick {
        scope_digest: Digest32::of_bytes(b"native-scope"),
        objective_digest: Digest32::of_bytes(b"native-objective"),
        ndu_digest: Digest32::of_bytes(b"native-ndu"),
        body_digest: Digest32::of_bytes(b"native-body"),
        input_digest: Digest32::of_bytes(b"native-features"),
        sequence: 1,
        monotonic_micros: 1,
        drive_q24: vec![Q, 0, 0, 0, 0],
        prediction_q24: vec![0; 5],
    };
    let (checkpoint, _) = sparse_tick(&config, &tick, /*previous*/ None)
        .expect("native fixture");
    (config, tick, checkpoint)
}

fn put(output: &mut [u8], offset: usize, value: u64) {
    output[offset..offset + 8].copy_from_slice(&value.to_le_bytes());
}

#[test]
fn all_native_failures_leave_the_successor_unchanged() {
    let (config, tick, checkpoint) = fixture();
    for error in [
        NativeAbiError::InvalidRequest,
        NativeAbiError::InsufficientBuffer,
        NativeAbiError::InvalidResult(u64::MAX),
        NativeAbiError::BufferTooLarge {
            buffer: NativeBuffer::Source,
            actual: 1_048_577,
        },
    ] {
        let mut next = checkpoint.clone();
        let result = compute_with(
            &config,
            &tick,
            /*previous*/ None,
            &mut next,
            |_, output, workspace| {
                output.fill(0);
                workspace.fill(0);
                Err(error)
            },
        );
        assert!(matches!(result, Err(SparseError::NativeBoundary)));
        assert_eq!(next, checkpoint);
    }
}

#[test]
fn malformed_reply_headers_and_vectors_do_not_publish_partial_state() {
    let (config, tick, checkpoint) = fixture();
    for (offset, value) in [
        (0, 0),
        (8, 6),
        (16, 13),
        (24, 1_000_001),
        (24, 0),
        (32, (2 * H + 1) as u64),
        (40, (H + 1) as u64),
        (48, (H + 1) as u64),
        (56, (Q + 1) as u64),
        (64, (Q + 1) as u64),
        (72, (ELIGIBILITY_L1 + 1) as u64),
        (72, i64::MIN as u64),
    ] {
        let mut next = checkpoint.clone();
        let result = compute_with(
            &config,
            &tick,
            /*previous*/ None,
            &mut next,
            |source, output, workspace| {
                let written = codex_utils_hia_native::neuron_sparse(source, output, workspace)?;
                put(output, offset, value);
                Ok(written)
            },
        );
        assert!(matches!(result, Err(SparseError::NativeBoundary)));
        assert_eq!(next, checkpoint);
    }
}

#[test]
fn incorrect_lengths_cannot_publish_a_successor() {
    let (config, tick, checkpoint) = fixture();
    for written in [0, 39, 239, 241, u32::MAX] {
        let mut next = checkpoint.clone();
        let result = compute_with(
            &config,
            &tick,
            /*previous*/ None,
            &mut next,
            |_, _, _| Ok(written),
        );
        assert!(matches!(result, Err(SparseError::NativeBoundary)));
        assert_eq!(next, checkpoint);
    }
}

#[test]
fn aggregate_sparse_and_eligibility_bounds_are_checked_before_state_publication() {
    let (config, tick, checkpoint) = fixture();
    for change_eligibility in [false, true] {
        let mut next = checkpoint.clone();
        let result = compute_with(
            &config,
            &tick,
            /*previous*/ None,
            &mut next,
            |source, output, workspace| {
                let written = codex_utils_hia_native::neuron_sparse(source, output, workspace)?;
                if change_eligibility {
                    put(output, /*offset*/ 72, ELIGIBILITY_L1 as u64);
                    put(output, /*offset*/ 112, ELIGIBILITY_L1 as u64);
                } else {
                    put(output, /*offset*/ 88, /*value*/ 1);
                    put(output, /*offset*/ 24, /*value*/ 400_000);
                }
                Ok(written)
            },
        );
        assert!(matches!(result, Err(SparseError::NativeBoundary)));
        assert_eq!(next, checkpoint);
    }
}

#[test]
fn incomplete_private_vector_is_rejected_without_native_invocation() {
    let (config, tick, checkpoint) = fixture();
    let mut damaged = checkpoint.clone();
    damaged.eligibility.pop();
    let mut next = checkpoint.clone();
    let result = compute_with(&config, &tick, Some(&damaged), &mut next, |_, _, _| {
        panic!("incomplete frame must not cross the native boundary")
    });
    assert!(matches!(result, Err(SparseError::NativeBoundary)));
    assert_eq!(next, checkpoint);
}
