//! These controls exercise the private, bounded header matcher. They do not
//! manufacture either public opaque owner observation or a live provenance proof.
use super::*;
use serde_json::json;

fn headers() -> (serde_json::Value, serde_json::Value) {
    let snapshot = json!({
        "run_id": "run:old", "request_digest": "canonical-trace", "objective_digest": "objective",
        "body_digest": "canonical-body", "artifact_set_digest": "canonical-artifacts",
        "authority_epoch": 3, "generation": 9, "fence_digest": "original-fence",
        "deadline_ms": 10000,
    });
    let mut attachment = snapshot.clone();
    attachment["context_digest"] = json!("original-context");
    attachment["compilation_receipt_digest"] = json!("original-envelope");
    let receipt = json!({
        "run_id": "run:old", "revision": 7, "phase": "context_attached",
        "context_digest": "original-context", "compilation_receipt_digest": "original-envelope",
        "authority_epoch": 3, "generation": 9, "fence_digest": "original-fence",
        "deadline_ms": 10000, "cancel_reason": null, "cancel_ack_deadline_ms": null,
        "terminal_observed": false, "idempotent": false,
    });
    let handoff = json!({
        "schema": "hepta.agentd.observed-canonical-handoff.v1", "owner": "agent-a",
        "spawn_generation": 1, "objective_observation_digest": "original-observation",
        "publication_sequence": 1, "publication_record_digest": "record",
        "publication_chain_digest": "chain", "snapshot": snapshot, "attachment": attachment,
        "dispatch_proposal_digest": "proposal", "run_receipt": receipt,
        "admission_policy_binding_digest": null, "policy_service_receipt_digest": null,
    });
    let mut ack = receipt;
    ack["revision"] = json!(8);
    ack["phase"] = json!("dispatched");
    let source = json!({
        "schema": "hepta.native.intelligence-source.v1",
        "native_request": {
            "request_id": "physical-request", "principal_id": "agent-a",
            "worker_generation": 1, "model": "actual-provider", "payload_digest": "physical-payload",
        },
        "native_dispatch_revision": 2,
        "native_dispatch": {
            "thread_id": "physical-thread", "model_provider": "provider",
            "context_digest": "physical-additional-context",
        },
        "intelligence_run_id": "run:old", "expected_run_revision": 7,
        "context_digest": "original-context", "envelope_digest": "original-envelope",
        "dispatch_ack": ack,
    });
    (handoff, source)
}

#[test]
fn history_matcher_keeps_process_and_fleet_generations_and_digest_roles_distinct() {
    let (left, right) = headers();
    let left: Handoff = serde_json::from_value(left).expect("header");
    let right: Source = serde_json::from_value(right).expect("source");
    assert_ne!(left.spawn_generation, left.run_receipt.generation);
    assert_ne!(
        left.snapshot.request_digest,
        right.native_request.payload_digest
    );
    assert!(require_handoff_match(&left, &right).is_ok());
}

#[test]
fn history_matcher_rejects_each_changed_ack_and_original_handoff_binding() {
    let (left, original) = headers();
    let left: Handoff = serde_json::from_value(left).expect("header");
    for (path, value) in [
        (
            vec!["native_request", "principal_id"],
            json!("foreign-agent"),
        ),
        (vec!["native_request", "worker_generation"], json!(9)),
        (vec!["intelligence_run_id"], json!("foreign-run")),
        (vec!["expected_run_revision"], json!(8)),
        (vec!["dispatch_ack", "revision"], json!(7)),
        (vec!["dispatch_ack", "phase"], json!("context_attached")),
        (vec!["dispatch_ack", "authority_epoch"], json!(4)),
        (vec!["dispatch_ack", "generation"], json!(1)),
        (vec!["dispatch_ack", "fence_digest"], json!("foreign-fence")),
        (vec!["dispatch_ack", "deadline_ms"], json!(10001)),
        (vec!["dispatch_ack", "idempotent"], json!(true)),
        (vec!["dispatch_ack", "terminal_observed"], json!(true)),
        (vec!["dispatch_ack", "cancel_reason"], json!("cancelled")),
        (vec!["dispatch_ack", "cancel_ack_deadline_ms"], json!(9999)),
        (vec!["context_digest"], json!("foreign-context")),
        (vec!["envelope_digest"], json!("foreign-envelope")),
    ] {
        let mut changed = original.clone();
        let mut target = &mut changed;
        for key in path {
            target = &mut target[key];
        }
        *target = value;
        let changed: Source = serde_json::from_value(changed).expect("well-formed changed source");
        assert!(require_handoff_match(&left, &changed).is_err());
    }
}

#[test]
fn history_decoder_rejects_unknown_or_changed_schema_without_granting_json_a_constructor() {
    let (left, right) = headers();
    let original: Source = serde_json::from_value(right).expect("source");
    let mut changed = left.clone();
    changed["unrecognized_source"] = json!("caller");
    assert!(serde_json::from_value::<Handoff>(changed).is_err());
    let mut changed = left.clone();
    changed["schema"] = json!("new-unreviewed-schema");
    let changed: Handoff = serde_json::from_value(changed).expect("typed changed schema");
    assert!(require_handoff_match(&changed, &original).is_err());
    let mut changed = left;
    changed["admission_policy_binding_digest"] = json!("unpaired");
    let changed: Handoff = serde_json::from_value(changed).expect("typed unpaired metadata");
    assert!(require_handoff_match(&changed, &original).is_err());
    assert_eq!(original.dispatch_ack.phase, AgentRunPhase::Dispatched);
}
