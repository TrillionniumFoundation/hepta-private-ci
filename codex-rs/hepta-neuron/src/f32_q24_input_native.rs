//! Transport the original binary32 word through the checked HIA converter.

use super::F32Q24InputError;

fn word(bytes: &[u8], index: usize) -> u64 {
    let mut value = [0; 8];
    value.copy_from_slice(&bytes[index * 8..index * 8 + 8]);
    u64::from_le_bytes(value)
}

/// Convert one binary32 word to Q24 using the selected native HIA implementation.
pub fn f32_word_to_q24_v1(bits: u32) -> Result<i64, F32Q24InputError> {
    let mut source = [0; 16];
    source[..8].copy_from_slice(&1_u64.to_le_bytes());
    source[8..].copy_from_slice(&u64::from(bits).to_le_bytes());
    let mut output = [0xa5; 32];
    let written = codex_utils_hia_native::neuron_f32_q24(&source, &mut output, &mut [])
        .unwrap_or_else(|error| panic!("HIA binary32 input ABI failed: {error}"));
    assert!(
        written as usize == output.len()
            && word(&output, /*index*/ 0) == 1
            && word(&output, /*index*/ 3) == u64::from(bits),
        "HIA binary32 input reply framing differs"
    );
    let mut value_bytes = [0; 8];
    value_bytes.copy_from_slice(&output[16..24]);
    let value = i64::from_le_bytes(value_bytes);
    match word(&output, /*index*/ 1) {
        0 => {
            assert!(
                (-134_217_728..=134_217_728).contains(&value),
                "HIA binary32 input returned an invalid Q24 value"
            );
            Ok(value)
        }
        1 if value == 0 => Err(F32Q24InputError::NonFinite),
        2 if value == 0 => Err(F32Q24InputError::OutOfRange),
        status => panic!("HIA binary32 input returned an invalid status/value: {status}"),
    }
}
