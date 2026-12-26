use pretty_assertions::assert_eq;

use super::*;
use crate::test_support::FixtureValue;

const FRACTION_CASES: &str = include_str!("../tests/fixtures/hcsn_v3/rn64.vector");
const NATIVE_CASES: &str = include_str!("../tests/fixtures/hcsn_v3/native70.vector");

fn hex(value: &str) -> Vec<u8> {
    value
        .as_bytes()
        .chunks_exact(2)
        .map(|pair| {
            u8::from_str_radix(std::str::from_utf8(pair).fixture("hex ASCII"), 16)
                .fixture("hex byte")
        })
        .collect()
}

// This test adapter models the existing two-buffer HIA ABI. The production
// Rust API returns typed errors and never exposes an output buffer on failure.
fn evaluate_case(line: &str) {
    let fields: Vec<_> = line.split('|').collect();
    let raw = hex(fields[2]);
    let initial_output = hex(fields[3]);
    let expected_status: u64 = fields[4].parse().fixture("expected status");
    let expected_word = u64::from_str_radix(fields[5], 16).fixture("expected word");
    let extent = match fields[1] {
        "f64_add_rne" | "f64_mul_rne" => 16,
        "f64_dot53_rne" => 848,
        other => panic!("unknown fixture function {other}"),
    };
    let (status, word) = if raw.len() != extent || initial_output.len() != 8 {
        (3, 0x7ff8_0000_0000_0003)
    } else {
        let words: Vec<_> = raw
            .chunks_exact(8)
            .map(|chunk| u64::from_le_bytes(chunk.try_into().fixture("word")))
            .collect();
        let value = match fields[1] {
            "f64_add_rne" => add(words[0], words[1]),
            "f64_mul_rne" => multiply(words[0], words[1]),
            "f64_dot53_rne" => dot53(&words[..53], &words[53..]),
            other => panic!("unknown fixture function {other}"),
        };
        match value {
            Ok(word) => (0, word),
            Err(Rn64Error::InvalidInput) => (1, 0x7ff8_0000_0000_0001),
            Err(Rn64Error::Overflow) => (2, 0x7ff8_0000_0000_0002),
        }
    };
    assert_eq!(
        (status, word),
        (expected_status, expected_word),
        "{}",
        fields[0]
    );
    let output = if status == 0 {
        word.to_le_bytes().to_vec()
    } else {
        initial_output.clone()
    };
    let expected_output = if expected_status == 0 {
        expected_word.to_le_bytes().to_vec()
    } else {
        initial_output
    };
    assert_eq!(output, expected_output, "{} output buffer", fields[0]);
}

#[test]
fn independent_fraction_cases_cover_rounding_subnormal_overflow_and_error_order() {
    for line in FRACTION_CASES.lines() {
        evaluate_case(line);
    }
}

#[test]
fn actual_native_drift_and_refusal_observations_match_rust_integer_rn64() {
    for line in NATIVE_CASES.lines() {
        evaluate_case(line);
    }
}
