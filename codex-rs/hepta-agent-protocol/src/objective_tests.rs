use super::*;

#[path = "objective_history_tests.rs"]
mod history;

fn digest(byte: char) -> String {
    byte.to_string().repeat(64)
}

fn ingress() -> AuthBusObjectiveIngress {
    AuthBusObjectiveIngress {
        issuer_id: "issuer.objective".to_string(),
        key_epoch: 1,
        message_id: "objective.message.1".to_string(),
        sequence: 1,
        expires_at_ms: 9_999_999,
        signature_hex: "00".repeat(64),
        body: AuthBusObjectiveBody {
            spawn_generation: 3,
            run_id: "run.objective.1".to_string(),
            objective_revision: 1,
            source_envelope_json: "{\"requestId\":\"request.1\"}".to_string(),
            runtime_body_digest: digest('1'),
            preference_state_digest: digest('2'),
            model_tuple_digest: digest('3'),
            prompt_registry_digest: digest('4'),
            artifact_set_digest: digest('5'),
            authority_epoch: 7,
            frozen_credit_v1: None,
        },
    }
}

#[test]
fn signed_objective_control_request_round_trips_inside_frame_bound() {
    let request = AgentdRequest::objective_start(
        /*request_id*/ 41,
        /*spawn_generation*/ 3,
        ingress(),
    );
    let bytes = serde_json::to_vec(&request).expect("serialize");
    assert!(bytes.len() as u64 <= MAX_CONTROL_FRAME_BYTES);
    assert_eq!(
        serde_json::from_slice::<AgentdRequest>(&bytes).expect("decode"),
        request
    );
}

#[test]
fn objective_start_outcomes_are_strict_wire_types() {
    let outcome = ObjectiveStartOutcome::Admitted {
        receipt: ObjectiveRunAdmission {
            run_id: "run.objective.1".to_string(),
            objective_digest: digest('1'),
            hard_constraint_digest: digest('2'),
            publication_digest: digest('3'),
            chain_digest: digest('4'),
            disposition: "compiled".to_string(),
            idempotent: false,
            frozen_credit_preview_v1: None,
        },
    };
    let bytes = serde_json::to_vec(&outcome).expect("serialize");
    assert_eq!(
        serde_json::from_slice::<ObjectiveStartOutcome>(&bytes).expect("decode"),
        outcome
    );
}

#[test]
fn absent_preview_preserves_the_signed_objective_wire_bytes() {
    let body = ingress().body;
    let old = serde_json::to_value(&body).expect("serialize");
    assert!(old.get("frozen_credit_v1").is_none());
    assert_eq!(
        serde_json::from_value::<AuthBusObjectiveBody>(old).expect("legacy body"),
        body
    );
    let mut opted_in = body.clone();
    opted_in.frozen_credit_v1 = Some(frozen_credit::FrozenCreditBatchV1 {
        cutoff_sequence: 2,
        global_training_count: 1,
        rows: vec![],
    });
    let signed_bytes = serde_json::to_vec(&opted_in).expect("serialize opted-in body");
    assert_ne!(
        signed_bytes,
        serde_json::to_vec(&body).expect("serialize legacy body")
    );
    assert_eq!(
        serde_json::from_slice::<AuthBusObjectiveBody>(&signed_bytes)
            .expect("decode opted-in body"),
        opted_in
    );
}

#[path = "objective_history_tests.rs"]
mod history;
