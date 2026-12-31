//! Cold, empty coordinators must not accept mismatched historical material.
//! The fixture writes the original two journals and the real SQLite evidence
//! table; no case installs a production authority or dispatches a request.

use super::*;
use codex_hepta_contracts::ProviderInvocationIntent;
use codex_hepta_contracts::Sha256Digest;
use pretty_assertions::assert_eq;

fn replace_state(fixture: &Fixture, change: impl FnOnce(&mut serde_json::Value)) -> Vec<u8> {
    let mut stored: serde_json::Value =
        serde_json::from_slice(&fixture.state_bytes()).expect("actual state");
    change(&mut stored);
    let bytes = serde_json::to_vec(&stored).expect("changed fixture bytes");
    std::fs::write(
        fixture.directory.path().join("prompt").join(STATE_FILE),
        &bytes,
    )
    .expect("independent corrupt-file fixture");
    bytes
}

fn assert_empty(runs: &AgentRunCoordinator, fixture: &Fixture) {
    assert!(runs.run(fixture.record.snapshot.run_id.as_str()).is_none());
    assert_eq!(runs.active_run_count(), 0);
    assert_eq!(runs.unresolved_run_count(), 0);
}

#[tokio::test]
async fn an_empty_cold_coordinator_rejects_wrong_request_body_and_canonical_material() {
    for field in 0..6 {
        let fixture = Fixture::new().await;
        let owner = fixture.open();
        fixture.stage(&owner, true);
        owner
            .record_dispatch(fixture.dispatch())
            .expect("original durable attempt");
        drop(owner);
        let before = replace_state(&fixture, |stored| {
            let checkpoint = &mut stored["canonical_runs"][0];
            match field {
                0 => checkpoint["run"]["request_digest"] = digest("wrong trace").to_string().into(),
                1 => {
                    checkpoint["run"]["body_digest"] =
                        digest("wrong canonical body").to_string().into()
                }
                2 => {
                    checkpoint["run"]["artifact_set_digest"] =
                        digest("wrong canonical snapshot").to_string().into()
                }
                3 => {
                    checkpoint["canonical_binding"]["snapshot"]["configuration_digest"] =
                        serde_json::json!(digest("wrong owner configuration").as_array())
                }
                4 => {
                    checkpoint["canonical_binding"]["envelope"]["context_binding_digest"] =
                        serde_json::json!(digest("wrong context assembly").as_array())
                }
                _ => {
                    checkpoint["canonical_binding"]["envelope"]["selected_candidate"] =
                        "recovery.wrong.candidate".into()
                }
            }
        });
        let runs = coordinator();
        assert_empty(&runs, &fixture);
        assert!(
            AgentdPromptRuntimeOwner::open_state_dir(&fixture.directory.path().join("prompt"))
                .is_err()
        );
        assert_empty(&runs, &fixture);
        assert_eq!(
            fixture.state_bytes(),
            before,
            "rejected historical bytes are not repaired or resent"
        );
    }
}

#[tokio::test]
async fn original_source_intent_digest_is_joined_to_run_start_without_relabeling_provider_intent() {
    let fixture = Fixture::new().await;
    let owner = fixture.open();
    fixture.stage(&owner, true);
    owner
        .record_dispatch(fixture.dispatch())
        .expect("original durable attempt");
    drop(owner);
    let before = replace_state(&fixture, |stored| {
        stored["canonical_runs"][0]["canonical_binding"]["source_intent_digest"] =
            serde_json::json!(digest("a different signed Objective source").as_array());
    });
    let reopened = fixture.open();
    let runs = coordinator();
    let historical = reopened
        .canonical_dispatched_runs()
        .expect("structural history")
        .pop()
        .expect("actual attempt remains visible");
    assert!(
        historical
            .bind_publication(&fixture.record, &fixture.publication)
            .is_err()
    );
    assert_empty(&runs, &fixture);
    assert_eq!(fixture.state_bytes(), before);
}

#[tokio::test]
async fn schema_two_history_stays_readable_but_cannot_invent_missing_canonical_evidence() {
    let fixture = Fixture::new().await;
    let owner = fixture.open();
    fixture.stage(&owner, true);
    owner
        .record_dispatch(fixture.dispatch())
        .expect("original durable attempt");
    drop(owner);
    let before = replace_state(&fixture, |stored| {
        stored["schema"] = 2.into();
        let checkpoint = stored["canonical_runs"][0]
            .as_object_mut()
            .expect("checkpoint object");
        assert!(checkpoint.remove("canonical_binding").is_some());
        assert!(checkpoint.remove("provider_id").is_some());
    });
    let reopened = fixture.open();
    let historical = reopened
        .canonical_dispatched_runs()
        .expect("legacy diagnostic history")
        .pop()
        .expect("retained legacy checkpoint");
    assert!(
        historical
            .bind_publication(&fixture.record, &fixture.publication)
            .is_err()
    );
    assert_empty(&coordinator(), &fixture);
    assert_eq!(
        fixture.state_bytes(),
        before,
        "opening old storage never rewrites it"
    );
}

#[tokio::test]
async fn actual_sqlite_intents_reject_wrong_provider_model_request_wire_and_absent_ephemeral_binding()
 {
    for field in 0..6 {
        let mut binding = fixture_material::provider_intent().binding;
        match field {
            0 => binding.provider_id = "different-provider".to_owned(),
            1 => binding.model = "different-model".to_owned(),
            2 => {
                binding.host_request_binding_id_sha256 =
                    Sha256Digest::for_bytes(b"different host request")
            }
            3 => {
                binding.wire_semantic_sha256 = Sha256Digest::for_bytes(b"different wire semantics")
            }
            4 => {
                binding.ephemeral_input_sha256 = None;
                binding.ephemeral_input_witness_sha256 = None;
            }
            _ => binding.generate = false,
        }
        let intent = ProviderInvocationIntent::for_host_attempt_id("attempt:one", binding);
        let fixture = Fixture::with_intents(vec![intent]).await;
        let owner = fixture.open();
        fixture.stage(&owner, true);
        owner
            .record_dispatch(fixture.dispatch())
            .expect("original durable attempt");
        drop(owner);
        let reopened = fixture.open();
        let history = reopened
            .canonical_dispatched_runs()
            .expect("actual history")
            .pop()
            .expect("one run");
        let pending = history
            .bind_publication(&fixture.record, &fixture.publication)
            .expect("RunStart join");
        let before = fixture
            .evidence
            .read_provider_turn_snapshot("thread:one", "turn:one", 1_000)
            .await
            .expect("whole actual SQLite turn");
        assert_eq!(before.attempts.len(), 1);
        assert!(matches!(
            pending.verify_provider_evidence(&fixture.evidence).await,
            Err(AgentdPromptRuntimeError::SourceValidationFailed)
        ));
        assert_empty(&coordinator(), &fixture);
        assert_eq!(
            fixture
                .evidence
                .read_provider_turn_snapshot("thread:one", "turn:one", 1_000)
                .await
                .expect("unchanged SQLite turn"),
            before
        );
    }
}

#[tokio::test]
async fn missing_or_ambiguous_actual_intents_cannot_project_a_cold_run() {
    let original = fixture_material::provider_intent();
    let mut different_binding = original.binding.clone();
    different_binding.provider_id = "another-provider".to_owned();
    let ambiguous = ProviderInvocationIntent::for_host_attempt_id("attempt:one", different_binding);
    let other_attempt =
        ProviderInvocationIntent::for_host_attempt_id("attempt:other", original.binding.clone());
    for intents in [vec![], vec![other_attempt], vec![original, ambiguous]] {
        let fixture = Fixture::with_intents(intents).await;
        let owner = fixture.open();
        fixture.stage(&owner, true);
        owner
            .record_dispatch(fixture.dispatch())
            .expect("original durable attempt");
        drop(owner);
        let reopened = fixture.open();
        let history = reopened
            .canonical_dispatched_runs()
            .expect("actual history")
            .pop()
            .expect("one run");
        let pending = history
            .bind_publication(&fixture.record, &fixture.publication)
            .expect("RunStart join");
        let before = fixture.state_bytes();
        assert!(matches!(
            pending.verify_provider_evidence(&fixture.evidence).await,
            Err(AgentdPromptRuntimeError::SourceValidationFailed)
        ));
        assert_empty(&coordinator(), &fixture);
        assert_eq!(fixture.state_bytes(), before);
    }
}

#[tokio::test]
async fn every_original_physical_attempt_requires_its_own_immutable_intent() {
    let fixture = Fixture::new().await;
    let owner = fixture.open();
    fixture.stage(&owner, true);
    let first = fixture.dispatch();
    owner
        .record_dispatch(first.clone())
        .expect("first original attempt");
    let mut second = fixture.dispatch();
    second.attempt_id = "attempt:two".to_owned();
    second.request_binding_id = "request:two".to_owned();
    second.dispatched_unix_ms = 7;
    assert!(
        owner.record_dispatch(second.clone()).is_err(),
        "an unresolved first attempt must continue to block the second"
    );
    // Complete only the first physical attempt. The turn remains open, and
    // no second immutable provider intent is added to the SQLite evidence.
    owner
        .record(PromptRuntimeTerminalRecordV1 {
            compilation_id: first.compilation_id.clone(),
            context_attachment_digest: first.context_attachment_digest,
            context_payload_digest: first.context_payload_digest,
            source_binding_digest: first.source_binding_digest,
            thread_id: first.thread_id.clone(),
            turn_id: first.turn_id.clone(),
            attempt_id: first.attempt_id.clone(),
            request_binding_id: first.request_binding_id.clone(),
            provider_request_digest: first.provider_request_digest,
            outcome: PromptRuntimeTerminalOutcomeV1::Delivered,
            end_turn: Some(false),
            terminal_reason_code: None,
            delivery_observation: Some(PromptDeliveryObservationV1 {
                compilation_id: first.compilation_id,
                provider_request_digest: first.provider_request_digest,
                delivered: true,
                rejected_reason: None,
                observed_token_positions: None,
                truncation_observed: false,
            }),
            completed_output: None,
            observed_unix_ms: 6,
        })
        .expect("original first-attempt terminal writer");
    assert_eq!(owner.staged_count().expect("continuation stage"), 1);
    owner
        .record_dispatch(second)
        .expect("second original physical attempt");
    drop(owner);
    let reopened = fixture.open();
    let history = reopened
        .canonical_dispatched_runs()
        .expect("actual history")
        .pop()
        .expect("one run");
    let pending = history
        .bind_publication(&fixture.record, &fixture.publication)
        .expect("RunStart join");
    assert!(matches!(
        pending.verify_provider_evidence(&fixture.evidence).await,
        Err(AgentdPromptRuntimeError::SourceValidationFailed)
    ));
    assert_empty(&coordinator(), &fixture);
    let before = fixture
        .evidence
        .read_provider_turn_snapshot("thread:one", "turn:one", 1_000)
        .await
        .expect("only the first actual intent exists");
    assert_eq!(before.attempts.len(), 1);
}
