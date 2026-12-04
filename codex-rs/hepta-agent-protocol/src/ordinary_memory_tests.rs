use super::*;

#[test]
fn operator_metadata_roundtrips_but_raw_observation_fields_are_rejected() {
    let method = crate::AgentdMethod::OrdinaryMemory {
        request: OrdinaryMemoryControlV1::Commit {
            thread_id: "018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12".into(),
            query: OrdinaryMemoryQueryV1::new("{\"schema_version\":1}".into()).unwrap(),
        },
    };
    let wire = serde_json::to_vec(&method).unwrap();
    assert_eq!(
        serde_json::from_slice::<crate::AgentdMethod>(&wire).unwrap(),
        method
    );
    for field in [
        "raw_observation",
        "owner_agent_id",
        "verification",
        "replay_grant",
    ] {
        let mut request = serde_json::json!({"type":"ordinary_memory","request":{
            "action":"enable","thread_id":"018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12"
        }});
        request["request"][field] = serde_json::json!("untrusted");
        assert!(serde_json::from_value::<crate::AgentdMethod>(request).is_err());
    }
}

#[test]
fn wire_query_limit_and_historical_unknown_are_preserved() {
    assert!(OrdinaryMemoryQueryV1::new(String::new()).is_err());
    assert!(OrdinaryMemoryQueryV1::new("x".repeat(MAX_ORDINARY_MEMORY_QUERY_BYTES + 1)).is_err());
    let oversized = serde_json::json!({"action":"read_commit", "query":"x".repeat(MAX_ORDINARY_MEMORY_QUERY_BYTES + 1)});
    assert!(serde_json::from_value::<OrdinaryMemoryControlV1>(oversized).is_err());
    let query = OrdinaryMemoryQueryV1::new("{\"schema_version\":1}".into()).unwrap();
    for result in [
        OrdinaryMemoryResultV1::Submitted {
            query: query.clone(),
            acknowledgement_json: None,
        },
        OrdinaryMemoryResultV1::ReadBack {
            query,
            outcome: OrdinaryMemoryReadOutcomeV1::UnprovenHistoricalCommit,
        },
    ] {
        let response = crate::AgentdPayload::OrdinaryMemory(OrdinaryMemoryResponseV1 {
            owner_current_observed: false,
            result,
        });
        let wire = serde_json::to_vec(&response).unwrap();
        assert_eq!(
            serde_json::from_slice::<crate::AgentdPayload>(&wire).unwrap(),
            response
        );
    }
}
