use codex_hepta_contracts::Sha256Digest;
use pretty_assertions::assert_eq;
use sha2::Digest;
use sha2::Sha256;

use super::digest_parts;
use crate::framing::frame_part;

#[test]
fn batched_digest_parts_preserves_original_framing_across_buffer_boundary() {
    let assert_original = |domain: &[u8], parts: &[&[u8]]| {
        let mut original = Sha256::new();
        frame_part(&mut original, domain);
        for part in parts {
            frame_part(&mut original, part);
        }
        assert_eq!(
            digest_parts(domain, parts),
            Sha256Digest::from_sha256_output(original.finalize())
        );
    };

    assert_original(b"", &[]);
    assert_original(b"", &[b""]);
    assert_original(b"journal-domain", &[]);
    assert_original(b"journal-domain", &[b"", b"a", b"bc", b""]);
    assert_original(b"journal-domain", &[b"ab", b"c"]);
    assert_original(b"binary-domain\0", &[b"\0\xff\x01", b"\xff\0"]);
    let binary: Vec<u8> = (0..=u8::MAX).collect();
    assert_original(&binary, &[&binary, b"", &binary]);

    for framed_size in [1023, 1024, 1025, 8192] {
        // The empty domain and one payload contribute two original u64 lengths.
        let payload: Vec<u8> = (0..framed_size - 16).map(|i| (i % 251) as u8).collect();
        assert_original(b"", &[&payload]);
    }

    let empty: &[u8] = b"";
    let many_empty_parts = vec![empty; 160];
    assert_original(b"", &many_empty_parts);
}
