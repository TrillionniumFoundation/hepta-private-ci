//! Original source wire tests retained beside current extensions.
use super::*;

#[test]
fn automation_wire_round_trip_is_strict_and_bounded() {
    let mut draft = AutomationTaskDraft::new(
        "019153a4-3088-7e03-a56a-9b1964f75ddd",
        "x".repeat(32 * 1024),
        codex_hepta_automation::AutomationSchedule::Once,
        123,
        100,
    );
    draft.task_id =
        AutomationTaskId::parse("019153a4-3088-7000-a56a-9b1964f75001").expect("task id");
    let request = AgentdRequest::automation_create(9, 3, draft);
    let bytes = serde_json::to_vec(&request).expect("serialize request");
    assert!(bytes.len() as u64 <= MAX_CONTROL_FRAME_BYTES);
    assert_eq!(
        serde_json::from_slice::<AgentdRequest>(&bytes).expect("parse request"),
        request
    );
    let schedule = codex_hepta_automation::AutomationCalendarScheduleV2 {
        timezone_id: "Etc/UTC".to_string(),
        tzdb_digest: Sha256Digest::for_bytes(b"tzdb-test"),
        start_at_utc_ms: 123,
        end_at_utc_ms: Some(86_400_123),
        every_days: 1,
        local_time_ms: 123,
        dst_gap_policy: codex_hepta_automation::AutomationDstGapPolicy::Skip,
        dst_overlap_policy: codex_hepta_automation::AutomationDstOverlapPolicy::First,
        clock_profile: codex_hepta_automation::AutomationTimeZoneProfileV1 {
            timezone_id: "Etc/UTC".to_string(),
            tzdb_digest: Sha256Digest::for_bytes(b"tzdb-test"),
            valid_from_utc_ms: 0,
            valid_until_utc_ms: 172_800_000,
            initial_offset_seconds: 0,
            transitions: Vec::new(),
        },
    };
    let calendar = AgentdRequest::automation_create_calendar_v2(
        10,
        3,
        AutomationTaskDraft::new(
            "019153a4-3088-7e03-a56a-9b1964f75ddd",
            "calendar task",
            codex_hepta_automation::AutomationSchedule::Once,
            123,
            100,
        ),
        schedule,
        codex_hepta_automation::AutomationMissedRunPolicy::Coalesce,
        codex_hepta_automation::AutomationOverlapPolicy::Forbid,
    );
    let calendar_bytes = serde_json::to_vec(&calendar).expect("serialize calendar request");
    assert!(calendar_bytes.len() as u64 <= MAX_CONTROL_FRAME_BYTES);
    assert_eq!(
        serde_json::from_slice::<AgentdRequest>(&calendar_bytes).expect("parse calendar request"),
        calendar
    );
}

#[test]
fn automation_effect_wire_round_trip_is_strict_and_bounded() {
    let payload = b"{\"effect\":\"test\"}";
    let payload_digest = Sha256Digest::for_bytes(payload);
    let intent = AuthorizedEffectIntent {
        run_id: "run-effect".to_string(),
        step_id: "effect".to_string(),
        attempt: 1,
        operation_id: "provider.deliver".to_string(),
        subject_id: "019153a4-3088-7e03-a56a-9b1964f75ddd".to_string(),
        destination_id: "provider:fixture".to_string(),
        payload_digest,
        final_use_scope_digest: Sha256Digest::for_bytes(b"scope"),
        policy_generation: 1,
        expected_predecessor_digest: None,
        dependencies: Vec::new(),
        compensation_for: None,
    };
    let binding = intent.final_use_binding().expect("binding");
    let signed_grant = SignedFinalUseGrant {
        grant: codex_hepta_contracts::FinalUseGrant {
            schema_version: 1,
            signer_id: "security-owner".to_string(),
            authority_epoch: 1,
            grant_id: "effect-grant".to_string(),
            nonce: [7_u8; 32],
            binding,
            not_before_unix_ms: 1,
            expires_at_unix_ms: 1_001,
        },
        signature: vec![9_u8; 64],
    };
    let wire_payload_hex = payload
        .iter()
        .flat_map(|byte| format!("{byte:02x}").chars().collect::<Vec<_>>())
        .collect::<String>();
    #[derive(Serialize)]
    struct UnboxedEffectMethod {
        #[serde(rename = "type")]
        kind: &'static str,
        intent: AuthorizedEffectIntent,
        wire_payload_hex: String,
        signed_grant: SignedFinalUseGrant,
        command_id: String,
    }
    #[derive(Serialize)]
    struct UnboxedEffectRequest {
        schema_version: u32,
        request_id: u64,
        spawn_generation: u64,
        method: UnboxedEffectMethod,
    }
    let original_bytes = serde_json::to_vec(&UnboxedEffectRequest {
        schema_version: AGENTD_CONTROL_SCHEMA_VERSION,
        request_id: 11,
        spawn_generation: 3,
        method: UnboxedEffectMethod {
            kind: "automation_execute_effect",
            intent: intent.clone(),
            wire_payload_hex: wire_payload_hex.clone(),
            signed_grant: signed_grant.clone(),
            command_id: "effect-command".to_string(),
        },
    })
    .expect("serialize original by-value effect layout");
    let request = AgentdRequest::automation_execute_effect(
        11,
        3,
        intent,
        wire_payload_hex,
        signed_grant,
        "effect-command".to_string(),
    );
    let bytes = serde_json::to_vec(&request).expect("serialize effect request");
    assert_eq!(
        bytes, original_bytes,
        "heap placement must preserve wire bytes"
    );
    assert!(
        std::mem::size_of::<AgentdMethod>() < 512,
        "control envelope variant must not inline giant signed grants"
    );
    assert!(bytes.len() as u64 <= MAX_CONTROL_FRAME_BYTES);
    assert_eq!(
        serde_json::from_slice::<AgentdRequest>(&bytes).expect("parse effect request"),
        request
    );
    let mut unknown = serde_json::to_value(&request).expect("effect JSON");
    unknown["method"]["unexpected"] = serde_json::json!(true);
    assert!(serde_json::from_value::<AgentdRequest>(unknown).is_err());
    let mut missing_grant = serde_json::to_value(&request).expect("effect JSON");
    missing_grant["method"]["signed_grant"] = serde_json::Value::Null;
    assert!(serde_json::from_value::<AgentdRequest>(missing_grant).is_err());
    let response = AgentdPayload::AutomationEffectReconcile(AutomationEffectReconcileSnapshot {
        state: AutomationEffectReconcileState::Indeterminate,
        effect: None,
        chain: None,
    });
    let response_bytes = serde_json::to_vec(&response).expect("serialize effect response");
    assert_eq!(
        serde_json::from_slice::<AgentdPayload>(&response_bytes).expect("parse effect response"),
        response
    );
}

#[test]
fn memory_federation_control_is_typed_strict_and_bounded() {
    let consumer = AgentId::parse("019153a4-3088-7e03-a56a-9b1964f75dd3").expect("consumer id");
    let grant = AgentdRequest::memory_federation_grant(
        10,
        3,
        consumer,
        MemoryFederationScopeKind::WorkspacePrivate,
        3_600,
    );
    let grant_bytes = serde_json::to_vec(&grant).expect("serialize grant");
    assert!(grant_bytes.len() as u64 <= MAX_CONTROL_FRAME_BYTES);
    assert_eq!(
        serde_json::from_slice::<AgentdRequest>(&grant_bytes).expect("parse grant"),
        grant
    );
    let capability_id =
        MemoryFederationCapabilityId::parse(format!("federation:v1:{}", "a".repeat(64)))
            .expect("capability id");
    let revoke = AgentdRequest::memory_federation_revoke(11, 3, capability_id);
    let revoke_bytes = serde_json::to_vec(&revoke).expect("serialize revoke");
    assert!(revoke_bytes.len() as u64 <= MAX_CONTROL_FRAME_BYTES);
    assert_eq!(
        serde_json::from_slice::<AgentdRequest>(&revoke_bytes).expect("parse revoke"),
        revoke
    );
    let malformed = String::from_utf8(revoke_bytes)
        .expect("utf8")
        .replace(&"a".repeat(64), "not-a-digest");
    assert!(serde_json::from_str::<AgentdRequest>(&malformed).is_err());
}

#[test]
fn run_lifecycle_wire_round_trip_is_strict_and_bounded() {
    let snapshot = AgentRunSnapshot {
        run_id: "run.1".to_string(),
        request_digest: "1".repeat(64),
        objective_digest: "2".repeat(64),
        body_digest: "3".repeat(64),
        artifact_set_digest: "4".repeat(64),
        authority_epoch: 7,
        generation: 4,
        fence_digest: "7".repeat(64),
        deadline_ms: 9_999,
    };
    let start = AgentdRequest::run_start(12, 3, snapshot.clone());
    let start_bytes = serde_json::to_vec(&start).expect("serialize run start");
    assert!(start_bytes.len() as u64 <= MAX_CONTROL_FRAME_BYTES);
    assert_eq!(
        serde_json::from_slice::<AgentdRequest>(&start_bytes).expect("parse run start"),
        start
    );
    let attachment = AgentContextAttachment {
        run_id: snapshot.run_id.clone(),
        request_digest: snapshot.request_digest.clone(),
        objective_digest: snapshot.objective_digest.clone(),
        body_digest: snapshot.body_digest.clone(),
        artifact_set_digest: snapshot.artifact_set_digest.clone(),
        authority_epoch: snapshot.authority_epoch,
        generation: snapshot.generation,
        fence_digest: snapshot.fence_digest.clone(),
        deadline_ms: snapshot.deadline_ms,
        context_digest: "5".repeat(64),
        compilation_receipt_digest: "6".repeat(64),
    };
    let attach = AgentdRequest::run_attach_context(13, 3, 1, attachment);
    let attach_bytes = serde_json::to_vec(&attach).expect("serialize attachment");
    assert!(attach_bytes.len() as u64 <= MAX_CONTROL_FRAME_BYTES);
    assert_eq!(
        serde_json::from_slice::<AgentdRequest>(&attach_bytes).expect("parse attachment"),
        attach
    );
    let cancel =
        AgentdRequest::run_cancel(14, 3, snapshot.run_id, 2, "operator_request".to_string());
    let cancel_bytes = serde_json::to_vec(&cancel).expect("serialize cancellation");
    assert!(cancel_bytes.len() as u64 <= MAX_CONTROL_FRAME_BYTES);
    assert_eq!(
        serde_json::from_slice::<AgentdRequest>(&cancel_bytes).expect("parse cancellation"),
        cancel
    );
    let release = AgentdRequest::run_release_closed(16, 4, "run.1".to_string(), 10);
    let release_bytes = serde_json::to_vec(&release).expect("serialize release");
    assert!(release_bytes.len() as u64 <= MAX_CONTROL_FRAME_BYTES);
    assert_eq!(
        serde_json::from_slice::<AgentdRequest>(&release_bytes).expect("parse release"),
        release
    );
}
