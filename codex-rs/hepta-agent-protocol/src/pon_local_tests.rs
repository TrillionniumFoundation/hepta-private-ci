use super::*;
use crate::AgentdRequest;
use codex_hepta_automation::AuthorizedEffectDependency;
use codex_hepta_automation::AuthorizedEffectIntent;
use codex_hepta_contracts::FinalUseBinding;
use codex_hepta_contracts::FinalUseGrant;
use codex_hepta_contracts::SignedFinalUseGrant;

#[test]
fn maximum_canonical_pon_envelope_includes_all_dependency_and_grant_fields() {
    let digest = Sha256Digest::parse("f".repeat(64)).expect("digest");
    let intent = AuthorizedEffectIntent {
        run_id: "r".repeat(256),
        step_id: "s".repeat(256),
        attempt: u32::MAX,
        operation_id: "o".repeat(128),
        subject_id: "z".repeat(128),
        destination_id: "z".repeat(128),
        payload_digest: digest.clone(),
        final_use_scope_digest: digest.clone(),
        policy_generation: u64::MAX,
        expected_predecessor_digest: Some(digest.clone()),
        dependencies: (0..128)
            .map(|index| AuthorizedEffectDependency {
                step_id: format!("{index:03}{}", "d".repeat(253)),
                state_digest: digest.clone(),
            })
            .collect(),
        compensation_for: Some("c".repeat(256)),
    };
    intent.digest().expect("valid intent field bounds");
    let mut too_long_operation = intent.clone();
    too_long_operation.operation_id = "o".repeat(256);
    assert!(too_long_operation.digest().is_err());
    let grant = FinalUseGrant {
        schema_version: 1,
        signer_id: "z".repeat(128),
        authority_epoch: u64::MAX,
        grant_id: "z".repeat(128),
        nonce: [255; 32],
        binding: FinalUseBinding {
            subject_id: "z".repeat(128),
            destination_id: "z".repeat(128),
            request_sha256: [255; 32],
            scope_sha256: [255; 32],
            payload_sha256: [255; 32],
        },
        not_before_unix_ms: u64::MAX - 300_000,
        expires_at_unix_ms: u64::MAX,
    };
    grant.signing_bytes().expect("valid grant field bounds");
    // Deliberately not a valid signature or packet. This tests the conservative
    // transport envelope; the authority and native owner validate real inputs.
    let request = AgentdRequest::automation_execute_effect(
        u64::MAX,
        u64::MAX,
        intent,
        "ff".repeat(MAX_PON_CLOSED_LOCAL_PACKET_BYTES),
        SignedFinalUseGrant {
            grant,
            signature: vec![255; 64],
        },
        "\"".repeat(256),
    );
    let canonical = serde_json::to_vec(&request).expect("serialize request");
    assert_eq!(canonical.len() + 1, 180_168);
    assert_eq!(
        canonical.len() + 1,
        MAX_PON_CLOSED_LOCAL_CONTROL_FRAME_BYTES as usize
    );
    assert!(canonical.len() + 1 > 160 * 1024);
    assert_eq!(crate::MAX_CONTROL_FRAME_BYTES, 65_536);
    assert_eq!(crate::MAX_AUTOMATION_EFFECT_WIRE_BYTES, 24 * 1024);
}

#[test]
fn http_reconcile_serialization_remains_unchanged() {
    let value = crate::AutomationEffectReconcileSnapshot {
        state: crate::AutomationEffectReconcileState::Indeterminate,
        effect: None,
        pon_local: None,
        pon_live: None,
    };
    assert_eq!(
        serde_json::to_string(&value).expect("serialize HTTP response"),
        r#"{"state":"indeterminate","effect":null}"#,
    );
}
