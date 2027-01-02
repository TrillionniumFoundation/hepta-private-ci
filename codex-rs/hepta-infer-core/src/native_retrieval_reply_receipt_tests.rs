use super::*;
use std::assert_eq;

#[test]
fn reply_receipt_keeps_exact_custody_after_other_progress_but_not_other_or_cold_owner() {
    let fixture = Fixture::new();
    let mut owner = fixture.open();
    let first = fresh(&mut owner, "a", &input());
    let intent = first.intent().clone();
    let request_bytes = frame(&intent, false);
    // Mechanical custody bytes, deliberately not an authenticated Agentd ACK.
    let reply_bytes = br#"{"custody":"untrusted bytes"}"#.to_vec();
    let ticket = owner
        .begin_native_retrieval_exchange_v1(first, request_bytes.clone())
        .unwrap();
    let receipt = owner
        .record_native_retrieval_reply_with_receipt_v1(ticket, reply_bytes.clone())
        .unwrap();
    assert_eq!(receipt.native_request_id(), "a");
    assert_eq!(receipt.sequence(), 1);
    assert_eq!(receipt.kind(), NativeRetrievalExchangeKindV1::Initial);
    assert_eq!(
        receipt.request_digest(),
        Digest32::of_bytes(&request_bytes).to_string()
    );
    assert_eq!(
        receipt.reply_digest(),
        Digest32::of_bytes(&reply_bytes).to_string()
    );
    drop(fresh(&mut owner, "b", &input()));
    let bytes = fs::read(fixture.path()).unwrap();
    assert_eq!(
        owner.validate_native_retrieval_reply_receipt_v1(
            &receipt,
            &intent,
            &request_bytes,
            &reply_bytes
        ),
        Ok(())
    );
    let other_intent = owner.native_retrieval_intent_v1("b").unwrap().unwrap();
    assert_eq!(
        owner.validate_native_retrieval_reply_receipt_v1(
            &receipt,
            other_intent,
            &request_bytes,
            &reply_bytes
        ),
        Err(Error::Conflict)
    );
    let mut wrong_request = request_bytes.clone();
    wrong_request.push(b' ');
    assert_eq!(
        owner.validate_native_retrieval_reply_receipt_v1(
            &receipt,
            &intent,
            &wrong_request,
            &reply_bytes
        ),
        Err(Error::Conflict)
    );
    assert_eq!(
        owner.validate_native_retrieval_reply_receipt_v1(
            &receipt,
            &intent,
            &request_bytes,
            br#"{"custody":"different"}"#
        ),
        Err(Error::Conflict)
    );
    assert_eq!(
        owner.validate_native_retrieval_reply_receipt_v1(
            &receipt,
            &intent,
            &request_bytes,
            &vec![b' '; MAX_REPLY_BYTES + 1]
        ),
        Err(Error::CapacityExceeded)
    );
    assert_eq!(fs::read(fixture.path()).unwrap(), bytes);

    let other_fixture = Fixture::new();
    let mut other = other_fixture.open();
    let token = fresh(&mut other, "a", &input());
    assert_eq!(token.intent(), &intent);
    let ticket = other
        .begin_native_retrieval_exchange_v1(token, request_bytes.clone())
        .unwrap();
    other
        .record_native_retrieval_reply_v1(ticket, reply_bytes.clone())
        .unwrap();
    let other_before = fs::read(other_fixture.path()).unwrap();
    assert_eq!(
        other.validate_native_retrieval_reply_receipt_v1(
            &receipt,
            &intent,
            &request_bytes,
            &reply_bytes
        ),
        Err(Error::Conflict)
    );
    assert_eq!(fs::read(other_fixture.path()).unwrap(), other_before);
    drop(owner);
    let cold = fixture.open();
    assert_eq!(
        cold.validate_native_retrieval_reply_receipt_v1(
            &receipt,
            &intent,
            &request_bytes,
            &reply_bytes
        ),
        Err(Error::Conflict)
    );
    assert_eq!(
        cold.native_retrieval_exchange_v1("a", 1)
            .unwrap()
            .unwrap()
            .reply_bytes(),
        Some(reply_bytes.as_slice())
    );
    assert_eq!(fs::read(fixture.path()).unwrap(), bytes);
}

#[test]
fn receipt_is_not_returned_on_real_reply_write_failure() {
    let fixture = Fixture::new();
    let mut owner = fixture.open();
    let first = fresh(&mut owner, "a", &input());
    let intent = first.intent().clone();
    let ticket = owner
        .begin_native_retrieval_exchange_v1(first, frame(&intent, false))
        .unwrap();
    let before = fs::read(fixture.path()).unwrap();
    let read_only = File::open(fixture.path()).unwrap();
    let locked = std::mem::replace(&mut owner.file, read_only);
    assert!(matches!(
        owner.record_native_retrieval_reply_with_receipt_v1(
            ticket,
            br#"{"custody":"not acknowledged"}"#.to_vec()
        ),
        Err(Error::Io(_))
    ));
    assert_eq!(
        owner.native_retrieval_intent_v1("a"),
        Err(Error::WriterUnavailable)
    );
    assert_eq!(fs::read(fixture.path()).unwrap(), before);
    owner.file = locked;
    drop(owner);
    let cold = fixture.open();
    assert_eq!(
        cold.native_retrieval_exchange_v1("a", 1)
            .unwrap()
            .unwrap()
            .reply_bytes(),
        None
    );
    assert_eq!(fs::read(fixture.path()).unwrap(), before);
}

#[test]
fn compatibility_reply_bytes_are_unchanged_and_history_receipt_stays_history() {
    let a = Fixture::new();
    let b = Fixture::new();
    let mut old = a.open();
    let mut retained = b.open();
    let first_old = fresh(&mut old, "a", &input());
    let first_new = fresh(&mut retained, "a", &input());
    let intent = first_old.intent().clone();
    let request_bytes = frame(&intent, false);
    let old_ticket = old
        .begin_native_retrieval_exchange_v1(first_old, request_bytes.clone())
        .unwrap();
    let new_ticket = retained
        .begin_native_retrieval_exchange_v1(first_new, request_bytes.clone())
        .unwrap();
    let reply_bytes = br#"{"custody":"same bytes"}"#.to_vec();
    old.record_native_retrieval_reply_v1(old_ticket, reply_bytes.clone())
        .unwrap();
    let receipt = retained
        .record_native_retrieval_reply_with_receipt_v1(new_ticket, reply_bytes.clone())
        .unwrap();
    assert_eq!(fs::read(a.path()).unwrap(), fs::read(b.path()).unwrap());
    assert_eq!(
        retained.validate_native_retrieval_reply_receipt_v1(
            &receipt,
            &intent,
            &request_bytes,
            &reply_bytes
        ),
        Ok(())
    );

    let history_request = frame(&intent, true);
    let history = retained
        .begin_native_retrieval_history_v1("a", history_request.clone())
        .unwrap();
    let history_bytes = br#"{"state":"not_observed"}"#.to_vec();
    let history_receipt = retained
        .record_native_retrieval_reply_with_receipt_v1(history, history_bytes.clone())
        .unwrap();
    assert_eq!(
        history_receipt.kind(),
        NativeRetrievalExchangeKindV1::History
    );
    assert_eq!(history_receipt.sequence(), 2);
    let before = fs::read(b.path()).unwrap();
    assert_eq!(
        retained.validate_native_retrieval_reply_receipt_v1(
            &history_receipt,
            &intent,
            &history_request,
            &history_bytes
        ),
        Ok(())
    );
    assert_eq!(
        retained
            .native_retrieval_exchange_v1("a", 1)
            .unwrap()
            .unwrap()
            .reply_bytes(),
        Some(reply_bytes.as_slice())
    );
    assert_eq!(retained.native_record("a").unwrap().revision, 1);
    assert_eq!(fs::read(b.path()).unwrap(), before);
}
