use super::neuron_f32le_q24;
use crate::MAX_BUFFER_BYTES;
use crate::NativeAbiError;
use crate::NativeBuffer;

fn request(words: &[u32]) -> Vec<u8> {
    let mut bytes = Vec::new();
    bytes.extend_from_slice(&1_u64.to_le_bytes());
    bytes.extend_from_slice(&(words.len() as u64).to_le_bytes());
    bytes.extend(words.iter().flat_map(|word| word.to_le_bytes()));
    bytes
}

fn header(words: [u64; 5]) -> Vec<u8> {
    words.into_iter().flat_map(u64::to_le_bytes).collect()
}

#[test]
fn native_vector_writes_complete_values_and_preserves_tail_and_source() {
    let source = request(&[0x3f80_0000, 0xbf00_0000, 0x8000_0000, 0x33c0_0000]);
    let before = source.clone();
    let mut output = vec![0xA5; 40 + 4 * 8 + 11];
    assert_eq!(neuron_f32le_q24(&source, &mut output, &mut []), Ok(72));
    let mut expected = header([1, 4, 0, 0, 0]);
    expected.extend(
        [16_777_216_i64, -8_388_608, 0, 2]
            .into_iter()
            .flat_map(i64::to_le_bytes),
    );
    expected.extend([0xA5; 11]);
    assert_eq!(output, expected);
    assert_eq!(source, before);
}

#[test]
fn native_first_error_leaves_entire_value_area_unchanged() {
    for (words, status, bits) in [
        ([0x3f80_0000, 0x4100_0001, 0x7fc0_0000], 2, 0x4100_0001),
        ([0x3f80_0000, 0x7fc0_0000, 0x4100_0001], 1, 0x7fc0_0000),
    ] {
        let source = request(&words);
        let before = source.clone();
        let mut output = vec![0xA5; 40 + 3 * 8 + 11];
        assert_eq!(neuron_f32le_q24(&source, &mut output, &mut []), Ok(40));
        let mut expected = header([1, 3, status, 1, bits]);
        expected.extend([0xA5; 3 * 8 + 11]);
        assert_eq!(output, expected);
        assert_eq!(source, before);
    }
}

#[test]
fn native_structural_and_capacity_errors_map_without_output_writes() {
    let source = request(&[0x7fc0_0000]);
    let mut malformed = vec![source[..19].to_vec(), [source.as_slice(), &[0]].concat()];
    let mut wrong_schema = source.clone();
    wrong_schema[..8].copy_from_slice(&2_u64.to_le_bytes());
    malformed.push(wrong_schema);
    let mut wrong_count = source.clone();
    wrong_count[8..16].copy_from_slice(&4097_u64.to_le_bytes());
    malformed.push(wrong_count);
    for input in malformed {
        let before = input.clone();
        for capacity in [0, 39, 40, 48, 80] {
            let mut output = vec![0xA5; capacity];
            assert_eq!(
                neuron_f32le_q24(&input, &mut output, &mut []),
                Err(NativeAbiError::InvalidRequest)
            );
            assert_eq!(output, vec![0xA5; capacity]);
            assert_eq!(input, before);
        }
    }
    let mut output = [0xA5; 40];
    assert_eq!(
        neuron_f32le_q24(&source, &mut output, &mut []),
        Err(NativeAbiError::InsufficientBuffer)
    );
    assert_eq!(output, [0xA5; 40]);
    let mut workspace = [0x57];
    assert_eq!(
        neuron_f32le_q24(&source, &mut output, &mut workspace),
        Err(NativeAbiError::InvalidRequest)
    );
    assert_eq!(output, [0xA5; 40]);
    assert_eq!(workspace, [0x57]);
}

#[test]
fn safe_bridge_rejects_oversized_regions_before_native_access() {
    let oversized = vec![0; MAX_BUFFER_BYTES + 1];
    let source = request(&[0]);
    let mut output = [0xA5; 48];
    assert_eq!(
        neuron_f32le_q24(&oversized, &mut output, &mut []),
        Err(NativeAbiError::BufferTooLarge {
            buffer: NativeBuffer::Source,
            actual: oversized.len(),
        })
    );
    assert_eq!(output, [0xA5; 48]);
    let mut too_large = vec![0xA5; MAX_BUFFER_BYTES + 1];
    assert_eq!(
        neuron_f32le_q24(&source, &mut too_large, &mut []),
        Err(NativeAbiError::BufferTooLarge {
            buffer: NativeBuffer::Output,
            actual: too_large.len(),
        })
    );
    assert!(too_large.iter().all(|byte| *byte == 0xA5));
    let mut workspace = oversized;
    assert_eq!(
        neuron_f32le_q24(&source, &mut output, &mut workspace),
        Err(NativeAbiError::BufferTooLarge {
            buffer: NativeBuffer::Workspace,
            actual: workspace.len(),
        })
    );
    assert_eq!(output, [0xA5; 48]);
    assert!(workspace.iter().all(|byte| *byte == 0));
}
