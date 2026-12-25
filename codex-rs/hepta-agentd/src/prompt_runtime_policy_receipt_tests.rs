//! Format and historical-identity regression fixtures. They exercise the real
//! Prompt transaction; their explicit test labels are not production policy ACKs.

use super::*;
use codex_hepta_learning_ledger::AppendDisposition;
use codex_hepta_learning_ledger::AppendReceipt;
use codex_hepta_types::LogicalSequence;
use pretty_assertions::assert_eq;
use pretty_assertions::assert_ne;

fn labelled_checkpoint(fixture: &Fixture) -> CanonicalRunCheckpoint {
    let checkpoint = &fixture.checkpoint;
    let (selected, propensity) = checkpoint
        .canonical_binding
        .as_ref()
        .expect("actual canonical compiler fixture")
        .selected_decision()
        .expect("selected");
    let mut value = serde_json::to_value(checkpoint).expect("original checkpoint");
    value["policy_acknowledgement"] = serde_json::json!({
        "run_id": checkpoint.run.run_id,
        "snapshot_digest": checkpoint.run.artifact_set_digest.parse::<Digest32>()
            .expect("snapshot").into_array(),
        "context_digest": checkpoint.context_digest.parse::<Digest32>().expect("context").into_array(),
        "envelope_digest": checkpoint.compilation_receipt_digest.parse::<Digest32>()
            .expect("envelope").into_array(),
        "context_attached_revision": checkpoint.context_attached_revision,
        "selected_candidate_id": selected.as_str(),
        "selected_propensity_raw": propensity.raw(),
        "production_record_id": "qualification.policy.original-decision",
        "admission_binding_digest": digest("qualification admission").into_array(),
        "service_receipt_digest": digest("qualification service").into_array(),
        "host_binding_digest": digest("qualification policy host").into_array(),
        "authentication_digest": digest("qualification authentication").into_array(),
        "append_disposition": 0,
        "append_sequence": 7,
        "append_event_digest": digest("qualification policy event").into_array(),
        "append_chain_digest": digest("qualification policy chain").into_array()
    });
    let labelled: CanonicalRunCheckpoint = serde_json::from_value(value).expect("storage fixture");
    labelled.validate().expect("complete historical shape");
    labelled
}

fn stage_labelled(
    fixture: &Fixture,
    owner: &AgentdPromptRuntimeOwner,
    checkpoint: CanonicalRunCheckpoint,
) {
    owner
        .commit_state(|state| {
            state.canonical_schema = true;
            state.policy_ack_schema = true;
            state
                .staged
                .insert(checkpoint.key(), fixture.attachment.clone());
            state.canonical_runs.insert(checkpoint.key(), checkpoint);
            Ok(())
        })
        .expect("original atomic Prompt writer");
}

#[test]
fn compatibility_admission_never_invents_an_original_policy_acknowledgement() {
    let compatibility = crate::intuition_policy_service::finish_canonical_admission(
        Ok(crate::AgentdIntelligenceAdmittedOutcomeV1::SlowPath),
        None,
    )
    .expect("explicit old compatibility result");
    assert!(
        OriginalCanonicalPolicyAcknowledgement::from_admission(&compatibility)
            .expect("legacy is not a production policy failure")
            .is_none()
    );
}

#[tokio::test]
async fn completed_legacy_canonical_output_has_no_production_policy_ack() {
    let fixture = Fixture::new().await;
    let owner = original_prompt(&fixture);
    let before = fixture.state_bytes();
    assert!(
        observe(&fixture, &owner)
            .original_policy_acknowledgement()
            .is_err()
    );
    assert_eq!(fixture.state_bytes(), before);
}

#[tokio::test]
async fn original_prompt_writer_retains_complete_ack_and_output_across_cold_read() {
    let fixture = Fixture::new().await;
    let checkpoint = labelled_checkpoint(&fixture);
    let expected = checkpoint
        .policy_acknowledgement
        .as_ref()
        .expect("test history")
        .facts()
        .expect("complete ACK");
    assert_eq!(
        expected.append,
        AppendReceipt {
            disposition: AppendDisposition::Appended,
            sequence: LogicalSequence::new(7).expect("sequence"),
            event_digest: digest("qualification policy event"),
            chain_digest: digest("qualification policy chain"),
        }
    );
    let owner = Arc::new(fixture.open());
    stage_labelled(&fixture, &owner, checkpoint);
    let staged: serde_json::Value = serde_json::from_slice(&fixture.state_bytes()).expect("state");
    assert_eq!(staged["schema"], 6);
    let schema6_bytes = fixture.state_bytes();
    drop(owner);
    let owner = Arc::new(fixture.open());
    assert_eq!(
        fixture.state_bytes(),
        schema6_bytes,
        "schema 6 cold read is lossless"
    );
    owner
        .record_dispatch(fixture.dispatch())
        .expect("real dispatch writer");
    owner
        .record(terminal(&fixture))
        .expect("real terminal writer");
    let before = fixture.state_bytes();
    let stored: serde_json::Value = serde_json::from_slice(&before).expect("state");
    assert_eq!(stored["schema"], 7);
    assert_eq!(
        observe(&fixture, &owner)
            .original_policy_acknowledgement()
            .expect("original historical bytes"),
        expected
    );
    drop(owner);
    let reopened = Arc::new(fixture.open());
    assert_eq!(
        observe(&fixture, &reopened)
            .original_policy_acknowledgement()
            .expect("cold historical bytes"),
        expected
    );
    assert_eq!(observe(&fixture, &reopened).terminal(), &terminal(&fixture));
    assert_eq!(fixture.state_bytes(), before);
}

#[tokio::test]
async fn old_schema_cannot_silently_import_new_policy_ack_or_drop_completed_output() {
    let fixture = Fixture::new().await;
    let owner = Arc::new(fixture.open());
    stage_labelled(&fixture, &owner, labelled_checkpoint(&fixture));
    owner
        .record_dispatch(fixture.dispatch())
        .expect("actual dispatch");
    owner.record(terminal(&fixture)).expect("actual completion");
    let original: serde_json::Value =
        serde_json::from_slice(&fixture.state_bytes()).expect("actual state");
    for schema in 1..=6 {
        let mut changed = original.clone();
        changed["schema"] = serde_json::json!(schema);
        let stored: StoredPromptRuntimeState =
            serde_json::from_value(changed).expect("same fields");
        assert!(
            restore_state(stored).is_err(),
            "schema {schema} cannot adopt all new fields"
        );
    }
    let mut missing = original.clone();
    missing["canonical_runs"][0]
        .as_object_mut()
        .expect("checkpoint")
        .remove("policy_acknowledgement");
    let restored =
        restore_state(serde_json::from_value(missing).expect("old-compatible checkpoint"))
            .expect("legacy checkpoint may coexist in monotone new format");
    assert_eq!(stored_state(&restored).schema, 7);
    assert!(
        restored
            .canonical_runs
            .values()
            .all(|row| row.policy_acknowledgement.is_none())
    );
    assert_eq!(
        restored.terminal_records["attempt:one"].completed_output,
        terminal(&fixture).completed_output
    );
}

#[tokio::test]
async fn original_policy_ack_storage_rejects_changed_canonical_join_and_invalid_fields() {
    let fixture = Fixture::new().await;
    let original = serde_json::to_value(labelled_checkpoint(&fixture)).expect("valid checkpoint");
    for field in [
        "run_id",
        "snapshot_digest",
        "context_digest",
        "envelope_digest",
        "context_attached_revision",
        "selected_candidate_id",
        "selected_propensity_raw",
        "production_record_id",
        "admission_binding_digest",
        "service_receipt_digest",
        "host_binding_digest",
        "authentication_digest",
        "append_disposition",
        "append_sequence",
        "append_event_digest",
        "append_chain_digest",
    ] {
        let mut changed = original.clone();
        let value = &mut changed["policy_acknowledgement"][field];
        *value = if value.is_array() {
            serde_json::to_value([0_u8; 32]).expect("fixed zero digest")
        } else if value.is_string() {
            if matches!(field, "run_id" | "selected_candidate_id") {
                serde_json::json!("different.identity")
            } else {
                serde_json::json!("")
            }
        } else if field == "append_disposition" {
            serde_json::json!(2)
        } else {
            serde_json::json!(0)
        };
        assert_ne!(changed, original);
        let checkpoint: CanonicalRunCheckpoint =
            serde_json::from_value(changed).expect("same shape");
        assert!(checkpoint.validate().is_err(), "changed field {field}");
    }
}

#[path = "canonical_provider_output_frame_tests.rs"]
mod frame_tests;
