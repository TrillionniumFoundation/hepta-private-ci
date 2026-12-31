use pretty_assertions::assert_eq;

use super::HcsnPenTaskResultErrorV1;
use super::HcsnPenTaskResultV1;
use crate::Sha256Digest;

fn result() -> HcsnPenTaskResultV1 {
    let mut output = [0_u8; 42];
    for index in 0..10 {
        let value = (index as f32 - 5.0) * 0.25;
        output[index * 4..index * 4 + 4].copy_from_slice(&value.to_le_bytes());
    }
    output[40..].copy_from_slice(&17_u16.to_le_bytes());
    HcsnPenTaskResultV1 {
        network: [1; 32],
        parameters: [2; 32],
        task_id: [3; 32],
        artifact_id_sha256: [4; 32],
        model_sha256: [5; 32],
        manifest_sha256: [6; 32],
        input_sha256: [7; 32],
        output,
    }
}

#[test]
fn canonical_wire_matches_independently_encoded_vector() -> Result<(), HcsnPenTaskResultErrorV1> {
    // Python struct.pack('<f', (i - 5) * .25), i=0..9; '<H' for encoding/count.
    // Retaining the complete independent vector detects field order and endian
    // changes that a round-trip through one implementation would not catch.
    let expected_hex = concat!(
        "484350454e523031",
        "0101010101010101010101010101010101010101010101010101010101010101",
        "0202020202020202020202020202020202020202020202020202020202020202",
        "0303030303030303030303030303030303030303030303030303030303030303",
        "0404040404040404040404040404040404040404040404040404040404040404",
        "0505050505050505050505050505050505050505050505050505050505050505",
        "0606060606060606060606060606060606060606060606060606060606060606",
        "0707070707070707070707070707070707070707070707070707070707070707",
        "01000000a0bf000080bf000040bf000000bf000080be000000000000803e",
        "0000003f0000403f0000803f1100",
    );
    let expected: Vec<u8> = expected_hex
        .as_bytes()
        .chunks_exact(2)
        .map(|pair| {
            let text = std::str::from_utf8(pair).expect("ASCII vector");
            u8::from_str_radix(text, 16).expect("hexadecimal vector")
        })
        .collect();
    let value = result();
    assert_eq!(value.encode()?.as_slice(), expected.as_slice());
    assert_eq!(HcsnPenTaskResultV1::decode(&expected)?, value);
    assert_eq!(
        value.commitment()?.as_str(),
        "9670c44e959b44fd20b16894e9dc03d55617e1837628651c13875ea526fb7eaa"
    );
    Ok(())
}

#[test]
fn same_numeric_output_retains_every_context_field() -> Result<(), HcsnPenTaskResultErrorV1> {
    let original = result();
    let original_wire = original.encode()?;
    let original_commitment = original.commitment()?;
    let raw_commitment = Sha256Digest::for_bytes(&original.output);
    for offset in [8, 40, 72, 104, 136, 168, 200] {
        let mut wire = original_wire;
        wire[offset] ^= 1;
        let changed = HcsnPenTaskResultV1::decode(&wire)?;
        assert_eq!(changed.encode()?, wire);
        assert_eq!(Sha256Digest::for_bytes(&changed.output), raw_commitment);
        assert_ne!(changed.commitment()?, original_commitment);
    }
    Ok(())
}

#[test]
fn unknown_or_incomplete_representation_is_rejected() -> Result<(), HcsnPenTaskResultErrorV1> {
    let wire = result().encode()?;
    for end in 0..wire.len() {
        assert_eq!(
            HcsnPenTaskResultV1::decode(&wire[..end]),
            Err(HcsnPenTaskResultErrorV1::Length)
        );
    }
    let mut extended = wire.to_vec();
    extended.push(0);
    assert_eq!(
        HcsnPenTaskResultV1::decode(&extended),
        Err(HcsnPenTaskResultErrorV1::Length)
    );
    let mut wrong_schema = wire;
    wrong_schema[7] = b'2';
    assert_eq!(
        HcsnPenTaskResultV1::decode(&wrong_schema),
        Err(HcsnPenTaskResultErrorV1::Schema)
    );
    let mut wrong_encoding = wire;
    wrong_encoding[232] = 2;
    assert_eq!(
        HcsnPenTaskResultV1::decode(&wrong_encoding),
        Err(HcsnPenTaskResultErrorV1::OutputEncoding)
    );
    Ok(())
}

#[test]
fn non_finite_outputs_are_rejected_by_both_directions() -> Result<(), HcsnPenTaskResultErrorV1> {
    let wire = result().encode()?;
    for index in 0..10 {
        for value in [f32::NAN, f32::INFINITY, f32::NEG_INFINITY] {
            let mut changed = result();
            changed.output[index * 4..index * 4 + 4].copy_from_slice(&value.to_le_bytes());
            let expected = HcsnPenTaskResultErrorV1::NonFiniteLogit(index);
            assert_eq!(changed.encode(), Err(expected));
            assert_eq!(changed.commitment(), Err(expected));
            let mut incoming = wire;
            incoming[234 + index * 4..238 + index * 4].copy_from_slice(&value.to_le_bytes());
            assert_eq!(HcsnPenTaskResultV1::decode(&incoming), Err(expected));
        }
    }
    Ok(())
}

#[test]
fn finite_output_and_spike_count_are_preserved_bit_for_bit() -> Result<(), HcsnPenTaskResultErrorV1>
{
    let mut value = result();
    for (index, bits) in [0x8000_0000_u32, 1, 0x7f7f_ffff, 0xff7f_ffff]
        .into_iter()
        .enumerate()
    {
        value.output[index * 4..index * 4 + 4].copy_from_slice(&bits.to_le_bytes());
    }
    value.output[40..].copy_from_slice(&u16::MAX.to_le_bytes());
    let decoded = HcsnPenTaskResultV1::decode(&value.encode()?)?;
    assert_eq!(decoded, value);
    Ok(())
}
