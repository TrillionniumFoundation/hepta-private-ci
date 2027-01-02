use super::*;
use pretty_assertions::assert_eq;

#[test]
fn compaction_keeps_original_exchange_delivery_and_live_send_proof() {
    let fixture = Fixture::new();
    let mut owner = fixture.open();
    let padding = "\n".repeat(4096);
    owner.append(&padding).unwrap();
    let custody = admitted(&mut owner, "retrieval.compact");
    let input = input(&custody);
    let NativeRetrievalPreparedV1::Fresh { record, proof } =
        prepare(&mut owner, &custody, &input).unwrap()
    else {
        panic!("fresh prepare")
    };
    let exchange = owner
        .native_retrieval_exchange_v1("retrieval.compact", 1)
        .unwrap()
        .unwrap()
        .clone();
    let before = fs::read(fixture.path()).unwrap();
    let suffix = before[padding.len()..].to_vec();
    let reserved = owner.journal_capacity_status().reserved_headroom_bytes;
    let compacted = owner.compact_journal().unwrap();
    let after = fs::read(fixture.path()).unwrap();
    assert!(compacted.after_bytes < compacted.before_bytes);
    assert!(after.ends_with(&suffix));
    assert_eq!(compacted.reserved_headroom_bytes, reserved);
    assert_eq!(
        owner.native_record("retrieval.compact"),
        Some(record.current())
    );
    assert_eq!(
        owner.consume_native_retrieval_send_v1(proof, &input),
        Ok(record.current().clone())
    );
    drop(owner);

    let mut cold = fixture.open();
    assert_eq!(
        cold.journal_capacity_status().reserved_headroom_bytes,
        reserved
    );
    assert_eq!(
        cold.native_retrieval_exchange_v1("retrieval.compact", 1)
            .unwrap(),
        Some(&exchange),
    );
    assert_eq!(
        cold.native_retrieval_prepared_dispatch_v1("retrieval.compact")
            .unwrap(),
        Some(&record),
    );
    assert!(matches!(
        prepare(&mut cold, &custody, &input),
        Err(Error::Conflict)
    ));
    assert_eq!(fs::read(fixture.path()).unwrap(), after);
}
