use super::*;
use crate::AgentdMethod;
use crate::AgentdPayload;
use crate::AgentdRequest;
use crate::AutomationEffectReconcileSnapshot;
use crate::MAX_CONTROL_FRAME_BYTES;
use serde_json::json;

#[test]
fn observation_request_is_versioned_and_accepts_only_durable_identity() {
    let request = AgentdRequest::automation_observe_effect_chain_v1(
        /*request_id*/ 7,
        /*spawn_generation*/ 3,
        "run".into(),
        "step".into(),
        /*attempt*/ 1,
    );
    let wire = serde_json::to_vec(&request).expect("encode request");
    assert!(wire.len() as u64 <= MAX_CONTROL_FRAME_BYTES);
    assert_eq!(
        serde_json::from_slice::<AgentdRequest>(&wire).expect("strict request"),
        request
    );
    let method = serde_json::to_value(&request.method).expect("method");
    assert_eq!(
        method,
        json!({
            "type":"automation_observe_effect_chain_v1", "run_id":"run", "step_id":"step", "attempt":1,
        })
    );
    for forbidden in [
        "wire_payload_hex",
        "chain_binary",
        "chain_store",
        "destination_id",
    ] {
        let mut changed = method.clone();
        changed[forbidden] = json!("caller-controlled");
        assert!(
            serde_json::from_value::<AgentdMethod>(changed).is_err(),
            "{forbidden} became a selector"
        );
    }
}

#[test]
fn unavailable_chain_observation_does_not_extend_v1_reconcile_or_prove_absence() {
    let snapshot = AutomationEffectChainSnapshotV1 {
        run_id: "run".into(),
        step_id: "step".into(),
        attempt: 1,
        observation: None,
    };
    let payload = AgentdPayload::AutomationEffectChainV1(snapshot.clone());
    let wire = serde_json::to_vec(&payload).expect("encode observation");
    assert_eq!(
        serde_json::from_slice::<AgentdPayload>(&wire).expect("observation roundtrip"),
        payload
    );
    let mut unsupported = json!({"state":"indeterminate","effect":null});
    unsupported["chain"] = serde_json::to_value(snapshot).expect("snapshot");
    assert!(serde_json::from_value::<AutomationEffectReconcileSnapshot>(unsupported).is_err());
}

#[test]
fn observations_require_exact_typed_occurrence_and_payload_binding() {
    let key = ProviderEffectKey::for_operation("pon:local", "run", "step").expect("key");
    let digest = Sha256Digest::for_bytes(b"packet");
    let snapshot = AutomationEffectChainObservationV3 {
        schema_version: 3,
        block_id: "01".repeat(32),
        stored_exact: false,
        block_height: None,
        block_chainwork_hex: None,
        active_tip: "02".repeat(32),
        active_tip_height: 7,
        active_tip_chainwork_hex: format!("{}03", "00".repeat(63)),
        active_chain_member: false,
        active_depth: None,
        active_work_depth_hex: None,
        active_membership_sql_lookups: None,
        active_membership_sql_budget: 1024,
        confirmation_policy_min_depth: 1,
        confirmation_policy_min_work_depth_hex: format!("{}01", "00".repeat(63)),
        confirmation_policy_satisfied: false,
        provider_effect_key: key,
        payload_sha256: digest,
        owner_generation: 1,
        local_target_only: true,
        global_absence_authority: false,
        confirmation_authority: false,
        finality_authority: false,
        execution_authority: false,
    };
    let original = serde_json::to_value(&snapshot).expect("observation");
    assert_eq!(
        serde_json::from_value::<AutomationEffectChainObservationV3>(original.clone())
            .expect("typed roundtrip"),
        snapshot
    );
    for field in ["provider_effect_key", "payload_sha256"] {
        let mut missing = original.clone();
        missing.as_object_mut().expect("object").remove(field);
        assert!(serde_json::from_value::<AutomationEffectChainObservationV3>(missing).is_err());
        let mut malformed = original.clone();
        malformed[field] = json!("invalid");
        assert!(serde_json::from_value::<AutomationEffectChainObservationV3>(malformed).is_err());
    }
}
