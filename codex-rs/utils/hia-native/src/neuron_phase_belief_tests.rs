use super::*;

const FIXTURE: &str = include_str!("../fixtures/phase_belief_oracle_v1.tsv");
const TOLERANCE: f64 = 2.0e-11;

fn decode<const N: usize>(text: &str) -> [u8; N] {
    assert!(text.len() == N * 2);
    std::array::from_fn(|index| {
        u8::from_str_radix(&text[index * 2..index * 2 + 2], 16)
            .unwrap_or_else(|_| panic!("invalid frozen fixture hex"))
    })
}

fn values(bytes: &[u8; 72]) -> [f64; 9] {
    std::array::from_fn(|index| {
        let mut value = [0_u8; 8];
        value.copy_from_slice(&bytes[index * 8..index * 8 + 8]);
        f64::from_le_bytes(value)
    })
}

fn first_input() -> [u8; 200] {
    let line = FIXTURE
        .lines()
        .find(|line| !line.starts_with('#'))
        .unwrap_or_else(|| panic!("missing immutable fixture"));
    decode(
        line.split('\t')
            .nth(1)
            .unwrap_or_else(|| panic!("missing input")),
    )
}

#[test]
fn phase_static_179_matches_independent_oracle_and_records_historical_bits() {
    let mut count = 0;
    let mut maximum_error = 0.0_f64;
    let mut changed_words = 0;
    for line in FIXTURE
        .lines()
        .filter(|line| !line.starts_with('#') && !line.is_empty())
    {
        let fields: Vec<_> = line.split('\t').collect();
        assert!(fields.len() == 5);
        let input = decode::<200>(fields[1]);
        let original = input;
        let oracle = values(&decode(fields[2]));
        let historical = decode::<72>(fields[3]);
        let mut output = [0xa5_u8; 72];
        assert!(neuron_phase_belief(&input, &mut output, &mut []) == Ok(72));
        assert!(input == original);
        let actual = values(&output);
        for (index, (&value, &expected)) in actual.iter().zip(&oracle).enumerate() {
            let error = (value - expected).abs();
            assert!(
                value.is_finite() && error <= TOLERANCE,
                "{} word {index}: {value} vs {expected}",
                fields[0]
            );
            maximum_error = maximum_error.max(error);
            changed_words += usize::from(
                output[index * 8..index * 8 + 8] != historical[index * 8..index * 8 + 8],
            );
        }
        let actual_hex: String = output.iter().map(|byte| format!("{byte:02x}")).collect();
        println!(
            "HIA_PHASE_STATIC_CASE\t{}\t{actual_hex}\t{}",
            fields[0], fields[4]
        );
        count += 1;
    }
    assert!(count == 179);
    println!(
        "HIA_PHASE_STATIC_SUMMARY cases={count} maximum_oracle_error={maximum_error:e} historical_changed_words={changed_words} archive_sha256={NEURON_PHASE_BELIEF_ARCHIVE_SHA256}"
    );
}

#[test]
fn phase_static_shape_rejections_preserve_all_borrowed_buffers() {
    let source = first_input();
    let original = source;
    for (input_len, output_len, workspace_len, expected) in [
        (0, 72, 0, NativeAbiError::InvalidRequest),
        (199, 72, 0, NativeAbiError::InvalidRequest),
        (201, 72, 0, NativeAbiError::InvalidRequest),
        (200, 0, 0, NativeAbiError::InsufficientBuffer),
        (200, 71, 0, NativeAbiError::InsufficientBuffer),
        (200, 73, 0, NativeAbiError::InvalidRequest),
        (200, 72, 1, NativeAbiError::InvalidRequest),
        (199, 0, 1, NativeAbiError::InvalidRequest),
    ] {
        let mut input = source.to_vec();
        input.resize(input_len, 0x5a);
        let before = input.clone();
        let mut output = vec![0xa5; output_len];
        let mut workspace = vec![0x5a; workspace_len];
        assert!(neuron_phase_belief(&input, &mut output, &mut workspace) == Err(expected));
        assert!(input == before && source == original);
        assert!(output == vec![0xa5; output_len]);
        assert!(workspace == vec![0x5a; workspace_len]);
    }
}

#[test]
fn phase_static_domain_rejections_preserve_input_and_output() {
    let source = first_input();
    let cases = [
        (0, f64::NAN.to_bits()),
        (0, f64::INFINITY.to_bits()),
        (0, (-0.0_f64).to_bits()),
        (0, (-0.1_f64).to_bits()),
        (0, 1.0000000000000002_f64.to_bits()),
        (0, 0.5_f64.to_bits()),
        (4, 0),
        (4, u64::from(f32::NAN.to_bits())),
        (4, u64::from(f32::INFINITY.to_bits())),
        (4, u64::from(1.25_f32.to_bits()) | (1_u64 << 32)),
        (4, u64::from(1.0e-6_f32.to_bits() - 1)),
        (4, u64::from(1.0e6_f32.to_bits() + 1)),
        (5, 0),
        (5, u64::from(1.0_f32.to_bits())),
        (5, u64::from(0.38_f32.to_bits()) | (1_u64 << 32)),
        (6, u64::from(0.5_f32.to_bits())),
        (21, 3),
        (22, u64::MAX),
        (23, 1_u64 << 53),
        (24, 1_u64 << 53),
    ];
    for (word, value) in cases {
        let mut input = source;
        input[word * 8..word * 8 + 8].copy_from_slice(&value.to_le_bytes());
        let before = input;
        let mut output = [0xa5; 72];
        assert!(
            neuron_phase_belief(&input, &mut output, &mut [])
                == Err(NativeAbiError::InvalidRequest),
            "word {word}, value {value}"
        );
        assert!(input == before);
        assert!(output == [0xa5; 72]);
    }
    println!("HIA_PHASE_STATIC_DOMAINS rejected_cases={}", cases.len());
}
