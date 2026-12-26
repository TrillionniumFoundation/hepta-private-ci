use super::*;
use crate::AgentdMethod;
use crate::AgentdPayload;
use codex_hepta_contracts::AgentId;
use pretty_assertions::assert_eq;

fn selector() -> CognitiveRetrievalAssignmentSelectorV1 {
    CognitiveRetrievalAssignmentSelectorV1 {
        schema_version: 1,
        owner_agent_id: AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12").expect("owner"),
        owner_generation: 7,
        publication_id: "a".repeat(64),
        original_request_id: 3,
        ledger_binding_digest: "b".repeat(64),
        record_id: format!("retrieval-assignment-v2:{}", "c".repeat(64)),
        episode_id: format!("retrieval-episode-v2:3:{}", "a".repeat(64)),
        sequence: 1,
        event_digest: "d".repeat(64),
        predecessor_chain_digest: "0".repeat(64),
        chain_digest: "e".repeat(64),
        context_exposed: true,
        published_context_digest: Some("f".repeat(64)),
    }
}

fn legacy() -> CognitiveContextRevalidation {
    CognitiveContextRevalidation {
        snapshot_digest: "1".repeat(64),
        read_digest: "2".repeat(64),
        verified_item_count: 1,
    }
}

#[test]
fn legacy_revalidation_stays_exact_and_rejects_an_added_optional_selector() {
    let value = serde_json::to_value(legacy()).expect("old shape");
    assert_eq!(value.as_object().expect("object").len(), 3);
    assert_eq!(
        serde_json::from_value::<CognitiveContextRevalidation>(value.clone()).expect("old decode"),
        legacy()
    );
    let mut extended = value;
    extended["retrieval_assignment"] = serde_json::to_value(selector()).expect("selector");
    assert!(serde_json::from_value::<CognitiveContextRevalidation>(extended).is_err());
    let old_payload = AgentdPayload::CognitiveContextRevalidated(legacy());
    let encoded = serde_json::to_value(&old_payload).expect("old payload");
    assert_eq!(encoded["type"], "cognitive_context_revalidated");
    assert!(encoded.get("retrieval_assignment").is_none());
    assert_eq!(
        serde_json::from_value::<AgentdPayload>(encoded).expect("roundtrip"),
        old_payload
    );
}

#[test]
fn explicit_ack_and_current_methods_roundtrip_without_changing_legacy_tags() {
    let acknowledgment = CognitiveContextAcknowledgmentV1 {
        schema_version: 1,
        revalidation: legacy(),
        retrieval_assignment: Some(selector()),
    };
    acknowledgment.validate().expect("valid acknowledgment");
    let payload = AgentdPayload::CognitiveContextAcknowledgedV1(acknowledgment);
    let encoded = serde_json::to_value(&payload).expect("payload");
    assert_eq!(encoded["type"], "cognitive_context_acknowledged_v1");
    assert_eq!(
        serde_json::from_value::<AgentdPayload>(encoded).expect("roundtrip"),
        payload
    );
    let method = AgentdMethod::CognitiveRetrievalAssignmentCurrentV1 {
        selector: selector(),
    };
    let encoded = serde_json::to_value(&method).expect("method");
    assert_eq!(encoded["type"], "cognitive_retrieval_assignment_current_v1");
    assert_eq!(
        serde_json::from_value::<AgentdMethod>(encoded).expect("roundtrip"),
        method
    );
}

#[test]
fn missing_selector_is_explicit_and_does_not_imply_an_empty_learning_fact() {
    let acknowledgment = CognitiveContextAcknowledgmentV1 {
        schema_version: 1,
        revalidation: legacy(),
        retrieval_assignment: None,
    };
    acknowledgment
        .validate()
        .expect("no configured learning evidence");
    let encoded = serde_json::to_value(&acknowledgment).expect("encode");
    assert!(encoded["retrieval_assignment"].is_null());
    assert_eq!(
        serde_json::from_value::<CognitiveContextAcknowledgmentV1>(encoded).expect("decode"),
        acknowledgment
    );
    let mut empty = selector();
    empty.context_exposed = false;
    empty.published_context_digest = None;
    empty.validate().expect("historical empty ACK");
}

#[test]
fn future_version_wrong_episode_and_malformed_digest_fail_validation() {
    let mut values = Vec::new();
    let mut value = selector();
    value.schema_version = 2;
    values.push(value);
    let mut value = selector();
    value.owner_generation = 0;
    values.push(value);
    let mut value = selector();
    value.sequence = 0;
    values.push(value);
    let mut value = selector();
    value.original_request_id += 1;
    values.push(value);
    let mut value = selector();
    value.publication_id = "A".repeat(64);
    values.push(value);
    let mut value = selector();
    value.event_digest = "0".repeat(64);
    values.push(value);
    let mut value = selector();
    value.predecessor_chain_digest = "a".repeat(64);
    values.push(value);
    let mut value = selector();
    value.context_exposed = false;
    values.push(value);
    for value in values {
        assert!(value.validate().is_err(), "accepted {value:?}");
    }
    let mut encoded = serde_json::to_value(selector()).expect("encode");
    encoded["reward"] = serde_json::json!(1);
    assert!(serde_json::from_value::<CognitiveRetrievalAssignmentSelectorV1>(encoded).is_err());
}

#[test]
fn current_observation_requires_real_witness_coverage_and_exact_equal_height_chain() {
    let mut observed = CognitiveRetrievalAssignmentCurrentV1 {
        schema_version: 1,
        selector: selector(),
        witness_sequence: 1,
        witness_chain_digest: "e".repeat(64),
    };
    observed.validate().expect("covered");
    observed.witness_sequence = 0;
    assert!(observed.validate().is_err());
    observed.witness_sequence = 1;
    observed.witness_chain_digest = "d".repeat(64);
    assert!(observed.validate().is_err());
    observed.witness_sequence = 2;
    observed
        .validate()
        .expect("later witness is a separate historical observation");
}

#[test]
fn original_protocol_export_is_the_shared_selector_contract() {
    // These assignments must compile without conversions: callers retain the
    // original Rust type while the schema owner is below Agentd composition.
    let shared: codex_hepta_contracts::CognitiveRetrievalAssignmentSelectorV1 = selector();
    let public: crate::CognitiveRetrievalAssignmentSelectorV1 = shared.clone();
    assert_eq!(public, shared);

    let selector_wire = serde_json::to_string(&shared).expect("shared selector wire");
    let method = AgentdMethod::CognitiveRetrievalAssignmentCurrentV1 { selector: public };
    let expected_method = format!(
        r#"{{"type":"cognitive_retrieval_assignment_current_v1","selector":{selector_wire}}}"#
    );
    assert_eq!(
        serde_json::to_string(&method).expect("method wire"),
        expected_method
    );
    assert_eq!(
        serde_json::from_str::<AgentdMethod>(&expected_method).expect("original method decode"),
        method
    );

    let acknowledgment = CognitiveContextAcknowledgmentV1 {
        schema_version: 1,
        revalidation: legacy(),
        retrieval_assignment: Some(shared),
    };
    let revalidation_wire = serde_json::to_string(&legacy()).expect("legacy revalidation wire");
    let expected_ack = format!(
        r#"{{"type":"cognitive_context_acknowledged_v1","schema_version":1,"revalidation":{revalidation_wire},"retrieval_assignment":{selector_wire}}}"#
    );
    let payload = AgentdPayload::CognitiveContextAcknowledgedV1(acknowledgment);
    assert_eq!(
        serde_json::to_string(&payload).expect("ACK wire"),
        expected_ack
    );
    assert_eq!(
        serde_json::from_str::<AgentdPayload>(&expected_ack).expect("original ACK decode"),
        payload
    );
}
