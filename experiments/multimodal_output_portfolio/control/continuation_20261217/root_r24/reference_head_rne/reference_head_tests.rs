// Copyright 2026 TrillionniumFoundation
// SPDX-License-Identifier: Apache-2.0
// Standalone standard-library-only qualification candidate. Not yet executed.
#[path = "reference_head.rs"]
mod head;

use head::Error;
use head::OUTPUTS;
use head::PARAMETER_BYTES;
use head::REQUEST_BYTES;
use head::RESPONSE_BYTES;
use head::WIDTH;

const PARAMETERS: &[u8] = include_bytes!("THETA0_IMAGE_HEAD.f32");
const PRIMITIVES: &str = include_str!("PRIMITIVES.tsv");
const ACTIVATIONS: &str = include_str!("ACTIVATIONS.tsv");
const EXPECTED: [&[u8]; 4] = [
    include_bytes!("HEAD_ZERO_MINUS.bin"),
    include_bytes!("HEAD_ZERO_ZERO.bin"),
    include_bytes!("HEAD_ZERO_PLUS.bin"),
    include_bytes!("HEAD_ALTERNATING_PLUS.bin"),
];

fn word(s: &str) -> u32 {
    u32::from_str_radix(s, 16).expect("fixture hexadecimal word")
}

fn expected(s: &str) -> Result<u32, Error> {
    match s {
        "!NonFinite" => Err(Error::NonFinite),
        "!Overflow" => Err(Error::Overflow),
        "!DivisionByZero" => Err(Error::DivisionByZero),
        "!OutOfDomain" => Err(Error::OutOfDomain),
        _ => Ok(word(s)),
    }
}

fn request(h: [u32; WIDTH], sigma: i32) -> [u8; REQUEST_BYTES] {
    let mut out = [0_u8; REQUEST_BYTES];
    out[..4].copy_from_slice(b"HRF1");
    out[4..8].copy_from_slice(&sigma.to_le_bytes());
    for (index, value) in h.iter().enumerate() {
        out[8 + index * 4..12 + index * 4].copy_from_slice(&value.to_le_bytes());
    }
    out
}

#[test]
fn exact_primitive_oracle_fixtures() {
    let mut count = 0;
    for (line, text) in PRIMITIVES.lines().enumerate() {
        let fields: Vec<_> = text.split('\t').collect();
        assert_eq!(fields.len(), 4, "primitive line {line}");
        let a = word(fields[1]);
        let b = word(fields[2]);
        let result = match fields[0] {
            "add" => head::add_bits(a, b),
            "mul" => head::mul_bits(a, b),
            "div" => head::div_bits(a, b),
            _ => panic!("unknown fixture operation"),
        };
        assert_eq!(result, expected(fields[3]), "primitive line {line}");
        count += 1;
    }
    assert_eq!(count, 2580);
}

#[test]
fn exact_activation_oracle_and_domain_fixtures() {
    let mut count = 0;
    for (line, text) in ACTIVATIONS.lines().enumerate() {
        let fields: Vec<_> = text.split('\t').collect();
        assert_eq!(fields.len(), 2, "activation line {line}");
        assert_eq!(
            head::rational_tanh_bits(word(fields[0])),
            expected(fields[1]),
            "activation line {line}"
        );
        count += 1;
    }
    assert_eq!(count, 583);
}

#[test]
fn operation_order_and_fma_are_observable() {
    let mut weights = [0_u32; WIDTH];
    weights[..3].copy_from_slice(&[0x3e80_0000, 0x3280_0000, 0xbe80_0000]);
    let inputs = [0x3f80_0000; WIDTH];
    let sum = head::affine16_bits(&weights, &inputs, 0).unwrap();
    assert_eq!(sum, 0);
    assert_ne!(sum, 0x3280_0000); // exact / widened sum then one rounding
    let product = head::mul_bits(0x3e80_0001, 0x3f7f_fffe).unwrap();
    let separate = head::add_bits(product, 0xbe80_0000).unwrap();
    assert_eq!(separate, 0);
    assert_ne!(separate, 0xa780_0000); // one fused rounding of exact product+bias
}

#[test]
fn actual_fixed_head_matches_all_four_complete_oracles() {
    assert_eq!(PARAMETERS.len(), PARAMETER_BYTES);
    assert_eq!(OUTPUTS, 3072);
    assert_eq!(head::PROFILE, "hepta.head-rational-rne-binary32.v1");
    let alternating = std::array::from_fn(|i| if i % 2 == 0 { 0x3f80_0000 } else { 0xbf80_0000 });
    let cases = [
        ([0_u32; WIDTH], -1),
        ([0_u32; WIDTH], 0),
        ([0_u32; WIDTH], 1),
        (alternating, 1),
    ];
    for (index, (h, sigma)) in cases.into_iter().enumerate() {
        let mut actual = [0xa5_u8; RESPONSE_BYTES];
        head::run_bytes(PARAMETERS, &request(h, sigma), &mut actual).unwrap();
        assert_eq!(EXPECTED[index].len(), RESPONSE_BYTES);
        std::fs::write(format!("actual-head-{index}.bin"), &actual)
            .expect("write complete actual head response");
        assert_eq!(
            actual.as_slice(),
            EXPECTED[index],
            "complete head vector {index}"
        );
    }
}

#[test]
fn validation_and_late_failure_leave_response_unchanged() {
    let valid = request([0_u32; WIDTH], 0);
    let mut response = [0xa5_u8; RESPONSE_BYTES];
    let sentinel = response;
    assert_eq!(
        head::run_bytes(&PARAMETERS[..PARAMETER_BYTES - 1], &valid, &mut response),
        Err(Error::Shape)
    );
    assert_eq!(response, sentinel);
    assert_eq!(
        head::run_bytes(PARAMETERS, &valid[..REQUEST_BYTES - 1], &mut response),
        Err(Error::Shape)
    );
    assert_eq!(response, sentinel);
    assert_eq!(
        head::run_bytes(PARAMETERS, &valid, &mut response[..RESPONSE_BYTES - 1]),
        Err(Error::Shape)
    );
    assert_eq!(response, sentinel);
    let mut wrong_magic = valid;
    wrong_magic[0] = b'X';
    assert_eq!(
        head::run_bytes(PARAMETERS, &wrong_magic, &mut response),
        Err(Error::InvalidRequest)
    );
    assert_eq!(response, sentinel);
    assert_eq!(
        head::run_bytes(PARAMETERS, &request([0; WIDTH], 2), &mut response),
        Err(Error::InvalidRequest)
    );
    assert_eq!(response, sentinel);
    let mut h = [0_u32; WIDTH];
    h[7] = 0x7f80_0000;
    assert_eq!(
        head::run_bytes(PARAMETERS, &request(h, 0), &mut response),
        Err(Error::NonFinite)
    );
    assert_eq!(response, sentinel);
    h[7] = 0x3f80_0001;
    assert_eq!(
        head::run_bytes(PARAMETERS, &request(h, 0), &mut response),
        Err(Error::OutOfDomain)
    );
    assert_eq!(response, sentinel);
    let mut changed = PARAMETERS.to_vec();
    changed[..4].copy_from_slice(&0x7fc0_0001_u32.to_le_bytes());
    assert_eq!(
        head::run_bytes(&changed, &valid, &mut response),
        Err(Error::NonFinite)
    );
    assert_eq!(response, sentinel);
    changed[..4].copy_from_slice(&0x4080_0001_u32.to_le_bytes());
    assert_eq!(
        head::run_bytes(&changed, &valid, &mut response),
        Err(Error::ParameterRange)
    );
    assert_eq!(response, sentinel);
    changed.copy_from_slice(PARAMETERS);
    changed[PARAMETER_BYTES - 4..].copy_from_slice(&0x4080_0000_u32.to_le_bytes());
    assert_eq!(
        head::run_bytes(&changed, &valid, &mut response),
        Err(Error::OutOfDomain)
    );
    assert_eq!(response, sentinel);
}
