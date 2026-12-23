use super::*;
use crate::AGENTD_CONTROL_SCHEMA_VERSION;
use crate::AgentdMethod;
use crate::AgentdRequest;

#[test]
fn explicit_replay_wire_rejects_caller_owner_or_recall_substitution() {
    let request = AgentdRequest {
        schema_version: AGENTD_CONTROL_SCHEMA_VERSION,
        request_id: 7,
        spawn_generation: 3,
        method: AgentdMethod::MemoryReplayGrant {
            request: SharedReplayGrantRequestV1 {
                memory_id: format!("memory:v2:{}", "a".repeat(/*n*/ 64)),
                memory_revision: 2,
                content_sha256: Sha256Digest::for_bytes(b"source"),
                owner_scope: MemoryFederationScopeKind::AgentPrivate,
                consumer_agent_id: AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12").unwrap(),
                consumer_workspace_sha256: Sha256Digest::for_bytes(b"workspace"),
                parameter_scope: "head.code".into(),
                artifact_consumer: AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12").unwrap(),
                expires_at_unix_seconds: 99,
                expected_policy_revision: 0,
            },
        },
    };
    let value = serde_json::to_value(&request).unwrap();
    assert_eq!(
        serde_json::from_value::<AgentdRequest>(value.clone()).unwrap(),
        request
    );
    for (key, replacement) in [
        ("owner_agent_id", "caller-selected-owner"),
        ("purpose", "recall"),
    ] {
        let mut changed = value.clone();
        changed["method"]["request"][key] = serde_json::json!(replacement);
        assert!(serde_json::from_value::<AgentdRequest>(changed).is_err());
    }
    let mut changed = value;
    changed["method"]["type"] = serde_json::json!("memory_federation_grant");
    assert!(serde_json::from_value::<AgentdRequest>(changed).is_err());
}

#[test]
fn replay_withdrawal_is_a_distinct_bounded_wire_request() {
    let request = AgentdRequest {
        schema_version: AGENTD_CONTROL_SCHEMA_VERSION,
        request_id: 8,
        spawn_generation: 3,
        method: AgentdMethod::MemoryReplayRevoke {
            request: SharedReplayRevokeRequestV1 {
                policy_id: Sha256Digest::for_bytes(b"policy"),
                expected_policy_revision: 2,
                owner_scope: MemoryFederationScopeKind::WorkspacePrivate,
            },
        },
    };
    let bytes = serde_json::to_vec(&request).unwrap();
    assert_eq!(
        serde_json::from_slice::<AgentdRequest>(&bytes).unwrap(),
        request
    );
    let mut changed = serde_json::from_slice::<serde_json::Value>(&bytes).unwrap();
    changed["method"]["request"]["policy_id"] = serde_json::json!("not-a-policy-digest");
    assert!(serde_json::from_value::<AgentdRequest>(changed).is_err());
}
