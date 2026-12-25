use super::*;
use pretty_assertions::assert_eq;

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
    let request = AgentdRequest::checkpointed_objective_start(41, 3, ingress());
    let bytes = serde_json::to_vec(&request).expect("serialize");
    assert!(bytes.len() as u64 <= MAX_CONTROL_FRAME_BYTES);
    assert_eq!(
        serde_json::from_slice::<AgentdRequest>(&bytes).expect("decode"),
        request
    );
}

#[test]
fn objective_start_outcomes_are_strict_wire_types() {
    let outcome = CheckpointedObjectiveStartOutcome::Admitted {
        receipt: CheckpointedObjectiveRunAdmission {
            admission: ObjectiveRunAdmission {
                run_id: "run.objective.1".to_string(),
                objective_digest: digest('1'),
                hard_constraint_digest: digest('2'),
                publication_digest: digest('3'),
                chain_digest: digest('4'),
                disposition: "compiled".to_string(),
                idempotent: false,
                frozen_credit_preview_v1: None,
            },
            execution: Some(ObjectiveRunExecutionBinding {
                request_digest: digest('5'),
                objective_digest: digest('1'),
                body_digest: digest('6'),
                artifact_set_digest: digest('7'),
                authority_epoch: 7,
                generation: 3,
                fence_digest: digest('8'),
                deadline_ms: 9_999_000,
            }),
        },
    };
    let bytes = serde_json::to_vec(&outcome).expect("serialize");
    assert_eq!(
        serde_json::from_slice::<CheckpointedObjectiveStartOutcome>(&bytes).expect("decode"),
        outcome
    );
}

#[test]
fn objective_execution_binding_is_additive_and_strict() {
    let outcome = CheckpointedObjectiveStartOutcome::Admitted {
        receipt: CheckpointedObjectiveRunAdmission {
            admission: ObjectiveRunAdmission {
                run_id: "run.objective.compat".to_string(),
                objective_digest: digest('1'),
                hard_constraint_digest: digest('2'),
                publication_digest: digest('3'),
                chain_digest: digest('4'),
                disposition: "explicit_abstain".to_string(),
                idempotent: false,
                frozen_credit_preview_v1: None,
            },
            execution: None,
        },
    };
    let bytes = serde_json::to_vec(&outcome).expect("serialize without binding");
    assert!(!String::from_utf8_lossy(&bytes).contains("execution"));
    assert_eq!(
        serde_json::from_slice::<CheckpointedObjectiveStartOutcome>(&bytes)
            .expect("decode without binding"),
        outcome
    );

    let mut value = serde_json::to_value(outcome).expect("value");
    value["receipt"]["execution"] = serde_json::json!({
        "request_digest": digest('5'),
        "objective_digest": digest('1'),
        "body_digest": digest('6'),
        "artifact_set_digest": digest('7'),
        "authority_epoch": 7,
        "generation": 3,
        "fence_digest": digest('8'),
        "deadline_ms": 9_999_000,
        "unknown": true
    });
    assert!(serde_json::from_value::<CheckpointedObjectiveStartOutcome>(value).is_err());
}

#[test]
fn explicit_wire_does_not_flatten_or_select_the_default_objective_route() {
    let original = AgentdRequest::objective_start(41, 3, ingress());
    let explicit = AgentdRequest::checkpointed_objective_start(41, 3, ingress());
    assert!(matches!(
        original.method,
        AgentdMethod::ObjectiveStart { .. }
    ));
    assert!(matches!(
        explicit.method,
        AgentdMethod::CheckpointedObjectiveStart { .. }
    ));
    let admission = ObjectiveRunAdmission {
        run_id: "run.objective.nested".into(),
        objective_digest: digest('1'),
        hard_constraint_digest: digest('2'),
        publication_digest: digest('3'),
        chain_digest: digest('4'),
        disposition: "explicit_abstain".into(),
        idempotent: false,
        frozen_credit_preview_v1: None,
    };
    let original = serde_json::to_value(&admission).expect("current admission");
    let explicit = CheckpointedObjectiveRunAdmission {
        admission,
        execution: None,
    };
    let nested = serde_json::to_value(explicit).expect("explicit receipt");
    assert_eq!(nested["admission"], original);
    assert!(nested.get("run_id").is_none());
    assert!(nested.get("execution").is_none());
}
