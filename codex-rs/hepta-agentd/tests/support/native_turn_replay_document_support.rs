//! Decode only ordinary transport data for equality checks, never a Native capability.
use codex_hepta_codex_adapter::AppServerRequestBinding;
use codex_hepta_codex_adapter::CodexOperationIntent;
use codex_hepta_infer_worker_host::native_app_server::NativeObservedTurnV1;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;

use crate::TestResult;

pub(super) fn assert_same(left: &NativeObservedTurnV1, right: &NativeObservedTurnV1) {
    assert_eq!(left.owner(), right.owner());
    assert_eq!(left.generation(), right.generation());
    assert_eq!(left.binding(), right.binding());
    assert_eq!(left.request_payload(), right.request_payload());
    assert_eq!(left.terminal_payload(), right.terminal_payload());
    assert_eq!(left.output_payload(), right.output_payload());
    assert_eq!(left.mcp_projection().map(|value| (value.digest(), value.payload())),
        right.mcp_projection().map(|value| (value.digest(), value.payload())));
    assert_eq!(left.digest(), right.digest());
    assert_eq!(right.authority(), AuthorityPosture::DENY_ALL);
}

pub(super) fn check_document(content: &str, observed: &NativeObservedTurnV1) -> TestResult<()> {
    let value: serde_json::Value = serde_json::from_str(content)?;
    let text = |key: &str| value[key].as_str().unwrap().to_owned();
    let number = |key: &str| value[key].as_u64().unwrap();
    let bytes = |key: &str| serde_json::from_value::<Vec<u8>>(value[key].clone()).unwrap();
    let digest = |key: &str| Digest32::from_array(bytes(key).try_into().unwrap());
    let id = |key: &str| StableId::new(text(key)).unwrap();
    if let Some(projection) = observed.mcp_projection() {
        assert_eq!(text("profile"), "hepta.native.observed-turn-memory.public-mcp.v2");
        assert_eq!(bytes("mcp_projection_payload"), projection.payload());
    } else {
        assert_eq!(text("profile"), "hepta.native.observed-turn-memory.v1");
        assert!(value.get("mcp_projection_payload").is_none());
    }
    assert_eq!(text("owner"), observed.owner().as_str());
    assert_eq!(number("generation"), observed.generation());
    assert_eq!(digest("observation_digest"), observed.digest());
    assert_eq!(bytes("request_payload"), observed.request_payload());
    assert_eq!(bytes("terminal_payload"), observed.terminal_payload());
    assert_eq!(bytes("output_payload"), observed.output_payload());
    let untrusted_intent = CodexOperationIntent {
        operation_id: id("operation_id"),
        thread_id: id("thread_id"),
        method_id: id("method_id"),
        payload_digest: digest("payload_digest"),
        lease_payload_digest: digest("lease_payload_digest"),
        deadline_ms: number("deadline_ms"),
        app_server_binding: Some(AppServerRequestBinding {
            source_admission_digest: digest("source_admission_digest"),
            agent_generation: Generation::new(number("agent_generation")).unwrap(),
            session_id: id("session_id"),
            client_user_message_id: id("client_user_message_id"),
            user_input_digest: digest("user_input_digest"),
            protocol_id: id("protocol_id"),
            app_server_version: text("app_server_version"),
            codex_home_digest: digest("codex_home_digest"),
            connection_id: number("connection_id"),
        }),
    };
    assert_eq!(&untrusted_intent, observed.binding());
    Ok(())
}
