use super::*;
use pretty_assertions::assert_eq;
use serde_json::json;

#[test]
fn legacy_known_exit_read_shape_and_negative_one_remain_exact() {
    let wire = json!({
        "chunks": [], "nextSeq": 3, "exited": true, "exitCode": -1,
        "closed": true, "failure": null, "sandboxDenied": false
    });
    let response: ReadResponse = serde_json::from_value(wire.clone()).expect("legacy read");
    assert_eq!(response.indeterminate, None);
    assert_eq!(response.exit_code, Some(-1));
    assert_eq!(response.validate_exit_observation(), Ok(()));
    assert_eq!(serde_json::to_value(response).expect("encode read"), wire);
}

#[test]
fn indeterminate_read_and_notification_preserve_the_exact_sequence() {
    let status = ExecIndeterminateStatus {
        seq: 7,
        reason: ExecIndeterminateReason::ExitObservationLost,
    };
    let response = ReadResponse {
        chunks: Vec::new(),
        next_seq: 8,
        exited: false,
        exit_code: None,
        closed: false,
        failure: None,
        indeterminate: Some(status),
        sandbox_denied: false,
    };
    let encoded = serde_json::to_value(&response).expect("encode read");
    assert_eq!(
        encoded["indeterminate"],
        json!({"seq": 7, "reason": "exitObservationLost"})
    );
    assert_eq!(
        serde_json::from_value::<ReadResponse>(encoded).expect("decode read"),
        response
    );
    let notice = ExecIndeterminateNotification {
        process_id: "same-process".into(),
        seq: status.seq,
        reason: status.reason,
    };
    assert_eq!(
        serde_json::to_value(notice).expect("encode notice"),
        json!({
            "processId": "same-process", "seq": 7, "reason": "exitObservationLost"
        })
    );
    assert!(
        serde_json::from_value::<ExecIndeterminateNotification>(json!({
            "processId": "same-process", "seq": 7, "reason": "unknown-new-reason"
        }))
        .is_err()
    );
}

#[test]
fn contradictory_exit_claims_are_rejected_without_pagination_assumptions() {
    let response = ReadResponse {
        chunks: Vec::new(),
        next_seq: 2,
        exited: false,
        exit_code: None,
        closed: false,
        failure: None,
        indeterminate: Some(ExecIndeterminateStatus {
            seq: 7,
            reason: ExecIndeterminateReason::ExitObservationLost,
        }),
        sandbox_denied: false,
    };
    // A small output page may end before the stored status sequence.
    assert_eq!(response.validate_exit_observation(), Ok(()));
    let mut invalid = response.clone();
    invalid.exited = true;
    invalid.exit_code = Some(0);
    assert!(invalid.validate_exit_observation().is_err());
    invalid = response.clone();
    invalid.closed = true;
    assert!(invalid.validate_exit_observation().is_err());
    invalid = response;
    invalid.indeterminate = None;
    invalid.exited = true;
    assert!(invalid.validate_exit_observation().is_err());
}

#[test]
fn process_observation_requires_explicit_client_and_server_confirmation() {
    let legacy: InitializeParams = serde_json::from_value(json!({
        "clientName": "legacy-client", "resumeSessionId": null
    }))
    .expect("legacy initialize shape");
    assert!(!legacy.process_exit_observation_v1);
    let legacy_ack: InitializeResponse = serde_json::from_value(json!({
        "sessionId": "same-session", "environmentInfo": null
    }))
    .expect("legacy initialize response");
    assert!(!legacy_ack.process_exit_observation_v1);
    let declared = InitializeParams {
        client_name: "aware-client".to_string(),
        resume_session_id: Some("same-session".to_string()),
        process_exit_observation_v1: true,
    };
    assert_eq!(
        serde_json::to_value(declared).expect("declare capability"),
        json!({
            "clientName": "aware-client", "resumeSessionId": "same-session",
            "processExitObservationV1": true
        })
    );
    let confirmed = InitializeResponse {
        session_id: "same-session".to_string(),
        environment_info: None,
        process_exit_observation_v1: true,
    };
    assert_eq!(
        serde_json::to_value(confirmed).expect("confirm capability")["processExitObservationV1"],
        true
    );
}
