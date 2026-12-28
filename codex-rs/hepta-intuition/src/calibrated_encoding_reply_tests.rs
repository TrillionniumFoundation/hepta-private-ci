use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use codex_utils_hia_native::NativeAbiError;
use pretty_assertions::assert_eq;

use super::Frame;
use super::SENTINEL;
use super::admit_reply;

fn frames() -> Vec<Frame> {
    let id = StableId::new("a").unwrap_or_else(|error| panic!("fixture id: {error}"));
    let mut set = Frame::new(0, 1, 0);
    set.identifier(Some(&id));
    set.words(&[1, 0, u64::MAX, 0, 1_u64 << 32, 1]);
    set.digests(&[Digest32::ZERO]);
    let mut order = Frame::new(1, 1, 0);
    order.identifier(Some(&id));
    let mut request = Frame::new(2, 1, 0);
    request.identifier(Some(&id));
    request.words(&[
        0,
        u64::MAX,
        0,
        u64::from(u32::MAX),
        0,
        1001,
        0,
        0,
        0,
        u64::MAX,
        0,
        0,
        0,
        0,
        0,
        0,
        0,
        2001,
        0,
        0,
        0,
    ]);
    request.digests(&[Digest32::ZERO; 21]);
    let mut prefix = Frame::new(3, 0, 0);
    prefix.identifier(Some(&id));
    prefix.words(&[0, u64::MAX, 0, u64::from(u32::MAX), 0, 1001]);
    prefix.words(&[10003, 12001]);
    prefix.identifier(None);
    prefix.digests(&[Digest32::ZERO; 7]);
    let mut items = Frame::new(4, u32::MAX, u32::MAX - 1);
    items.identifier(Some(&id));
    items.words(&[1_u64 << 32]);
    let mut tail = Frame::new(5, u32::MAX, u32::MAX);
    tail.words(&[0, 1_u64 << 32]);
    let mut v2 = Frame::new(6, 0, 0);
    v2.digests(&[Digest32::ZERO; 2]);
    let mut v3 = Frame::new(7, 0, 0);
    v3.digests(&[Digest32::ZERO; 3]);
    v3.words(&[1]);
    let mut v4 = Frame::new(8, 0, 0);
    v4.digests(&[Digest32::ZERO; 3]);
    v4.words(&[1001, 13003, 10002, 14005]);
    v4.identifier(None);
    vec![set, order, request, prefix, items, tail, v2, v3, v4]
}

#[test]
fn typed_reply_rejects_every_changed_header_echo_and_payload_byte() {
    for frame in frames() {
        let source = frame.bytes;
        let before = source.clone();
        let mut reply = vec![SENTINEL; source.len() * 2 + 1024];
        let written = codex_utils_hia_native::intuition_encoding(&source, &mut reply, &mut [])
            .unwrap_or_else(|error| panic!("valid original-domain frame: {error}"));
        assert_eq!(source, before);
        assert!(admit_reply(&source, written, &reply).is_some());
        let written_size = usize::try_from(written).unwrap_or_else(|_| panic!("bounded length"));
        for index in 0..written_size {
            let mut corrupt = reply.clone();
            corrupt[index] ^= 1;
            assert!(
                admit_reply(&source, written, &corrupt).is_none(),
                "accepted corrupt byte {index}"
            );
        }
        assert!(admit_reply(&source, written - 1, &reply).is_none());
        assert!(admit_reply(&source, written + 1, &reply).is_none());
        let mut corrupt_tail = reply.clone();
        let last = corrupt_tail.len() - 1;
        corrupt_tail[last] ^= 1;
        assert!(admit_reply(&source, written, &corrupt_tail).is_none());
    }
}

#[test]
fn raw_rejections_preserve_input_output_and_original_field_domains() {
    for frame in frames() {
        let source = frame.bytes;
        let mut output = vec![SENTINEL; source.len() * 2 + 1024];
        let written = codex_utils_hia_native::intuition_encoding(&source, &mut output, &mut [])
            .unwrap_or_else(|error| panic!("admitted frame: {error}"));
        let short = usize::try_from(written).unwrap_or_else(|_| panic!("bounded length")) - 1;
        let mut short_output = vec![SENTINEL; short];
        assert_eq!(
            codex_utils_hia_native::intuition_encoding(&source, &mut short_output, &mut []),
            Err(NativeAbiError::InsufficientBuffer),
        );
        assert!(short_output.iter().all(|byte| *byte == SENTINEL));
        let mut invalid = source.clone();
        invalid[0] = 2;
        let original = invalid.clone();
        assert_eq!(
            codex_utils_hia_native::intuition_encoding(&invalid, &mut short_output, &mut []),
            Err(NativeAbiError::InvalidRequest),
        );
        assert_eq!(invalid, original);
        assert!(short_output.iter().all(|byte| *byte == SENTINEL));
        let mut workspace = [0_u8; 1];
        assert_eq!(
            codex_utils_hia_native::intuition_encoding(&source, &mut short_output, &mut workspace),
            Err(NativeAbiError::InvalidRequest),
        );
        assert_eq!(workspace, [0]);
        assert!(short_output.iter().all(|byte| *byte == SENTINEL));
    }
}

#[test]
fn final_receipt_chunk_admits_u32_max_total_and_rejects_cursor_overrun() {
    let id = StableId::new("last").unwrap_or_else(|error| panic!("fixture id: {error}"));
    let mut frame = Frame::new(4, u32::MAX, u32::MAX - 1);
    frame.identifier(Some(&id));
    frame.words(&[0]);
    let mut reply = vec![SENTINEL; 2048];
    let written = codex_utils_hia_native::intuition_encoding(&frame.bytes, &mut reply, &mut [])
        .unwrap_or_else(|error| panic!("full-u32 final chunk: {error}"));
    assert!(admit_reply(&frame.bytes, written, &reply).is_some());
    frame.bytes[24..32].copy_from_slice(&u64::from(u32::MAX).to_le_bytes());
    let before = frame.bytes.clone();
    reply.fill(SENTINEL);
    assert_eq!(
        codex_utils_hia_native::intuition_encoding(&frame.bytes, &mut reply, &mut []),
        Err(NativeAbiError::InvalidRequest),
    );
    assert_eq!(frame.bytes, before);
    assert!(reply.iter().all(|byte| *byte == SENTINEL));
}
