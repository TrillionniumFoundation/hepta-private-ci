use super::*;
use crate::cognitive_retrieval_learning::tests::observation;
use crate::cognitive_retrieval_learning::tests::sink_with_capacity;
use codex_hepta_learning_ledger::AppendDisposition;
use codex_hepta_types::ProbabilityQ32;

fn owner() -> AgentId {
    AgentId::parse("00000000-0000-4000-8000-000000000141").expect("owner")
}

fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

fn assignment(label: &str, exposed: bool) -> RetrievalAssignmentFact {
    let observation = observation(label);
    let delivered = if exposed {
        observation.selected_candidates.clone()
    } else {
        Vec::new()
    };
    CognitiveRetrievalLearningSink::prepare_assignment(
        &owner(),
        7,
        3,
        digest(label),
        &observation,
        &delivered,
        exposed,
        exposed.then(|| digest("published-context")),
        None,
        ProbabilityQ32::ONE,
    )
    .expect("prepared assignment")
}

fn bytes(directory: &std::path::Path) -> (Vec<u8>, Vec<u8>) {
    (
        std::fs::read(directory.join("learning.ledger")).expect("ledger bytes"),
        std::fs::read(directory.join("learning.witness")).expect("witness bytes"),
    )
}

#[test]
fn retained_append_keeps_original_sequence_chain_and_disposition_after_tail_advances() {
    let (directory, sink) = sink_with_capacity(16);
    let retained = sink
        .append_prepared_assignment(assignment("first", true))
        .expect("append");
    let original = retained.append_receipt().clone();
    assert_eq!(original.disposition, AppendDisposition::Appended);
    let selector = retained.selector(&owner(), 7).expect("original selector");
    sink.append_prepared_assignment(assignment("second", true))
        .expect("second append");
    let before = bytes(directory.path());
    let observed = sink
        .current_assignment_selector(&owner(), &selector)
        .expect("current original row");
    assert_eq!(observed.selector.sequence, 1);
    assert_eq!(observed.witness_sequence, 2);
    assert_eq!(retained.append_receipt(), &original);
    assert_eq!(
        observed.selector.event_digest,
        original.event_digest.to_string()
    );
    assert_eq!(
        observed.selector.chain_digest,
        original.chain_digest.to_string()
    );
    assert_eq!(bytes(directory.path()), before);
    assert_eq!(sink.append_attempt_count(), 2);
}

#[test]
fn equal_client_wire_ids_keep_distinct_owner_publications_and_cannot_be_exchanged() {
    let (directory, sink) = sink_with_capacity(16);
    let first = sink
        .append_prepared_assignment(assignment("first", true))
        .expect("first");
    let second = sink
        .append_prepared_assignment(assignment("second", true))
        .expect("second");
    let first = first.selector(&owner(), 7).expect("selector");
    let second = second.selector(&owner(), 7).expect("selector");
    assert_eq!(first.original_request_id, second.original_request_id);
    assert_ne!(first.publication_id, second.publication_id);
    assert_ne!(first.record_id, second.record_id);
    let before = bytes(directory.path());
    let mut exchanged = first;
    exchanged.event_digest = second.event_digest;
    assert!(
        sink.current_assignment_selector(&owner(), &exchanged)
            .is_err()
    );
    assert_eq!(bytes(directory.path()), before);
}

#[test]
fn changed_binding_event_original_chain_or_owner_is_rejected_without_writes() {
    let (directory, sink) = sink_with_capacity(16);
    let retained = sink
        .append_prepared_assignment(assignment("first", true))
        .expect("append");
    let original = retained.selector(&owner(), 7).expect("selector");
    let before = bytes(directory.path());
    let mut variants = Vec::new();
    let mut value = original.clone();
    value.ledger_binding_digest = digest("foreign-ledger").to_string();
    variants.push(value);
    let mut value = original.clone();
    value.event_digest = digest("foreign-event").to_string();
    variants.push(value);
    let mut value = original.clone();
    value.chain_digest = digest("foreign-chain").to_string();
    variants.push(value);
    let mut value = original.clone();
    value.sequence = 2;
    value.predecessor_chain_digest = digest("predecessor").to_string();
    variants.push(value);
    let mut value = original.clone();
    value.owner_generation += 1;
    variants.push(value);
    let mut value = original.clone();
    value.original_request_id += 1;
    variants.push(value);
    let mut value = original.clone();
    value.context_exposed = false;
    value.published_context_digest = None;
    variants.push(value);
    let mut value = original.clone();
    value.published_context_digest = Some(digest("another-context").to_string());
    variants.push(value);
    let mut value = original;
    value.owner_agent_id =
        AgentId::parse("00000000-0000-4000-8000-000000000142").expect("foreign owner");
    variants.push(value);
    for value in variants {
        assert!(
            sink.current_assignment_selector(&owner(), &value).is_err(),
            "accepted {value:?}"
        );
    }
    assert_eq!(bytes(directory.path()), before);
    assert_eq!(sink.append_attempt_count(), 1);
}

#[test]
fn empty_ack_keeps_no_exposure_and_no_decision_or_reward_event() {
    let (directory, sink) = sink_with_capacity(16);
    let retained = sink
        .append_prepared_assignment(assignment("empty", false))
        .expect("empty ACK");
    let selected = retained.selector(&owner(), 7).expect("selector");
    assert!(!selected.context_exposed);
    assert_eq!(selected.published_context_digest, None);
    let before = bytes(directory.path());
    let observed = sink
        .current_assignment_selector(&owner(), &selected)
        .expect("current empty assignment");
    assert!(!observed.selector.context_exposed);
    let snapshot = sink.snapshot_for_test();
    assert_eq!(snapshot.records().len(), 1);
    assert!(
        matches!(&snapshot.records()[0].event, codex_hepta_learning_ledger::LedgerEvent::RetrievalAssignment(fact) if !fact.context_exposed)
    );
    assert_eq!(bytes(directory.path()), before);
}
