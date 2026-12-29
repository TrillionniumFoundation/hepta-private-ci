use super::MEMORY_FEEDBACK_ERROR_DENOMINATOR_V1;
use super::MEMORY_FEEDBACK_GAIN_KAPPA_Q24_V1;
use super::MemoryFeedbackGainErrorV1 as Error;
use super::MemoryFeedbackGainV1;
use super::trace;
use crate::MemoryCellArtifactV1;
use crate::WeightedGainErrorV1;
use codex_hepta_types::Digest32;

const Q: u32 = 1 << 24;
const S: i16 = 4096;
const LOCAL: [[u32; 5]; 4] = [
    [11316612, 170811, 1120286, 11930877, 3731867],
    [11316612, 205473, 1252426, 11733238, 3702624],
    [11316612, 245937, 1430280, 11502410, 3668249],
    [11316612, 292715, 1660989, 11235433, 3628184],
];

fn bytes(input: u16, hidden: u16, heads: u16, words: &[i16]) -> Vec<u8> {
    let expected =
        usize::from(input + 1) * usize::from(hidden) + usize::from(hidden + 1) * usize::from(heads);
    assert_eq!(words.len(), expected);
    let mut raw = b"HMCELL3\0".to_vec();
    for word in [1, input, hidden, heads] {
        raw.extend_from_slice(&word.to_le_bytes());
    }
    raw.extend_from_slice(&4096_u32.to_le_bytes());
    raw.extend_from_slice(&(words.len() as u32).to_le_bytes());
    for word in words {
        raw.extend_from_slice(&word.to_le_bytes());
    }
    raw
}

fn fixture(input: u16, heads: u16, first: i16, head: i16) -> Vec<u8> {
    let second = usize::from(input + 1);
    let mut words = vec![0_i16; second + 2 * usize::from(heads)];
    words[1] = first;
    for (index, word) in [head, -S, S / 2, -S / 2].into_iter().enumerate() {
        if index < usize::from(heads) {
            words[second + index] = word;
        }
    }
    bytes(input, 1, heads, &words)
}

fn decode(raw: &[u8]) -> MemoryCellArtifactV1 {
    trace::event("decode", "enter", None);
    let result = MemoryCellArtifactV1::from_bytes(raw);
    trace::event("decode", "return", Some(result.is_ok()));
    result.expect("registered complete artifact")
}

fn derive<'a>(
    artifact: &'a MemoryCellArtifactV1,
    coefficients: [[u32; 5]; 4],
    anchor: [i32; 4],
) -> Result<MemoryFeedbackGainV1<'a>, Error> {
    trace::event("derive", "enter", None);
    let result = MemoryFeedbackGainV1::derive(artifact, coefficients, anchor);
    trace::event("derive", "return", Some(result.is_ok()));
    result
}

#[test]
fn e01_actual_four_head_tensor_family() {
    trace::start("E01");
    let artifact = decode(&fixture(8, 4, S, S));
    let gain = derive(&artifact, LOCAL, [0; 4]).expect("registered live profile");
    assert_eq!(gain.vertices_q24().len(), 16);
    assert_eq!(gain.common_profile().weights_q24(), &[u64::from(Q); 8]);
    assert_eq!(
        gain.common_profile().kappa_q24(),
        MEMORY_FEEDBACK_GAIN_KAPPA_Q24_V1
    );
    assert_eq!(
        gain.memory_products()[0],
        [0, u64::from(Q), 0, 0, 0, 0, 0, 0]
    );
    assert_eq!(
        gain.memory_products()[2],
        [0, u64::from(Q / 2), 0, 0, 0, 0, 0, 0]
    );
    assert_eq!(
        gain.memory_noise_sums(),
        &[
            2 * u64::from(Q),
            2 * u64::from(Q),
            u64::from(Q),
            u64::from(Q)
        ]
    );
    for numerator in gain.physical_error_numerators() {
        assert!(*numerator * 4 * u128::from(Q) <= 197 * MEMORY_FEEDBACK_ERROR_DENOMINATOR_V1);
    }
    trace::finish([[1, 1, 1, 0], [1, 1, 1, 0], [1, 1, 1, 0], [16, 16, 16, 0]]);
}

#[test]
fn e02_state_dependent_route_terms_are_present() {
    trace::start("E02");
    let artifact = decode(&fixture(8, 4, S, S));
    let gain = derive(&artifact, LOCAL, [0; 4]).expect("registered live profile");
    // Independent exact expectations: ceil(C/8)+ceil(C/32), not a fixed mixer.
    assert_eq!(
        &gain.vertices_q24()[0][0..8],
        &[0, 1794910, 11316612, 170811, 0, 0, 0, 0]
    );
    assert_eq!(
        &gain.vertices_q24()[0][8..16],
        &[0, 1864200, 0, 11930877, 0, 0, 0, 0]
    );
    assert_eq!(
        &gain.vertices_q24()[1][8..16],
        &[0, 1864200, 0, 0, 0, 11930877, 0, 0]
    );
    assert_eq!(&gain.vertices_q24()[1][16..], &gain.vertices_q24()[0][16..]);
    trace::finish([[1, 1, 1, 0], [1, 1, 1, 0], [1, 1, 1, 0], [16, 16, 16, 0]]);
}

#[test]
fn e03_actual_head_gain_excess_is_refused() {
    trace::start("E03");
    let artifact = decode(&fixture(8, 4, S, S + 1));
    let error = derive(&artifact, LOCAL, [0; 4]).expect_err("actual tensor exceeds gain");
    assert_eq!(
        error,
        Error::TensorGain {
            head: 0,
            sum: u64::from(Q) + 4096
        }
    );
    trace::finish([[1, 1, 1, 0], [1, 1, 0, 1], [0; 4], [0; 4]]);
}

#[test]
fn e04_noise_guard_is_independent_of_gain() {
    trace::start("E04");
    let artifact = decode(&fixture(8, 4, 0, 8193));
    let error = derive(&artifact, LOCAL, [0; 4]).expect_err("zero input gain is not a noise proof");
    assert_eq!(
        error,
        Error::TensorNoise {
            head: 0,
            sum: 2 * u64::from(Q) + 4096
        }
    );
    trace::finish([[1, 1, 1, 0], [1, 1, 0, 1], [0; 4], [0; 4]]);
}

#[test]
fn e05_actual_domain_and_profile_preconditions() {
    trace::start("E05");
    let artifact = decode(&fixture(8, 4, S, S));
    let short_input = decode(&fixture(7, 4, S, S));
    let short_heads = decode(&fixture(8, 3, S, S));
    let mut domain = LOCAL;
    domain[0] = [Q, 0, 1, 0, 0];
    assert_eq!(
        derive(&artifact, domain, [0; 4]).expect_err("invariance"),
        Error::LocalDomain { cell: 0 }
    );
    let mut gain = LOCAL;
    gain[0] = [3 * Q / 4 + 1, 0, 0, 0, 0];
    assert_eq!(
        derive(&artifact, gain, [0; 4]).expect_err("local gain"),
        Error::LocalGain { cell: 0 }
    );
    assert_eq!(
        derive(&artifact, LOCAL, [i32::MIN, 0, 0, 0]).expect_err("anchor"),
        Error::AnchorDomain { head: 0 }
    );
    assert_eq!(
        derive(&short_input, LOCAL, [0; 4]).expect_err("input profile"),
        Error::InputDimension { actual: 7 }
    );
    assert_eq!(
        derive(&short_heads, LOCAL, [0; 4]).expect_err("real output heads"),
        Error::OutputHeads { actual: 3 }
    );
    trace::finish([[3, 3, 3, 0], [5, 5, 0, 5], [0; 4], [0; 4]]);
}

#[test]
fn e06_result_binds_immutable_actual_inputs() {
    trace::start("E06");
    let mut raw = fixture(8, 4, S, S);
    let artifact = decode(&raw);
    let original = artifact.digest();
    raw[42..44].copy_from_slice(&4090_i16.to_le_bytes());
    assert_ne!(Digest32::of_bytes(&raw), original);
    let mut coefficients = LOCAL;
    let gain = derive(&artifact, coefficients, [1, 2, 3, 4]).expect("bound original");
    coefficients[0][2] += 1;
    assert!(std::ptr::eq(gain.artifact(), &artifact));
    assert_eq!(gain.artifact().digest(), original);
    assert_eq!(gain.coefficients(), &LOCAL);
    assert_ne!(gain.coefficients(), &coefficients);
    assert_eq!(gain.anchor_q24(), &[1, 2, 3, 4]);
    assert_ne!(gain.function_digest(), original);
    assert_eq!(gain.memory_products()[0][1], u64::from(Q));
    trace::finish([[1, 1, 1, 0], [1, 1, 1, 0], [1, 1, 1, 0], [16, 16, 16, 0]]);
}

#[test]
fn e07_complete_three_endpoint_tensors_pass() {
    trace::start("E07");
    let mut identities = Vec::new();
    for head in [4090_i16, 4093, 4096] {
        let artifact = decode(&fixture(8, 4, S, head));
        let gain = derive(&artifact, LOCAL, [0; 4]).expect("full endpoint T/J and vertices");
        assert_eq!(gain.memory_products()[0][1], u64::from(head as u16) * 4096);
        assert_eq!(gain.memory_noise_sums()[0], u64::from(head as u16) * 8192);
        identities.push(gain.function_digest());
    }
    assert_ne!(identities[0], identities[1]);
    assert_ne!(identities[1], identities[2]);
    trace::finish([[3, 3, 3, 0], [3, 3, 3, 0], [3, 3, 3, 0], [48, 48, 48, 0]]);
}

#[test]
fn e08_outward_rounding_can_refuse_a_continuous_boundary() {
    trace::start("E08");
    // Hidden 0: input0 weight 1, output0 weight 1.
    // Hidden 1: input1 weight 4097, output0 weight 4095.
    // Thus G=(1,Q-1) and J=2Q exactly; all other words, including biases, zero.
    let mut words = vec![0_i16; 30];
    words[0] = 1;
    words[3] = 4097;
    words[18] = 1;
    words[22] = 4095;
    let artifact = decode(&bytes(8, 2, 4, &words));
    let mut coefficients = LOCAL;
    coefficients[0] = [3 * Q / 4, 0, 0, 0, 0];
    let error =
        derive(&artifact, coefficients, [0; 4]).expect_err("no tolerance for outward excess");
    let limit = u128::from(MEMORY_FEEDBACK_GAIN_KAPPA_Q24_V1) * u128::from(Q);
    assert_eq!(
        error,
        Error::Vertex {
            index: 0,
            source: WeightedGainErrorV1::GainExceeded {
                row: 0,
                weighted_sum_q48: limit + u128::from(Q),
                weighted_limit_q48: limit,
            },
        }
    );
    trace::finish([[1, 1, 1, 0], [1, 1, 0, 1], [1, 1, 1, 0], [1, 1, 0, 1]]);
}
