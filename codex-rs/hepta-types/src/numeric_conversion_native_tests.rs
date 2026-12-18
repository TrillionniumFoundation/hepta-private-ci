use super::rescale_with;
use crate::Digest32;
use crate::NumericConversionError;
use crate::NumericErrorBoundV1;
use crate::NumericProfileV1;
use crate::NumericSignalSchemaV1;
use crate::NumericSignalV1;
use crate::SignalUnitV1;
use crate::rescale_signal;
use codex_utils_hia_native::NativeAbiError;
use codex_utils_hia_native::NativeBuffer;

fn signal(profile: NumericProfileV1, values: Vec<i64>) -> NumericSignalV1 {
    NumericSignalV1 {
        schema: NumericSignalSchemaV1 {
            profile,
            unit: SignalUnitV1::Dimensionless,
            shape: vec![values.len()],
            minimum_raw: i64::MIN,
            maximum_raw: i64::MAX,
            normalization_digest: Digest32::of_bytes(b"native-numeric-test-normalization"),
        },
        values,
    }
}

#[test]
fn first_element_semantic_error_and_full_source_precheck_keep_their_order() {
    let mut source = signal(NumericProfileV1::HnmfPpmTowardZero, vec![1, i64::MAX]);
    let mut target = NumericSignalSchemaV1 {
        profile: NumericProfileV1::SignedQ32NearestTiesEven,
        ..source.schema.clone()
    };
    target.minimum_raw = -1;
    target.maximum_raw = 1;
    assert_eq!(
        rescale_signal(&source, &target),
        Err(NumericConversionError::OutOfRange)
    );
    source.values.swap(0, 1);
    assert_eq!(
        rescale_signal(&source, &target),
        Err(NumericConversionError::Overflow)
    );
    source.values[1] = -101;
    source.schema.minimum_raw = -100;
    assert_eq!(
        rescale_signal(&source, &target),
        Err(NumericConversionError::OutOfRange)
    );
}

#[test]
fn maximum_vector_keeps_signed_endpoints_and_the_unreduced_q32_denominator() {
    let source = signal(
        NumericProfileV1::SignedQ32NearestTiesEven,
        (0..4096)
            .map(|index| if index % 2 == 0 { i64::MIN } else { i64::MAX })
            .collect(),
    );
    let (output, receipt) = rescale_signal(&source, &source.schema)
        .unwrap_or_else(|error| panic!("native maximum-vector conversion failed: {error}"));
    assert_eq!(
        (output, receipt.absolute_error_bound),
        (
            source,
            NumericErrorBoundV1 {
                numerator: 0,
                denominator: 1_u128 << 64
            }
        )
    );
}

#[test]
fn every_abi_error_is_native_boundary_without_a_rust_conversion_fallback() {
    let source = signal(NumericProfileV1::SignedQ32NearestTiesEven, vec![1]);
    for error in [
        NativeAbiError::InvalidRequest,
        NativeAbiError::InsufficientBuffer,
        NativeAbiError::InvalidResult(u64::MAX),
        NativeAbiError::BufferTooLarge {
            buffer: NativeBuffer::Source,
            actual: usize::MAX,
        },
    ] {
        assert_eq!(
            rescale_with(&source, &source.schema, |_, _, _| Err(error)),
            Err(NumericConversionError::NativeBoundary)
        );
    }
}

#[test]
fn malformed_success_headers_and_out_of_range_results_are_native_boundary() {
    let source = signal(NumericProfileV1::SignedQ32NearestTiesEven, vec![1]);
    let mut target = source.schema.clone();
    target.minimum_raw = 0;
    target.maximum_raw = 1;
    for (offset, value) in [
        (0, 2_u64),
        (8, 3),
        (16, 2),
        (24, 0),
        (32, 1_u64 << 32),
        (40, 2),
    ] {
        let result = rescale_with(&source, &target, |frame, output, workspace| {
            let written = codex_utils_hia_native::numeric_rescale(frame, output, workspace)?;
            output[offset..offset + 8].copy_from_slice(&value.to_le_bytes());
            Ok(written)
        });
        assert_eq!(result, Err(NumericConversionError::NativeBoundary));
    }
}

#[test]
fn malformed_semantic_error_headers_do_not_turn_into_original_errors() {
    let source = signal(NumericProfileV1::HnmfPpmTowardZero, vec![i64::MAX]);
    let target = NumericSignalSchemaV1 {
        profile: NumericProfileV1::SignedQ32NearestTiesEven,
        ..source.schema.clone()
    };
    for (offset, value) in [(16, 1_u64), (24, 1), (32, 1)] {
        let result = rescale_with(&source, &target, |frame, output, workspace| {
            let written = codex_utils_hia_native::numeric_rescale(frame, output, workspace)?;
            output[offset..offset + 8].copy_from_slice(&value.to_le_bytes());
            Ok(written)
        });
        assert_eq!(result, Err(NumericConversionError::NativeBoundary));
    }
}

#[test]
fn invalid_native_lengths_reject_without_decoding_partial_values() {
    let source = signal(NumericProfileV1::SignedQ32NearestTiesEven, vec![1]);
    for length in [0, 39, 41, 49, u32::MAX] {
        assert_eq!(
            rescale_with(&source, &source.schema, |_, _, _| Ok(length)),
            Err(NumericConversionError::NativeBoundary)
        );
    }
}
