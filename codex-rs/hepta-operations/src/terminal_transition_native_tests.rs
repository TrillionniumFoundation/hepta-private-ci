use super::*;

use codex_utils_hia_native::NativeAbiError;
use codex_utils_hia_native::operations_terminal_transition;
use pretty_assertions::assert_eq;

fn outbox_frame() -> [u8; REQUEST_BYTES] {
    let mut source = [0_u8; REQUEST_BYTES];
    write_header(&mut source, [1, 2, 0, 0, 9, 0, 0, 0, 0, 0, 0, 0]);
    source
}

#[test]
fn native_invalid_frames_and_short_outputs_preserve_all_mutable_bytes() {
    let valid = outbox_frame();
    let mut invalid = valid;
    invalid[415] = 1;
    for (source, expected) in [
        (valid.as_slice(), NativeAbiError::InsufficientBuffer),
        (invalid.as_slice(), NativeAbiError::InvalidRequest),
        (&valid[..REQUEST_BYTES - 1], NativeAbiError::InvalidRequest),
    ] {
        let mut output = [0xa5_u8; REPLY_BYTES - 1];
        let mut workspace = [0x5a_u8; 17];
        let before = (output, workspace);
        assert_eq!(
            operations_terminal_transition(source, &mut output, &mut workspace),
            Err(expected)
        );
        assert_eq!((output, workspace), before);
    }
}

#[test]
fn native_reply_is_exact_little_endian_and_keeps_buffer_tails() {
    let source = outbox_frame();
    let mut output = [0xa5_u8; REPLY_BYTES + 9];
    let mut workspace = [0x5a_u8; 17];
    let mut expected = output;
    for (target, value) in expected[..REPLY_BYTES]
        .chunks_exact_mut(8)
        .zip([1_u64, 2, 1, 2, 10, 0, 9, 0, 0, 0])
    {
        target.copy_from_slice(&value.to_le_bytes());
    }
    assert_eq!(
        operations_terminal_transition(&source, &mut output, &mut workspace),
        Ok(REPLY_BYTES as u32)
    );
    assert_eq!((output, workspace), (expected, [0x5a_u8; 17]));
    assert_eq!(source, outbox_frame());
}
