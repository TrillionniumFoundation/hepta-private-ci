use super::*;

fn stable_id(value: &str) -> StableId {
    let result = StableId::new(value);
    let Ok(value) = result else {
        panic!("test identifier rejected");
    };
    value
}

fn generation(value: u64) -> Generation {
    let result = Generation::new(value);
    let Ok(value) = result else {
        panic!("test generation rejected");
    };
    value
}

fn intent() -> OutboxIntent {
    OutboxIntent {
        intent_id: stable_id("intent:1"),
        operation_id: stable_id("operation:1"),
        destination: stable_id("cognitive.store"),
        payload_digest: Digest32::of_bytes(b"payload"),
        operation_digest: Digest32::of_bytes(b"operation:1"),
    }
}

#[test]
fn claim_and_ack_are_generation_fenced() {
    let intent = intent();
    let mut outbox = Outbox::default();
    assert_eq!(outbox.enqueue(intent.clone()), Ok(()));
    assert!(
        outbox
            .claim(&intent.intent_id, generation(/*value*/ 4))
            .is_ok()
    );
    assert_eq!(
        outbox.acknowledge(
            &intent.intent_id,
            generation(/*value*/ 3),
            Digest32::of_bytes(b"ack"),
        ),
        Err(OperationError::StaleGeneration)
    );
    assert_eq!(
        outbox.acknowledge(
            &intent.intent_id,
            generation(/*value*/ 4),
            Digest32::of_bytes(b"ack"),
        ),
        Ok(())
    );
}

#[test]
fn acknowledged_replay_retains_generation_fence() {
    let intent = intent();
    let mut outbox = Outbox::default();
    let ack = Digest32::of_bytes(b"ack");
    assert_eq!(outbox.enqueue(intent.clone()), Ok(()));
    assert!(
        outbox
            .claim(&intent.intent_id, generation(/*value*/ 4))
            .is_ok()
    );
    assert_eq!(
        outbox.acknowledge(&intent.intent_id, generation(/*value*/ 4), ack),
        Ok(())
    );
    assert_eq!(
        outbox.acknowledge(&intent.intent_id, generation(/*value*/ 3), ack),
        Err(OperationError::StaleGeneration)
    );
    assert_eq!(
        outbox.acknowledge(
            &intent.intent_id,
            generation(/*value*/ 4),
            Digest32::of_bytes(b"changed-ack"),
        ),
        Err(OperationError::Conflict(intent.intent_id.clone()))
    );
    assert!(matches!(
        outbox.state(&intent.intent_id),
        Some(OutboxState::Acknowledged {
            owner_generation,
            acknowledgement_digest,
            attempt: 1,
        }) if *owner_generation == generation(/*value*/ 4) && *acknowledgement_digest == ack
    ));
}

#[test]
fn exact_enqueue_claim_and_ack_replay_are_idempotent() {
    let intent = intent();
    let mut outbox = Outbox::default();
    assert_eq!(outbox.enqueue(intent.clone()), Ok(()));
    assert_eq!(outbox.enqueue(intent.clone()), Ok(()));
    assert!(
        outbox
            .claim(&intent.intent_id, generation(/*value*/ 4))
            .is_ok()
    );
    assert!(
        outbox
            .claim(&intent.intent_id, generation(/*value*/ 4))
            .is_ok()
    );
    let ack = Digest32::of_bytes(b"ack");
    assert_eq!(
        outbox.acknowledge(&intent.intent_id, generation(/*value*/ 4), ack),
        Ok(())
    );
    assert_eq!(
        outbox.acknowledge(&intent.intent_id, generation(/*value*/ 4), ack),
        Ok(())
    );
}

#[test]
fn zero_payload_and_acknowledgement_reject_without_mutation() {
    let mut invalid = intent();
    invalid.payload_digest = Digest32::ZERO;
    let mut outbox = Outbox::default();
    assert_eq!(
        outbox.enqueue(invalid),
        Err(OperationError::InvalidDigest("outbox payload"))
    );
    assert!(outbox.is_empty());

    let valid = intent();
    assert_eq!(outbox.enqueue(valid.clone()), Ok(()));
    assert!(
        outbox
            .claim(&valid.intent_id, generation(/*value*/ 4))
            .is_ok()
    );
    let claimed = outbox.clone();
    assert_eq!(
        outbox.acknowledge(&valid.intent_id, generation(/*value*/ 4), Digest32::ZERO),
        Err(OperationError::InvalidDigest("outbox acknowledgement"))
    );
    assert_eq!(outbox, claimed);
}

#[test]
fn reference_outbox_capacity_is_bounded() {
    let first = intent();
    let mut outbox = Outbox::new(/*maximum_records*/ 1);
    assert_eq!(outbox.enqueue(first), Ok(()));
    let second = OutboxIntent {
        intent_id: stable_id("intent:2"),
        operation_id: stable_id("operation:2"),
        destination: stable_id("cognitive.store"),
        payload_digest: Digest32::of_bytes(b"payload-2"),
        operation_digest: Digest32::of_bytes(b"operation:2"),
    };
    assert_eq!(
        outbox.enqueue(second),
        Err(OperationError::CapacityExceeded {
            resource: "reference outbox",
            maximum: 1,
        })
    );
}
