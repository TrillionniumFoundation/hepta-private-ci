use super::*;
use crate::AgentdMethod;
use crate::AgentdRequest;

fn packet() -> AutomationPonPacketV1 {
    AutomationPonPacketV1 {
        relative_path: "receipts/accept.packet".to_string(),
        byte_length: 49_733,
        payload_sha256: Sha256Digest::for_bytes(&vec![0xa5; 49_733]),
    }
}

#[test]
fn packet_paths_and_lengths_are_bounded_and_wire_fields_are_strict()
-> Result<(), Box<dyn std::error::Error>> {
    let valid = packet();
    assert!(valid.validate().is_ok());
    for path in [
        "",
        "/accept.packet",
        "../accept.packet",
        "a/../b",
        "a/./b",
        "a//b",
        "a/",
        "a\\b",
        "C:packet",
        "a\0b",
    ] {
        let mut invalid = valid.clone();
        invalid.relative_path = path.to_string();
        assert!(invalid.validate().is_err(), "{path:?}");
    }
    let mut invalid = valid.clone();
    invalid.relative_path = "a".repeat(4097);
    assert!(invalid.validate().is_err());
    for length in [
        0,
        MAX_EFFECT_RECONCILIATION_PAYLOAD_BYTES as u64 + 1,
        u64::MAX,
    ] {
        let mut invalid = valid.clone();
        invalid.byte_length = length;
        assert!(invalid.validate().is_err());
    }
    let encoded = serde_json::to_string(&valid)?;
    let duplicate = encoded.replacen('{', "{\"byte_length\":1,", 1);
    assert!(serde_json::from_str::<AutomationPonPacketV1>(&duplicate).is_err());
    let mut unknown = serde_json::to_value(&valid)?;
    unknown["root"] = serde_json::json!("/caller/root");
    assert!(serde_json::from_value::<AutomationPonPacketV1>(unknown).is_err());
    Ok(())
}

#[test]
fn packet_request_is_additive_and_does_not_rebudget_legacy_methods()
-> Result<(), Box<dyn std::error::Error>> {
    let packet = packet();
    let intent = AuthorizedEffectIntent {
        run_id: "run-effect".to_string(),
        step_id: "effect".to_string(),
        attempt: 1,
        operation_id: "provider.deliver".to_string(),
        subject_id: "019153a4-3088-7e03-a56a-9b1964f75ddd".to_string(),
        destination_id: "provider:fixture".to_string(),
        payload_digest: packet.payload_sha256.clone(),
        final_use_scope_digest: Sha256Digest::for_bytes(b"scope"),
        policy_generation: 1,
        expected_predecessor_digest: None,
        dependencies: Vec::new(),
        compensation_for: None,
    };
    let grant = SignedFinalUseGrant {
        grant: codex_hepta_contracts::FinalUseGrant {
            schema_version: 1,
            signer_id: "security-owner".to_string(),
            authority_epoch: 1,
            grant_id: "effect-grant".to_string(),
            nonce: [7; 32],
            binding: intent.final_use_binding()?,
            not_before_unix_ms: 1,
            expires_at_unix_ms: 1001,
        },
        signature: vec![9; 64],
    };
    let request = AgentdRequest::automation_resume_pon_packet_v1(
        11,
        3,
        intent.clone(),
        packet,
        grant.clone(),
        "effect-command".to_string(),
    );
    let encoded = serde_json::to_vec(&request)?;
    assert!((encoded.len() as u64) < crate::MAX_CONTROL_FRAME_BYTES);
    assert_eq!(serde_json::from_slice::<AgentdRequest>(&encoded)?, request);
    assert_eq!(request.method.pon_packet_control_timeout_ms(), Some(65_000));
    let mut unknown = serde_json::to_value(&request)?;
    unknown["method"]["packet"]["wire_payload_hex"] = serde_json::json!("00");
    assert!(serde_json::from_value::<AgentdRequest>(unknown).is_err());
    for legacy in [
        AgentdMethod::Health,
        AgentdMethod::AutomationExecuteEffect {
            intent,
            wire_payload_hex: "00".to_string(),
            signed_grant: grant,
            command_id: "legacy".to_string(),
        },
        AgentdMethod::AutomationReconcileEffect {
            run_id: "run".to_string(),
            step_id: "step".to_string(),
            attempt: 1,
        },
        AgentdMethod::AutomationObserveEffectChainV1 {
            run_id: "run".to_string(),
            step_id: "step".to_string(),
            attempt: 1,
        },
    ] {
        assert_eq!(legacy.pon_packet_control_timeout_ms(), None);
    }
    Ok(())
}
