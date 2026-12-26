//! Typed absence stays an observation of the original durable AuthBus owner.

use super::*;
use pretty_assertions::assert_eq;

#[tokio::test]
async fn typed_absence_preserves_the_independent_checkpoint_and_never_admits_text() {
    let fixture = Fixture::new().await;
    let host = attached(&fixture.state).unwrap();
    let id = Digest32::of_bytes(b"absent original delivery");
    let checkpoint = std::fs::read(&fixture.checkpoint_file).unwrap();
    let frontier = host
        .evidence
        .authbus_replay_frontier_digest()
        .await
        .unwrap();
    let method: crate::AgentdMethod = serde_json::from_value(serde_json::json!({
        "type": "auth_bus_text_lookup",
        "delivery_id": id.to_string(),
    }))
    .unwrap();
    let response = fixture
        .state
        .response(/*request_id*/ 1, /*spawn_generation*/ 1, method)
        .await
        .unwrap();
    assert_eq!(
        response.payload,
        crate::AgentdPayload::AuthBusTextLookup {
            delivery_id: id.to_string(),
            status: None,
        }
    );
    assert!(matches!(
        host.evidence.authbus_delivery_status(id).await,
        Err(codex_hepta_evidence::AuthBusOutboxError::NotFound)
    ));
    assert!(
        host.evidence
            .pending_authbus_deliveries(&host.subject, host.scope, /*limit*/ 16,)
            .await
            .unwrap()
            .is_empty()
    );
    assert_eq!(
        host.evidence
            .authbus_replay_frontier_digest()
            .await
            .unwrap(),
        frontier
    );
    assert_eq!(std::fs::read(&fixture.checkpoint_file).unwrap(), checkpoint);
}

#[tokio::test]
async fn typed_lookup_returns_the_original_status_without_another_admission() {
    let fixture = Fixture::new().await;
    let admitted = submit(&fixture.state, fixture.request(/*sequence*/ 1))
        .await
        .unwrap();
    let host = attached(&fixture.state).unwrap();
    let checkpoint = std::fs::read(&fixture.checkpoint_file).unwrap();
    let frontier = host
        .evidence
        .authbus_replay_frontier_digest()
        .await
        .unwrap();
    let response = fixture
        .state
        .response(
            /*request_id*/ 2,
            /*spawn_generation*/ 1,
            crate::AgentdMethod::AuthBusTextLookup {
                delivery_id: admitted.delivery_id.clone(),
            },
        )
        .await
        .unwrap();
    assert_eq!(
        response.payload,
        crate::AgentdPayload::AuthBusTextLookup {
            delivery_id: admitted.delivery_id.clone(),
            status: Some(admitted.clone()),
        }
    );
    let pending = host
        .evidence
        .pending_authbus_deliveries(&host.subject, host.scope, /*limit*/ 16)
        .await
        .unwrap();
    assert_eq!(pending.len(), 1);
    assert_eq!(pending[0].delivery_id.to_string(), admitted.delivery_id);
    assert_eq!(
        (pending[0].state, pending[0].attempts),
        (AuthBusDeliveryState::Queued, 0)
    );
    assert_eq!(
        host.evidence
            .authbus_replay_frontier_digest()
            .await
            .unwrap(),
        frontier
    );
    assert_eq!(std::fs::read(&fixture.checkpoint_file).unwrap(), checkpoint);
    assert!(matches!(
        fixture.state.response(
            /*request_id*/ 3,
            /*spawn_generation*/ 2,
            crate::AgentdMethod::AuthBusTextLookup {
                delivery_id: admitted.delivery_id,
            },
        ).await,
        Err(AgentdError::GenerationFenced(message))
            if message == "request spawn generation 2 does not match 1"
    ));
}

#[tokio::test]
async fn malformed_identity_missing_witness_and_draining_are_not_typed_absence() {
    let fixture = Fixture::new().await;
    let host = attached(&fixture.state).unwrap();
    let id = Digest32::of_bytes(b"unavailable original delivery").to_string();
    let checkpoint = std::fs::read(&fixture.checkpoint_file).unwrap();
    assert!(matches!(
        fixture.state.response(
            /*request_id*/ 4,
            /*spawn_generation*/ 1,
            crate::AgentdMethod::AuthBusTextLookup {
                delivery_id: "not a delivery digest".into(),
            },
        ).await,
        Err(AgentdError::Invalid(message))
            if message == "AuthBus text: invalid delivery ID"
    ));
    std::fs::remove_file(&fixture.checkpoint_file).unwrap();
    assert!(matches!(
        fixture.state.response(
            /*request_id*/ 5,
            /*spawn_generation*/ 1,
            crate::AgentdMethod::AuthBusTextLookup { delivery_id: id.clone() },
        ).await,
        Err(AgentdError::Io(error)) if error.kind() == std::io::ErrorKind::NotFound
    ));
    std::fs::write(&fixture.checkpoint_file, &checkpoint).unwrap();
    std::fs::set_permissions(
        &fixture.checkpoint_file,
        std::fs::Permissions::from_mode(0o600),
    )
    .unwrap();
    fixture
        .registry
        .compare_and_transition(
            &fixture.state.identity().agent_id,
            /*expected_generation*/ 2,
            AgentLifecycle::Draining,
        )
        .unwrap();
    assert!(matches!(
        fixture.state.response(
            /*request_id*/ 6,
            /*spawn_generation*/ 1,
            crate::AgentdMethod::AuthBusTextLookup { delivery_id: id },
        ).await,
        Err(AgentdError::Invalid(message))
            if message == "AuthBus text: Agent generation is not ready"
    ));
    assert!(
        host.evidence
            .pending_authbus_deliveries(&host.subject, host.scope, /*limit*/ 16,)
            .await
            .unwrap()
            .is_empty()
    );
    assert_eq!(std::fs::read(&fixture.checkpoint_file).unwrap(), checkpoint);
}
