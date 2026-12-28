//! Byte-decoding regression from three retained original native109 returns.
//! These tests do not execute an ELF or rerun the 109-case scientific entry.
use super::HiaRiccatiInputV1;
use super::HiaRiccatiReturnedV1;
use super::fixture;
use pretty_assertions::assert_eq;

fn bytes<const N: usize>(text: &str) -> [u8; N] {
    assert_eq!(text.len(), 2 * N);
    let mut result = [0_u8; N];
    for (i, item) in result.iter_mut().enumerate() {
        *item = fixture::checked(u8::from_str_radix(&text[2 * i..2 * i + 2], 16));
    }
    result
}

#[test]
fn original_three_return_frames_decode_exact_signed_values_and_trace() {
    let fixtures = [
        (
            0_u64,
            0_u64,
            0_u64,
            1_u32,
            "00000000000000000000000000000000000000000000000001000000000000005aa55aa55aa55aa55aa55aa55aa55aa55aa55aa55aa55aa55aa55aa55aa55aa55aa55aa55aa55aa55aa55aa55aa55aa55aa55aa55aa55aa55aa55aa55aa55aa55aa55aa55aa55aa5",
            "0000000000000000000000000000000000000000000000000100000000000000000000000000000000000000000000000000000000000100000000000000010000000000000000000000000000000100000000000000010000000000000000000000000000000000",
            [
                0_i128,
                0_i128,
                281474976710656_i128,
                281474976710656_i128,
                0_i128,
                281474976710656_i128,
                281474976710656_i128,
                0_i128,
                0_i128,
            ],
        ),
        (
            8589934592_u64,
            60129542144_u64,
            30064771072_u64,
            7_u32,
            "0000000002000000000000000e000000000000000700000007000000000000005aa55aa55aa55aa55aa55aa55aa55aa55aa55aa55aa55aa55aa55aa55aa55aa55aa55aa55aa55aa55aa55aa55aa55aa55aa55aa55aa55aa55aa55aa55aa55aa55aa55aa55aa55aa5",
            "0000000002000000000000000e00000000000000070000000700000000000000a92a00f8fdffffff5108f4f9feffffff7d12015620080100a41201562008010028000000000000000000000000000000010000000000000001000000000000002700000000000000",
            [
                -8724141399_i128,
                -4396414895_i128,
                290409951597181_i128,
                290409951597220_i128,
                40_i128,
                0_i128,
                1_i128,
                1_i128,
                39_i128,
            ],
        ),
        (
            231928233984_u64,
            1099511627776_u64,
            1099511627776_u64,
            64_u32,
            "00000000360000000000000000010000000000000001000040000000000000005aa55aa55aa55aa55aa55aa55aa55aa55aa55aa55aa55aa55aa55aa55aa55aa55aa55aa55aa55aa55aa55aa55aa55aa55aa55aa55aa55aa55aa55aa55aa55aa55aa55aa55aa55aa5",
            "000000003600000000000000000100000000000000010000400000000000000000000000fcffffff00000000fcffffffdecfe7c33753020003d0e7c33753020028000000000000000000000000000000010000000000000001000000000000002500000000000000",
            [
                -17179869184_i128,
                -17179869184_i128,
                654448928477150_i128,
                654448928477187_i128,
                40_i128,
                0_i128,
                1_i128,
                1_i128,
                37_i128,
            ],
        ),
    ];
    for (u, z_lower, z_upper, mass, original_before, original_after, expected) in fixtures {
        let request = HiaRiccatiInputV1 {
            u,
            z_lower,
            z_upper,
            mass,
        };
        let before = bytes::<104>(original_before);
        let after = bytes::<104>(original_after);
        assert_eq!(fixture::checked(request.encode()), before);
        let actual = fixture::checked(
            HiaRiccatiReturnedV1 {
                request,
                before,
                after,
                status: 0,
            }
            .validate_return(),
        );
        assert_eq!(
            [
                i128::from(actual.lower_q32),
                i128::from(actual.upper_q32),
                i128::from(actual.exp_lower_q48),
                i128::from(actual.exp_upper_q48),
                i128::from(actual.terms),
                i128::from(actual.final_lower_term_q48),
                i128::from(actual.final_upper_term_q48),
                i128::from(actual.tail_q48),
                i128::from(actual.width_q48),
            ],
            expected
        );
    }
}
