use super::*;
use std::assert_eq;

#[test]
fn effect_binding_has_strict_bounded_identity_and_round_trips() {
    let value = CodexEffectBinding {
        run_id: "run.1".to_string(),
        generation: 3,
        expected_revision: 2,
        request_digest: "1".repeat(/*n*/ 64),
        context_digest: "2".repeat(/*n*/ 64),
        compilation_receipt_digest: "3".repeat(/*n*/ 64),
    };
    value.validate().unwrap();
    let mut json = serde_json::to_value(&value).unwrap();
    assert_eq!(
        serde_json::from_value::<CodexEffectBinding>(json.clone()).unwrap(),
        value
    );
    json["terminal_observed"] = serde_json::json!(true);
    assert!(serde_json::from_value::<CodexEffectBinding>(json).is_err());
    for revision in [0, u64::MAX] {
        let mut changed = value.clone();
        changed.expected_revision = revision;
        assert!(changed.validate().is_err());
    }
    for digest in [
        "0".repeat(/*n*/ 64),
        "F".repeat(/*n*/ 64),
        "1".repeat(/*n*/ 65),
    ] {
        let mut changed = value.clone();
        changed.request_digest = digest;
        assert!(changed.validate().is_err());
    }
}

#[test]
fn effect_status_query_and_unknown_observation_round_trip_without_a_permit() {
    let binding = CodexEffectBinding {
        run_id: "run.1".to_string(),
        generation: 3,
        expected_revision: 2,
        request_digest: "1".repeat(64),
        context_digest: "2".repeat(64),
        compilation_receipt_digest: "3".repeat(64),
    };
    let request = crate::AgentdRequest {
        schema_version: crate::AGENTD_CONTROL_SCHEMA_VERSION,
        request_id: 11,
        spawn_generation: 3,
        method: crate::AgentdMethod::RunEffectStatus {
            binding: binding.clone(),
        },
    };
    let bytes = serde_json::to_vec(&request).unwrap();
    assert!(bytes.len() as u64 <= crate::MAX_CONTROL_FRAME_BYTES);
    assert_eq!(
        serde_json::from_slice::<crate::AgentdRequest>(&bytes).unwrap(),
        request
    );
    for receipt in [
        None,
        Some(CodexEffectReceipt {
            binding: binding.clone(),
            decision: CodexEffectDecision::Entered,
            reason: None,
            owner_revision: 3,
            idempotent: true,
        }),
        Some(CodexEffectReceipt {
            binding,
            decision: CodexEffectDecision::AbortedBeforeEffect,
            reason: Some("unsent".to_string()),
            owner_revision: 3,
            idempotent: true,
        }),
    ] {
        let response = crate::AgentdPayload::CodexEffectStatus { receipt };
        let bytes = serde_json::to_vec(&response).unwrap();
        assert!(bytes.len() as u64 <= crate::MAX_CONTROL_FRAME_BYTES);
        assert_eq!(
            serde_json::from_slice::<crate::AgentdPayload>(&bytes).unwrap(),
            response
        );
    }
}

#[test]
fn revision_winner_round_trips_original_owner_and_exact_historical_receipt() {
    let binding = CodexEffectBinding {
        run_id: "run.1".to_string(),
        generation: 3,
        expected_revision: 2,
        request_digest: "1".repeat(64),
        context_digest: "2".repeat(64),
        compilation_receipt_digest: "3".repeat(64),
    };
    let request = crate::AgentdRequest {
        schema_version: crate::AGENTD_CONTROL_SCHEMA_VERSION,
        request_id: 12,
        spawn_generation: 3,
        method: crate::AgentdMethod::RunRevisionStatus {
            binding: binding.clone(),
            expected_revision: 3,
        },
    };
    let bytes = serde_json::to_vec(&request).unwrap();
    assert_eq!(
        serde_json::from_slice::<crate::AgentdRequest>(&bytes).unwrap(),
        request
    );
    for (winner, phase, terminal_observed) in [
        (
            CodexRunRevisionWinner::State,
            crate::AgentRunPhase::Cancelling,
            false,
        ),
        (
            CodexRunRevisionWinner::Observation {
                phase: crate::AgentRunPhase::Indeterminate,
                terminal_observed: false,
            },
            crate::AgentRunPhase::Indeterminate,
            false,
        ),
        (
            CodexRunRevisionWinner::Observation {
                phase: crate::AgentRunPhase::Succeeded,
                terminal_observed: true,
            },
            crate::AgentRunPhase::Succeeded,
            true,
        ),
    ] {
        let value = CodexRunRevisionReceipt {
            binding: binding.clone(),
            expected_revision: 3,
            owner: crate::AgentRunSnapshot {
                run_id: "run.1".to_string(),
                request_digest: "4".repeat(64),
                objective_digest: "5".repeat(64),
                body_digest: "6".repeat(64),
                artifact_set_digest: "7".repeat(64),
                authority_epoch: 9,
                generation: 3,
                fence_digest: "8".repeat(64),
                deadline_ms: 10000,
            },
            incarnation: 1,
            receipt: crate::AgentRunReceipt {
                run_id: "run.1".to_string(),
                revision: 4,
                phase,
                context_digest: Some(binding.context_digest.clone()),
                compilation_receipt_digest: Some(binding.compilation_receipt_digest.clone()),
                authority_epoch: 9,
                generation: 3,
                fence_digest: "8".repeat(64),
                deadline_ms: 10000,
                cancel_reason: Some("cancelled".to_string()),
                cancel_ack_deadline_ms: (phase == crate::AgentRunPhase::Cancelling).then_some(3400),
                terminal_observed,
                idempotent: true,
            },
            winner,
        };
        let response = crate::AgentdPayload::CodexRevisionStatus {
            revision: Some(value.clone()),
        };
        let bytes = serde_json::to_vec(&response).unwrap();
        assert!(bytes.len() as u64 <= crate::MAX_CONTROL_FRAME_BYTES);
        assert_eq!(
            serde_json::from_slice::<crate::AgentdPayload>(&bytes).unwrap(),
            response
        );
        let mut extra = serde_json::to_value(value).unwrap();
        extra["send_permit"] = serde_json::json!(true);
        assert!(serde_json::from_value::<CodexRunRevisionReceipt>(extra).is_err());
    }
    let response = crate::AgentdPayload::CodexRevisionStatus { revision: None };
    let bytes = serde_json::to_vec(&response).unwrap();
    assert_eq!(
        serde_json::from_slice::<crate::AgentdPayload>(&bytes).unwrap(),
        response
    );
}
