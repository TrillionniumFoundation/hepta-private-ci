//! Binary framing tests only; these bytes are not public source capabilities.
use super::*;

#[test]
fn historical_frame_keeps_all_eight_roles_and_complete_header_losslessly() {
    let source = Digest32::of_bytes(b"source");
    let turn = Digest32::of_bytes(b"turn");
    let scope = Digest32::of_bytes(b"scope");
    let objective = Digest32::of_bytes(b"objective");
    let parts: [&[u8]; 8] = [
        b"new",
        b"old-sem",
        b"old-fn",
        b"handoff",
        b"source-body",
        b"request",
        b"terminal",
        b"output",
    ];
    let frame = frame_bytes(source, turn, "next", scope, objective, &parts).unwrap();
    let mut expected = b"HNHI0001".to_vec();
    for digest in [source, turn, scope, objective] {
        expected.extend_from_slice(digest.as_array());
    }
    expected.extend_from_slice(b"\0\0\0\x04next");
    expected.extend_from_slice(b"\0\0\0\x03new");
    expected.extend_from_slice(b"\0\0\0\x07old-sem");
    expected.extend_from_slice(b"\0\0\0\x06old-fn");
    expected.extend_from_slice(b"\0\0\0\x07handoff");
    expected.extend_from_slice(b"\0\0\0\x0bsource-body");
    expected.extend_from_slice(b"\0\0\0\x07request");
    expected.extend_from_slice(b"\0\0\0\x08terminal");
    expected.extend_from_slice(b"\0\0\0\x06output");
    assert_eq!(frame, expected);
    let mut changed = parts;
    changed.swap(5, 7);
    assert_ne!(
        frame,
        frame_bytes(source, turn, "next", scope, objective, &changed).unwrap()
    );
}

#[test]
fn complete_history_bound_is_inclusive_and_overflow_never_truncates() {
    let d = Digest32::of_bytes(b"synthetic");
    let empty: [&[u8]; 8] = [b""; 8];
    let overhead = frame_bytes(d, d, "next", d, d, &empty).unwrap().len();
    let exact = vec![42; MAX_BYTES - overhead];
    let mut parts = empty;
    parts[7] = &exact;
    let complete = frame_bytes(d, d, "next", d, d, &parts).unwrap();
    assert_eq!(complete.len(), MAX_BYTES);
    assert_eq!(&complete[complete.len() - exact.len()..], exact.as_slice());
    let too_large = vec![42; MAX_BYTES - overhead + 1];
    parts[7] = &too_large;
    assert!(frame_bytes(d, d, "next", d, d, &parts).is_err());
    let mut prefix = vec![9; MAX_BYTES - 3];
    let original = prefix.clone();
    assert!(append(&mut prefix, b"").is_err());
    assert_eq!(prefix, original);
}

#[test]
fn frame_distinguishes_boundaries_and_current_run_even_when_payload_concat_matches() {
    let d = Digest32::of_bytes(b"synthetic");
    let a: [&[u8]; 8] = [b"a", b"bc", b"", b"", b"", b"", b"", b""];
    let b: [&[u8]; 8] = [b"ab", b"c", b"", b"", b"", b"", b"", b""];
    let left = frame_bytes(d, d, "next-a", d, d, &a).unwrap();
    assert_ne!(left, frame_bytes(d, d, "next-a", d, d, &b).unwrap());
    assert_ne!(left, frame_bytes(d, d, "next-b", d, d, &a).unwrap());
}
