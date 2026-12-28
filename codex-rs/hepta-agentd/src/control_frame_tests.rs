use super::*;
use codex_hepta_agent_protocol::MAX_PON_CLOSED_LOCAL_CONTROL_FRAME_BYTES;
use std::assert_eq;

#[tokio::test]
async fn reader_accepts_exact_limit_and_refuses_one_more_or_missing_newline() {
    let maximum = MAX_PON_CLOSED_LOCAL_CONTROL_FRAME_BYTES;
    let mut exact = vec![b'a'; maximum as usize];
    *exact.last_mut().expect("last byte") = b'\n';
    assert_eq!(
        read_frame(exact.as_slice(), maximum).await.expect("frame"),
        exact
    );
    exact.insert(0, b'a');
    assert!(read_frame(exact.as_slice(), maximum).await.is_err());
    assert!(read_frame(b"{}".as_slice(), maximum).await.is_err());
    assert!(read_frame(b"".as_slice(), maximum).await.is_err());
    assert!(read_frame(b"{}\n".as_slice(), u64::MAX).await.is_err());
}

#[tokio::test]
async fn default_reader_rejects_native_packet_frame_before_json_decode() {
    let mut bytes = vec![b'a'; 49_508 * 2];
    bytes.push(b'\n');
    assert!(
        read_frame(bytes.as_slice(), crate::MAX_CONTROL_FRAME_BYTES)
            .await
            .is_err()
    );
    assert!(
        read_frame(bytes.as_slice(), MAX_PON_CLOSED_LOCAL_CONTROL_FRAME_BYTES)
            .await
            .is_ok()
    );
    // An infinite input is stopped by Take before JSON can allocate any string.
    assert!(
        read_frame(tokio::io::repeat(b'x'), crate::MAX_CONTROL_FRAME_BYTES)
            .await
            .is_err()
    );
}

#[test]
fn serializer_never_accumulates_an_unbounded_request_then_checks_it() {
    let bytes = encode_frame(&"abc", /*maximum*/ 6).expect("exact JSON and LF");
    assert_eq!(bytes, b"\"abc\"\n");
    assert!(encode_frame(&"abc", /*maximum*/ 5).is_err());
    assert!(encode_frame(&"x".repeat(1_000_000), /*maximum*/ 64).is_err());
    let mut writer = BoundedWriter {
        bytes: Vec::new(),
        limit: 3,
    };
    writer.write_all(b"abc").expect("exact writer limit");
    assert!(writer.write_all(b"x").is_err());
    assert_eq!(writer.bytes, b"abc");
}
