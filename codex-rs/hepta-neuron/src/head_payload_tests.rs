use super::*;
use crate::canonical_cell_head_digest_v1;
use crate::cell_test_support::checked;
use crate::cell_test_support::d;
use crate::cell_test_support::id;
use pretty_assertions::assert_eq;

fn head() -> CellHeadV1 {
    let generation = checked(Generation::new(/*value*/ 2));
    let weights = vec![1 << 24, -(1 << 24), 0, 0];
    let bias = vec![0, 0, 1 << 22, 1 << 21];
    let digest = canonical_cell_head_digest_v1(
        &id("head"),
        generation,
        d("encoder"),
        /*input_width*/ 1,
        /*action_width*/ 2,
        &weights,
        &bias,
        /*abstain_threshold_q24*/ 1 << 23,
    );
    checked(CellHeadV1::new(
        id("head"),
        generation,
        d("encoder"),
        digest,
        /*input_width*/ 1,
        /*action_width*/ 2,
        weights,
        bias,
        /*abstain_threshold_q24*/ 1 << 23,
    ))
}

#[test]
fn canonical_payload_round_trips_complete_immutable_head() {
    let head = head();
    let bytes = encode_cell_head_payload_v1(&head);
    // Independent big-endian V1 byte-image fixture, preserving the old hash ABI.
    assert_eq!(
        (bytes.len(), head.head_digest()),
        (
            181,
            checked(
                "94efe47bfd1fa4324907967f9bb50e0b7c258d86d3b0e6b33fb56b2a89e8346d"
                    .parse::<Digest32>()
            )
        )
    );
    assert_eq!(Digest32::of_bytes(&bytes), head.head_digest());
    assert_eq!(
        checked(decode_cell_head_payload_v1(&bytes, head.head_digest())),
        head
    );
    assert_eq!(
        decode_cell_head_payload_v1(&bytes, d("different pin")),
        Err(CellHeadPayloadErrorV1::Binding)
    );
}

#[test]
fn payload_rejects_changed_parameters_truncation_and_unbounded_shapes() {
    let head = head();
    let bytes = encode_cell_head_payload_v1(&head);
    for index in [PROFILE.len() + 8 + 4, bytes.len() - 1] {
        let mut changed = bytes.clone();
        changed[index] ^= 1;
        assert_eq!(
            decode_cell_head_payload_v1(&changed, head.head_digest()),
            Err(CellHeadPayloadErrorV1::Binding)
        );
    }
    for end in [PROFILE.len(), bytes.len() - 1] {
        assert_eq!(
            decode_cell_head_payload_v1(&bytes[..end], Digest32::of_bytes(&bytes[..end])),
            Err(CellHeadPayloadErrorV1::Encoding)
        );
    }
    let mut trailing = bytes.clone();
    trailing.push(0);
    assert_eq!(
        decode_cell_head_payload_v1(&trailing, Digest32::of_bytes(&trailing)),
        Err(CellHeadPayloadErrorV1::Encoding)
    );
    let mut unbounded = bytes;
    unbounded[PROFILE.len()..PROFILE.len() + 8].copy_from_slice(&u64::MAX.to_be_bytes());
    assert_eq!(
        decode_cell_head_payload_v1(&unbounded, Digest32::of_bytes(&unbounded)),
        Err(CellHeadPayloadErrorV1::Encoding)
    );
    assert_eq!(
        decode_cell_head_payload_v1(&vec![0; MAX_BYTES + 1], head.head_digest()),
        Err(CellHeadPayloadErrorV1::Size)
    );
}
