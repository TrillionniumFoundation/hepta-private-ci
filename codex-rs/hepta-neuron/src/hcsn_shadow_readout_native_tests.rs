use super::OUTPUT_SENTINEL;
use super::ReadoutError;
use super::affine_with;
use codex_utils_hia_native::NativeAbiError;
use codex_utils_hia_native::NativeBuffer;
use std::cell::Cell;

#[test]
fn serializes_all_seven_values_in_original_order_and_preserves_signed_zero() {
    let weights = [1.0, -2.0, 3.0, -4.0, 5.0, -6.0, 7.0];
    let values = [-0.0, 1.0, 2.0, 3.0, 4.0, 5.0, 6.0];
    let observed = Cell::new(0);
    let result = affine_with(-0.0, weights, values, |source, output, workspace| {
        observed.set(observed.get() + 1);
        assert_eq!(source.len(), 128);
        assert_eq!(output, OUTPUT_SENTINEL);
        assert_eq!(workspace, [0; 2176]);
        let words: Vec<_> = source
            .chunks_exact(8)
            .map(|part| u64::from_le_bytes(part.try_into().unwrap()))
            .collect();
        let expected: Vec<_> = std::iter::once(2)
            .chain(
                std::iter::once(-0.0)
                    .chain(weights)
                    .chain(values)
                    .map(f64::to_bits),
            )
            .collect();
        assert_eq!(words, expected);
        output.copy_from_slice(&(-0.0f64).to_bits().to_le_bytes());
        Ok(8)
    });
    assert_eq!(observed.get(), 1);
    assert_eq!(result.unwrap().to_bits(), (-0.0f64).to_bits());
}

#[test]
fn preserves_only_the_exact_nonfinite_status_with_untouched_reply() {
    assert_eq!(
        affine_with(0.0, [0.0; 7], [0.0; 7], |_, _, _| {
            Err(NativeAbiError::InvalidResult(0xffff_fffc))
        }),
        Err(ReadoutError::NonFinite)
    );
    assert_eq!(
        affine_with(0.0, [0.0; 7], [0.0; 7], |_, output, _| {
            output[0] ^= 1;
            Err(NativeAbiError::InvalidResult(0xffff_fffc))
        }),
        Err(ReadoutError::NativeBoundary)
    );
}

#[test]
fn refuses_every_short_or_unknown_transport_result_without_fallback() {
    for result in [
        Ok(0),
        Ok(7),
        Ok(9),
        Ok(u32::MAX),
        Err(NativeAbiError::InvalidRequest),
        Err(NativeAbiError::InsufficientBuffer),
        Err(NativeAbiError::InvalidResult(0xffff_fffd)),
        Err(NativeAbiError::InvalidResult(u64::MAX)),
        Err(NativeAbiError::BufferTooLarge {
            buffer: NativeBuffer::Workspace,
            actual: 1_048_577,
        }),
    ] {
        let observed = Cell::new(0);
        assert_eq!(
            affine_with(1.0, [1.0; 7], [1.0; 7], |_, _, _| {
                observed.set(observed.get() + 1);
                result
            }),
            Err(ReadoutError::NativeBoundary)
        );
        assert_eq!(observed.get(), 1);
    }
}

#[test]
fn refuses_nonfinite_or_unwritten_success_reply() {
    for bits in [
        f64::NAN.to_bits(),
        f64::INFINITY.to_bits(),
        f64::NEG_INFINITY.to_bits(),
        u64::MAX,
    ] {
        assert_eq!(
            affine_with(0.0, [0.0; 7], [0.0; 7], |_, output, _| {
                output.copy_from_slice(&bits.to_le_bytes());
                Ok(8)
            }),
            Err(ReadoutError::NativeBoundary)
        );
    }
    assert_eq!(
        affine_with(0.0, [0.0; 7], [0.0; 7], |_, _, _| Ok(8)),
        Err(ReadoutError::NativeBoundary)
    );
}

#[test]
fn accepts_exact_finite_subnormal_and_normal_reply_bits() {
    for bits in [
        0,
        1,
        0x000f_ffff_ffff_ffff,
        0x0010_0000_0000_0000,
        0x7fef_ffff_ffff_ffff,
        0x8000_0000_0000_0001,
    ] {
        let value = affine_with(0.0, [0.0; 7], [0.0; 7], |_, output, _| {
            output.copy_from_slice(&u64::to_le_bytes(bits));
            Ok(8)
        })
        .unwrap();
        assert_eq!(value.to_bits(), bits);
    }
}
