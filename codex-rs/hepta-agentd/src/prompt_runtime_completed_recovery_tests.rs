//! New physical output evidence preserves the original cold Objective boundary.

use super::*;
use pretty_assertions::assert_eq;

#[tokio::test]
async fn canonical_completed_output_reopens_as_evidence_without_objective_success_or_resend() {
    let fixture = Fixture::new().await;
    let owner = fixture.open();
    fixture.stage(&owner, /*canonical*/ true);
    let dispatch = fixture.dispatch();
    owner
        .record_dispatch(dispatch.clone())
        .expect("original dispatch");
    let physical = codex_hepta_contracts::ProviderTerminal::Completed {
        response_id_sha256: codex_hepta_contracts::Sha256Digest::for_bytes(b"physical response"),
        response_items_sha256: codex_hepta_contracts::Sha256Digest::for_bytes(b"physical items"),
        token_usage_sha256: codex_hepta_contracts::Sha256Digest::for_bytes(b"physical usage"),
        end_turn: Some(true),
    };
    let codex_hepta_contracts::ProviderTerminal::Completed {
        response_id_sha256,
        response_items_sha256,
        token_usage_sha256,
        end_turn,
    } = &physical
    else {
        unreachable!("the explicit physical fixture is Completed");
    };
    let record = PromptRuntimeTerminalRecordV1 {
        compilation_id: dispatch.compilation_id.clone(),
        context_attachment_digest: dispatch.context_attachment_digest,
        context_payload_digest: dispatch.context_payload_digest,
        source_binding_digest: dispatch.source_binding_digest,
        thread_id: dispatch.thread_id.clone(),
        turn_id: dispatch.turn_id.clone(),
        attempt_id: dispatch.attempt_id.clone(),
        request_binding_id: dispatch.request_binding_id.clone(),
        provider_request_digest: dispatch.provider_request_digest,
        outcome: PromptRuntimeTerminalOutcomeV1::Delivered,
        end_turn: *end_turn,
        terminal_reason_code: None,
        delivery_observation: Some(PromptDeliveryObservationV1 {
            compilation_id: dispatch.compilation_id,
            provider_request_digest: dispatch.provider_request_digest,
            delivered: true,
            rejected_reason: None,
            observed_token_positions: None,
            truncation_observed: false,
        }),
        completed_output: Some(PromptRuntimeCompletedOutputV1 {
            response_id_digest: response_id_sha256.as_str().parse().expect("actual digest"),
            response_items_digest: response_items_sha256
                .as_str()
                .parse()
                .expect("actual digest"),
            token_usage_digest: token_usage_sha256.as_str().parse().expect("actual digest"),
        }),
        observed_unix_ms: 10,
    };
    let terminal =
        codex_hepta_contracts::ProviderInvocationReceipt::new(fixture.intent.clone(), physical);
    fixture
        .evidence
        .append_provider_receipt(&terminal)
        .await
        .expect("original SQLite writer");
    owner
        .record(record.clone())
        .expect("same original atomic Prompt writer");
    let before = fixture.state_bytes();
    let stored: serde_json::Value = serde_json::from_slice(&before).expect("original state JSON");
    assert_eq!(stored["schema"], 5);
    assert!(stored["canonical_runs"].is_array());
    drop(owner);
    let reopened = fixture.open();
    assert_eq!(
        reopened
            .terminal_record("attempt:one")
            .expect("same cold evidence"),
        Some(record)
    );
    let mut runs = coordinator();
    let recovered = runs
        .recover_canonical_checkpoint(fixture.recovery(&reopened).await)
        .expect("original two-owner reconciliation");
    assert_eq!(recovered.phase, RunPhase::Indeterminate);
    assert!(!recovered.terminal_observed);
    let attempted_redispatch_unix_ms = 12;
    assert!(
        runs.mark_dispatched(
            attempted_redispatch_unix_ms,
            &recovered.run_id,
            recovered.revision
        )
        .is_err()
    );
    assert_eq!(
        fixture.state_bytes(),
        before,
        "read-only recovery cannot rewrite output evidence"
    );
    assert_eq!(
        fixture
            .evidence
            .get_provider_receipt(&terminal.receipt_id)
            .await
            .expect("same SQLite evidence")
            .expect("retained terminal")
            .receipt,
        terminal
    );
}
