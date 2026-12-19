use std::sync::Arc;

use pretty_assertions::assert_eq;

use super::ConnectionObservation;
use super::ControlPhase;
use super::handler_error_class;
use super::observe;
use super::record_phase;
use crate::AgentdError;

#[tokio::test]
async fn connection_failure_retains_its_last_phase_without_request_content() {
    let observation = Arc::new(ConnectionObservation::default());
    let secret = "private-query lease-token authority-material";
    let error = observe(Arc::clone(&observation), async {
        record_phase(ControlPhase::GenerationBefore);
        tokio::task::yield_now().await;
        record_phase(ControlPhase::CognitiveRead);
        AgentdError::Protocol(secret.to_string())
    })
    .await;
    let message = observation.failure(handler_error_class(&error));
    assert!(message.contains("outcome=protocol phase=cognitive_read "));
    assert!(!message.contains(secret));
    assert!(message.len() < 256);
}

#[tokio::test]
async fn connection_phase_observation_does_not_escape_its_request_scope() {
    let first = Arc::new(ConnectionObservation::default());
    let second = Arc::new(ConnectionObservation::default());
    observe(Arc::clone(&first), async {
        record_phase(ControlPhase::CognitiveRead);
        observe(Arc::clone(&second), async {
            record_phase(ControlPhase::WriteResponse);
        })
        .await;
        record_phase(ControlPhase::GenerationAfter);
    })
    .await;
    record_phase(ControlPhase::Shutdown);
    let first_phase = first.failure("timeout");
    let second_phase = second.failure("io");
    assert!(first_phase.contains("phase=generation_after "));
    assert!(second_phase.contains("phase=write_response "));
    assert_eq!(
        handler_error_class(&AgentdError::Protocol("private".into())),
        "protocol"
    );
}
