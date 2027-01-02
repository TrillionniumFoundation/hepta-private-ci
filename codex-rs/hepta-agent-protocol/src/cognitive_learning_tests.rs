use super::*;
use crate::AGENTD_CONTROL_SCHEMA_VERSION;
use crate::AgentdMethod;
use crate::AgentdPayload;
use crate::AgentdRequest;
use crate::AgentdResponse;
use crate::MAX_CONTROL_FRAME_BYTES;

fn owner() -> AgentId {
    AgentId::parse("00000000-0000-4000-8000-000000000141").expect("owner")
}

#[test]
fn separately_versioned_methods_keep_schema_two_and_strict_fields() {
    let request = AgentdRequest {
        schema_version: AGENTD_CONTROL_SCHEMA_VERSION,
        request_id: 81,
        spawn_generation: 9,
        method: AgentdMethod::CognitiveRetrievalCommitStatusV2 {
            query: CognitiveRetrievalCommitQueryV2 {
                ledger_binding_digest: Sha256Digest::for_bytes(b"original ledger"),
                original_body_generation: 3,
                operation_id: "retrieval:original".into(),
                request_digest: Sha256Digest::for_bytes(b"original input"),
            },
        },
    };
    let bytes = serde_json::to_vec(&request).expect("wire");
    assert_eq!(
        serde_json::from_slice::<AgentdRequest>(&bytes).expect("parse"),
        request
    );
    let mut extra = serde_json::to_value(&request).expect("value");
    extra["method"]["query"]["context"] = serde_json::json!("invented old body");
    assert!(serde_json::from_value::<AgentdRequest>(extra).is_err());
    for field in ["ledger_binding_digest", "request_digest"] {
        let mut invalid_pin = serde_json::to_value(&request).expect("value");
        invalid_pin["method"]["query"][field] = serde_json::json!("bad");
        assert!(serde_json::from_value::<AgentdRequest>(invalid_pin).is_err());
    }
    let initial = AgentdRequest {
        method: AgentdMethod::CognitiveContextWithLearningV2 {
            operation_id: "retrieval:original".into(),
            query: "original".into(),
            limit: 1,
            expected_ledger_binding_digest: Sha256Digest::for_bytes(b"original ledger"),
        },
        ..request
    };
    let initial_bytes = serde_json::to_vec(&initial).expect("initial wire");
    assert_eq!(
        serde_json::from_slice::<AgentdRequest>(&initial_bytes).expect("parse"),
        initial
    );
    let mut invalid_pin = serde_json::to_value(&initial).expect("initial value");
    invalid_pin["method"]["expected_ledger_binding_digest"] = serde_json::json!("bad");
    assert!(serde_json::from_value::<AgentdRequest>(invalid_pin).is_err());
    let old = serde_json::json!({
        "schema_version":2,"request_id":1,"spawn_generation":1,
        "method":{"type":"cognitive_context","query":"original","limit":1}
    });
    assert!(serde_json::from_value::<AgentdRequest>(old.clone()).is_ok());
    let mut changed_old = old;
    changed_old["method"]["expected_ledger_binding_digest"] = serde_json::json!("a".repeat(64));
    assert!(serde_json::from_value::<AgentdRequest>(changed_old).is_err());
}

#[test]
fn maximum_owner_assignment_and_bounded_context_fit_original_frame() {
    // Mechanical upper-width wire fixture, not an authenticated ledger fact.
    let digest = "f".repeat(64);
    let assignment = RetrievalAssignmentV2 {
        cue_digest: digest.clone(),
        policy_digest: digest.clone(),
        source_completeness_digest: digest.clone(),
        candidate_union_digest: digest.clone(),
        recall_packet_digest: digest.clone(),
        enumerated_candidate_digests: vec![digest.clone(); 512],
        legal_candidate_indices: (0..512).collect(),
        selected_candidate_indices: (0..512).collect(),
        delivered_candidate_indices: (0..512).collect(),
        context_exposed: true,
        published_context_digest: Some(digest.clone()),
        omitted_by_policy_limits: u32::MAX,
        assignment_propensity_q32: u64::MAX,
        downstream_policy_digest: Some(digest.clone()),
        delivery_propensity_q32: u64::MAX,
        candidate_set_complete: false,
        support_digest: digest.clone(),
    };
    let mut context = CognitiveContextSnapshot {
        snapshot_digest: digest.clone(),
        read_digest: digest.clone(),
        omitted_records: u64::MAX,
        items: vec![crate::CognitiveContextItem {
            memory_id: "m".repeat(256),
            revision: u64::MAX,
            content: "x".repeat(7_000),
            content_sha256: digest.clone(),
        }],
        plan: Some(crate::CognitiveContextPlan {
            evaluated_context_digest: digest.clone(),
            plan_receipt_digest: digest.clone(),
            read_allowed: true,
        }),
    };
    let encoded = serde_json::to_vec(&context).expect("context").len();
    let headroom = crate::MAX_COGNITIVE_CONTEXT_BYTES
        .checked_sub(encoded)
        .expect("fixture begins within the real Context bound");
    context.items[0].content.push_str(&"x".repeat(headroom));
    assert_eq!(
        serde_json::to_vec(&context).expect("maximal Context").len(),
        crate::MAX_COGNITIVE_CONTEXT_BYTES
    );
    let response = AgentdResponse {
        schema_version: 2,
        request_id: u64::MAX,
        agent_id: owner(),
        spawn_generation: u64::MAX,
        current_generation: u64::MAX,
        payload: AgentdPayload::CognitiveContextWithLearningV2(CognitiveContextWithLearningV2 {
            context: Some(context),
            learning: RetrievalCommitObservationV2 {
                key: RetrievalCommitKeyV2 {
                    owner_agent_id: owner(),
                    ledger_binding_digest: digest.clone(),
                    original_body_generation: u64::MAX,
                    operation_id: "o".repeat(128),
                    request_digest: digest.clone(),
                    record_id: format!("retrieval.v2:{digest}"),
                    episode_id: format!("retrieval-episode.v2:{digest}"),
                },
                evidence: RetrievalCommitEvidenceV2::Observed {
                    assignment,
                    original_predecessor: digest.clone(),
                    append: RetrievalAppendReceiptV2 {
                        sequence: u64::MAX,
                        event_digest: digest.clone(),
                        chain_digest: digest.clone(),
                        idempotent_replay: true,
                    },
                    witness: RetrievalWitnessV2 {
                        sequence: u64::MAX,
                        chain_digest: digest,
                        segment: Some(u64::MAX),
                        sealed: true,
                    },
                    witness_acknowledged: false,
                    prepared_assignment_matched: false,
                },
            },
            failure: Some(CognitiveLearningFailureV2::CurrentPermission),
        }),
    };
    let mut bytes = serde_json::to_vec(&response).expect("bounded response");
    bytes.push(b'\n');
    assert!((bytes.len() as u64) <= MAX_CONTROL_FRAME_BYTES);
    assert_eq!(
        serde_json::from_slice::<AgentdResponse>(&bytes).expect("parse"),
        response
    );
    let mut extra = serde_json::to_value(response).expect("value");
    extra["payload"]["learning"]["evidence"]["witness"]["authority"] = serde_json::json!(true);
    assert!(serde_json::from_value::<AgentdResponse>(extra).is_err());
}
