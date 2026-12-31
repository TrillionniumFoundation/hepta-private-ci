use super::*;
use crate::CellParameterBundleOwnerV1;
use crate::cell_parameter_bundle_journal_test_support::digest;
use crate::cell_parameter_bundle_journal_test_support::genesis;
use crate::cell_parameter_bundle_journal_test_support::id;
use crate::cell_parameter_bundle_journal_test_support::request;
use crate::cell_parameter_bundle_journal_test_support::successor;
use pretty_assertions::assert_eq;

#[test]
fn canonical_records_preserve_full_requests_and_distinct_operation_ids() {
    let bundle = genesis();
    let mut original =
        CellParameterBundleOwnerV1::new(bundle.identity.scope_digest).expect("owner");
    let first = request(bundle.clone(), "operation:first", Digest32::ZERO);
    assert_ne!(first.operation_id, first.bundle.bundle_id);
    let first_receipt = original.publish(first.clone()).expect("publish first");
    let second = request(
        successor(&bundle),
        "operation:second",
        first_receipt.head_digest,
    );
    let second_receipt = original.publish(second.clone()).expect("publish second");
    let mut cold =
        CellParameterBundleOwnerV1::new(bundle.identity.scope_digest).expect("cold owner");
    for (request, receipt) in [(first, first_receipt), (second, second_receipt)] {
        let bytes = encode_record(&request, &receipt).expect("encode exact request");
        let decoded = decode_record(&bytes).expect("decode exact request");
        assert_eq!(decoded, (request, receipt.clone()));
        assert_eq!(
            cold.publish(decoded.0).expect("original cold publish"),
            receipt
        );
    }
    assert_eq!(cold.records(), original.records());
    assert_eq!(cold.head_digest(), original.head_digest());
}

#[test]
fn malformed_version_length_tail_and_truncations_are_rejected() {
    let bundle = genesis();
    let mut owner = CellParameterBundleOwnerV1::new(bundle.identity.scope_digest).expect("owner");
    let request = request(bundle, "operation:full", Digest32::ZERO);
    let receipt = owner.publish(request.clone()).expect("publish");
    let bytes = encode_record(&request, &receipt).expect("encode");
    for end in 0..bytes.len() {
        assert!(decode_record(&bytes[..end]).is_err(), "truncated at {end}");
    }
    let mut future = bytes.clone();
    future[0] = 2;
    assert!(decode_record(&future).is_err());
    let mut length = bytes.clone();
    length[1..5].copy_from_slice(&u32::MAX.to_be_bytes());
    assert!(decode_record(&length).is_err());
    let mut trailing = bytes.clone();
    trailing.push(0);
    assert!(decode_record(&trailing).is_err());
    let mut posture = bytes;
    *posture.last_mut().expect("posture") = 1;
    assert!(decode_record(&posture).is_err());
    assert_eq!(
        decode_record(&vec![0; MAX_FRAME_BYTES + 1]),
        Err(E::Capacity)
    );
}

#[test]
fn receipt_and_original_cas_identity_must_match_before_storage() {
    let bundle = genesis();
    let mut owner = CellParameterBundleOwnerV1::new(bundle.identity.scope_digest).expect("owner");
    let original = request(bundle, "operation:original", Digest32::ZERO);
    let receipt = owner.publish(original.clone()).expect("publish");
    let mut changed = receipt.clone();
    changed.operation_id = id("operation:other");
    assert!(encode_record(&original, &changed).is_err());
    changed = receipt.clone();
    changed.head_digest = digest("other head");
    assert!(encode_record(&original, &changed).is_err());
    let mut wrong_cas = original.clone();
    wrong_cas.expected_head_digest = digest("other predecessor");
    assert!(encode_record(&wrong_cas, &receipt).is_err());
    let replay = owner
        .publish(original.clone())
        .expect("exact idempotent replay");
    assert_eq!(
        replay.disposition,
        CellParameterBundleAppendDispositionV1::IdempotentReplay
    );
    assert!(encode_record(&original, &replay).is_err());
}

#[test]
fn rollback_full_body_and_historical_receipts_remain_distinct() {
    let first = genesis();
    let mut owner = CellParameterBundleOwnerV1::new(first.identity.scope_digest).expect("owner");
    let first_receipt = owner
        .publish(request(first.clone(), "create:first", Digest32::ZERO))
        .expect("first");
    let second_receipt = owner
        .publish(request(
            successor(&first),
            "create:second",
            first_receipt.head_digest,
        ))
        .expect("second");
    let rollback = owner
        .rollback_to_old_bundle(
            second_receipt.head_digest,
            &first.bundle_id,
            id("restore:first"),
        )
        .expect("rollback successor");
    let retained = request(
        owner.current().expect("current").clone(),
        "restore:first",
        second_receipt.head_digest,
    );
    assert!(retained.bundle.rollback_target.is_some());
    assert_eq!(
        decode_record(&encode_record(&retained, &rollback).expect("encode rollback"))
            .expect("decode rollback"),
        (retained, rollback)
    );
    assert_eq!(
        owner
            .replay_receipt(&first_receipt)
            .expect("old historical ACK")
            .bundle_id,
        first.bundle_id
    );
}
