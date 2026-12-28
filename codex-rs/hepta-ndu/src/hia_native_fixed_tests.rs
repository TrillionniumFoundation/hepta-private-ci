use codex_hepta_types::FixedQ32;
use codex_utils_hia_native::NativeAbiError;
use pretty_assertions::assert_eq;

use super::decode;
use super::multiply_with;
use crate::NduError;

fn reply(words: [u64; 3]) -> [u8; 24] {
    let mut output = [0_u8; 24];
    for (index, value) in words.into_iter().enumerate() {
        output[index * 8..(index + 1) * 8].copy_from_slice(&value.to_le_bytes());
    }
    output
}

#[test]
fn forwards_signed_bits_and_decodes_the_full_lower_boundary() {
    let left = FixedQ32::from_raw(-67_280_421_310_721);
    let right = FixedQ32::from_raw(588_790_624_157_696);
    let actual = multiply_with(left, right, |source, output, workspace| {
        let mut expected = Vec::new();
        for bytes in [
            1_u64.to_le_bytes(),
            0_u64.to_le_bytes(),
            left.raw().to_le_bytes(),
            right.raw().to_le_bytes(),
        ] {
            expected.extend_from_slice(&bytes);
        }
        assert_eq!(source, expected);
        assert_eq!(workspace, &mut [0_u8; 0]);
        assert_eq!(output, &[0_u8; 24]);
        output.copy_from_slice(&reply([1, 0, 1_u64 << 63]));
        Ok(24)
    });
    assert_eq!(actual, Ok(FixedQ32::from_raw(i64::MIN)));
}

#[test]
fn rejects_unusable_native_replies_as_existing_arithmetic_error() {
    for (written, words) in [
        (0, [1, 0, 0]),
        (23, [1, 0, 0]),
        (25, [1, 0, 0]),
        (24, [0, 0, 0]),
        (24, [2, 0, 0]),
        (24, [1, 1, 0]),
        (24, [1, 1, 1]),
        (24, [1, 2, 0]),
        (24, [1, u64::MAX, u64::MAX]),
    ] {
        assert_eq!(decode(written, &reply(words)), Err(NduError::Arithmetic));
    }
    let actual = multiply_with(FixedQ32::ZERO, FixedQ32::ZERO, |_, _, _| {
        Err(NativeAbiError::InvalidRequest)
    });
    assert_eq!(actual, Err(NduError::Arithmetic));
}
