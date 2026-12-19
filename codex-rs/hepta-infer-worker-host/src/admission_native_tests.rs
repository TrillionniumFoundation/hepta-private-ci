use super::*;
use codex_utils_hia_native::NativeAbiError;
use pretty_assertions::assert_eq;

fn words() -> [u64; 17] {
    [
        1, 0, 0, 128, 1_000, 2_000, 0, 1_500, 0, 1_500, 1, 1, 1, 1, 1, 128, 0,
    ]
}

fn reply(request: &[u64; 17]) -> [u8; 160] {
    let mut result = [0; 160];
    result[..8].copy_from_slice(&1_u64.to_le_bytes());
    for (bytes, word) in result[16..144].chunks_exact_mut(8).zip(&request[1..]) {
        bytes.copy_from_slice(&word.to_le_bytes());
    }
    result
}

#[test]
fn reply_corruption_is_rejected_before_semantic_decoding() {
    let request = words();
    let valid = reply(&request);
    assert_eq!(decode(&request, /*written*/ 160, &valid), Ok(()));
    for byte in (0..8).chain(16..160) {
        let mut damaged = valid;
        damaged[byte] ^= 1;
        assert!(std::panic::catch_unwind(|| decode(&request, /*written*/ 160, &damaged)).is_err());
        assert_eq!(damaged[byte], valid[byte] ^ 1);
    }
    for written in [0, 159, 161, u32::MAX] {
        assert!(std::panic::catch_unwind(|| decode(&request, written, &valid)).is_err());
    }
}

#[test]
fn unknown_native_status_cannot_become_a_domain_result() {
    let request = words();
    for status in [16_u64, u64::from(u32::MAX), u64::MAX] {
        let mut damaged = reply(&request);
        damaged[8..16].copy_from_slice(&status.to_le_bytes());
        let before = damaged;
        assert!(std::panic::catch_unwind(|| decode(&request, /*written*/ 160, &damaged)).is_err());
        assert_eq!(damaged, before);
    }
}

#[test]
fn linked_bridge_rejects_invalid_frames_without_writing_the_reply() {
    let mut source = [0; 136];
    for (bytes, word) in source.chunks_exact_mut(8).zip(words()) {
        bytes.copy_from_slice(&word.to_le_bytes());
    }
    let original = source;
    let mut output = [0xa5; 160];
    source[0] = 2;
    assert_eq!(
        codex_utils_hia_native::inference_admission(&source, &mut output[..159], &mut []),
        Err(NativeAbiError::InvalidRequest)
    );
    assert_eq!(output, [0xa5; 160]);
    source = original;
    assert_eq!(
        codex_utils_hia_native::inference_admission(&source, &mut output[..159], &mut []),
        Err(NativeAbiError::InsufficientBuffer)
    );
    assert_eq!(output, [0xa5; 160]);
    let mut workspace = [0x57];
    assert_eq!(
        codex_utils_hia_native::inference_admission(&source, &mut output, &mut workspace),
        Err(NativeAbiError::InvalidRequest)
    );
    assert_eq!(output, [0xa5; 160]);
    assert_eq!(workspace, [0x57]);
    assert_eq!(source, original);
    assert_eq!(
        codex_utils_hia_native::inference_admission(&source, &mut output, &mut []),
        Ok(160)
    );
    assert_eq!(output, reply(&words()));
}
