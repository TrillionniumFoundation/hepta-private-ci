//! Real original Prompt writer, disk format, conflict and indeterminate commit tests.

use super::*;
use pretty_assertions::assert_eq;

fn completed_record() -> PromptRuntimeTerminalRecordV1 {
    let mut record = delivered_terminal(
        &attachment(),
        "attempt:output",
        "request:output",
        digest("physical-output-request"),
        /*observed_unix_ms*/ 11,
    );
    record.completed_output = Some(PromptRuntimeCompletedOutputV1 {
        response_id_digest: digest("actual-response-id"),
        response_items_digest: digest("actual-response-items"),
        token_usage_digest: digest("actual-token-usage"),
    });
    record
}

fn dispatched_owner(root: &Path) -> AgentdPromptRuntimeOwner {
    let owner = AgentdPromptRuntimeOwner::open_state_dir(root).expect("original durable owner");
    let value = attachment();
    stage_raw(&owner, "thread:one", "turn:one", value.clone());
    owner
        .record_dispatch(dispatch(
            &value,
            "thread:one",
            "turn:one",
            "attempt:output",
            "request:output",
            digest("physical-output-request"),
        ))
        .expect("original physical dispatch claim");
    owner
}

fn state_bytes(root: &Path) -> Vec<u8> {
    std::fs::read(root.join(STATE_FILE)).expect("original state bytes")
}

#[test]
fn completed_output_survives_atomic_writer_reopen_and_exact_duplicate() {
    let temporary = tempfile::tempdir().expect("private original state");
    let root = temporary.path().join("runtime");
    let owner = dispatched_owner(&root);
    let record = completed_record();
    owner
        .record(record.clone())
        .expect("original terminal writer");
    let before = state_bytes(&root);
    let stored: serde_json::Value = serde_json::from_slice(&before).expect("actual JSON");
    assert_eq!(stored["schema"], 4);
    assert!(stored["terminals"][0]["completed_output"].is_object());
    owner.record(record.clone()).expect("exact duplicate");
    assert_eq!(state_bytes(&root), before);
    drop(owner);
    let reopened = AgentdPromptRuntimeOwner::open_state_dir(&root).expect("cold original writer");
    assert_eq!(
        reopened
            .terminal_record("attempt:output")
            .expect("read original evidence"),
        Some(record.clone())
    );
    reopened
        .record(record)
        .expect("cold duplicate remains idempotent");
    reopened
        .clear_turn("thread:one", "turn:one")
        .expect("resolved turn cleanup");
    assert_eq!(state_bytes(&root), before);
}

#[test]
fn legacy_terminal_bytes_remain_readable_without_fabricated_or_backfilled_output() {
    let temporary = tempfile::tempdir().expect("private original state");
    let root = temporary.path().join("runtime");
    let owner = dispatched_owner(&root);
    let mut legacy = completed_record();
    legacy.completed_output = None;
    owner
        .record(legacy.clone())
        .expect("original legacy terminal");
    let original = String::from_utf8(state_bytes(&root)).expect("actual UTF-8 state");
    assert!(!original.contains("completed_output"));
    drop(owner);
    for schema in [1, 2, 3] {
        let bytes = original.replacen(
            "\"schema\":1",
            &format!("\"schema\":{schema}"),
            /*count*/ 1,
        );
        std::fs::write(root.join(STATE_FILE), bytes.as_bytes())
            .expect("explicit old-format fixture");
        let reopened = AgentdPromptRuntimeOwner::open_state_dir(&root).expect("old data readable");
        assert_eq!(
            reopened
                .terminal_record("attempt:output")
                .expect("old terminal"),
            Some(legacy.clone())
        );
        assert!(
            reopened
                .canonical_dispatched_runs()
                .expect("old diagnostics")
                .is_empty()
        );
        assert!(
            reopened.record(completed_record()).is_err(),
            "a final legacy delivery cannot be enriched with invented physical evidence"
        );
        assert_eq!(state_bytes(&root), bytes.as_bytes());
        drop(reopened);
    }
}

#[test]
fn output_conflict_preserves_all_three_original_digests_and_durable_bytes() {
    let temporary = tempfile::tempdir().expect("private original state");
    let root = temporary.path().join("runtime");
    let owner = dispatched_owner(&root);
    let record = completed_record();
    owner.record(record.clone()).expect("one terminal");
    let before = state_bytes(&root);
    for field in 0..3 {
        let mut conflicting = record.clone();
        let output = conflicting
            .completed_output
            .as_mut()
            .expect("actual evidence");
        match field {
            0 => output.response_id_digest = digest("different response"),
            1 => output.response_items_digest = digest("different response items"),
            2 => output.token_usage_digest = digest("different token usage"),
            _ => unreachable!("bounded field cases"),
        }
        assert!(owner.record(conflicting).is_err());
        assert_eq!(state_bytes(&root), before);
        assert_eq!(
            owner
                .terminal_record("attempt:output")
                .expect("still original"),
            Some(record.clone())
        );
    }
}

#[test]
fn output_is_rejected_for_noncompleted_terminals_and_zero_digests_without_writes() {
    let temporary = tempfile::tempdir().expect("private original state");
    let root = temporary.path().join("runtime");
    let owner = dispatched_owner(&root);
    let before = state_bytes(&root);
    for outcome in [
        PromptRuntimeTerminalOutcomeV1::Rejected,
        PromptRuntimeTerminalOutcomeV1::NotDispatched,
        PromptRuntimeTerminalOutcomeV1::Indeterminate,
    ] {
        let mut invalid = completed_record();
        invalid.outcome = outcome;
        invalid.end_turn = None;
        invalid.terminal_reason_code = Some("explicit_failure".to_owned());
        invalid.delivery_observation = if outcome == PromptRuntimeTerminalOutcomeV1::Rejected {
            Some(PromptDeliveryObservationV1 {
                compilation_id: invalid.compilation_id.clone(),
                provider_request_digest: invalid.provider_request_digest,
                delivered: false,
                rejected_reason: Some(
                    PromptDeliveryRejectReasonV1::new(id("explicit_failure")).expect("reason"),
                ),
                observed_token_positions: None,
                truncation_observed: false,
            })
        } else {
            None
        };
        let mut without_output = invalid.clone();
        without_output.completed_output = None;
        without_output
            .validate()
            .expect("otherwise valid original terminal");
        assert!(owner.record(invalid).is_err());
        assert_eq!(state_bytes(&root), before);
    }
    for field in 0..3 {
        let mut invalid = completed_record();
        let output = invalid.completed_output.as_mut().expect("candidate output");
        match field {
            0 => output.response_id_digest = Digest32::ZERO,
            1 => output.response_items_digest = Digest32::ZERO,
            2 => output.token_usage_digest = Digest32::ZERO,
            _ => unreachable!("bounded field cases"),
        }
        assert!(owner.record(invalid).is_err());
        assert_eq!(state_bytes(&root), before);
    }
    assert!(
        owner
            .terminal_record("attempt:output")
            .expect("unchanged owner")
            .is_none()
    );
}

#[test]
fn completed_output_post_rename_ack_loss_requires_reopen_without_reissuing_effects() {
    let temporary = tempfile::tempdir().expect("private original state");
    let root = temporary.path().join("runtime");
    let owner = dispatched_owner(&root);
    let record = completed_record();
    owner.fail_directory_sync_after_rename_once();
    assert!(owner.record(record.clone()).is_err());
    assert!(owner.requires_reopen());
    assert!(owner.terminal_record("attempt:output").is_err());
    let committed = state_bytes(&root);
    drop(owner);
    let reopened =
        AgentdPromptRuntimeOwner::open_state_dir(&root).expect("recover original commit");
    assert_eq!(
        reopened
            .terminal_record("attempt:output")
            .expect("original completed evidence"),
        Some(record.clone())
    );
    reopened
        .record(record)
        .expect("idempotent terminal reconciliation");
    assert_eq!(state_bytes(&root), committed);
}

#[test]
fn original_unknown_terminal_can_be_reconciled_once_to_exact_completed_output() {
    let temporary = tempfile::tempdir().expect("private original state");
    let root = temporary.path().join("runtime");
    let owner = dispatched_owner(&root);
    let completed = completed_record();
    let mut unknown = completed.clone();
    unknown.outcome = PromptRuntimeTerminalOutcomeV1::Indeterminate;
    unknown.completed_output = None;
    unknown.delivery_observation = None;
    unknown.end_turn = None;
    unknown.terminal_reason_code = Some("lost_ack_before_reconciliation".to_owned());
    unknown.observed_unix_ms = 10;
    owner
        .record(unknown.clone())
        .expect("original unknown boundary");
    let initial: serde_json::Value =
        serde_json::from_slice(&state_bytes(&root)).expect("original unknown state");
    assert_eq!(initial["schema"], 1);
    owner
        .record(completed.clone())
        .expect("original monotone terminal transition");
    let committed = state_bytes(&root);
    let upgraded: serde_json::Value = serde_json::from_slice(&committed).expect("completed state");
    assert_eq!(upgraded["schema"], 4);
    assert!(owner.record(unknown).is_err());
    owner
        .record(completed.clone())
        .expect("exact output duplicate");
    assert_eq!(state_bytes(&root), committed);
    drop(owner);
    let reopened = AgentdPromptRuntimeOwner::open_state_dir(&root).expect("original recovery");
    assert_eq!(
        reopened
            .terminal_record("attempt:output")
            .expect("completed evidence"),
        Some(completed)
    );
}

#[test]
fn malformed_or_old_schema_output_records_fail_closed_without_repairing_old_data() {
    let temporary = tempfile::tempdir().expect("private original state");
    let root = temporary.path().join("runtime");
    let owner = dispatched_owner(&root);
    let record = completed_record();
    owner
        .record(record.clone())
        .expect("original completed record");
    let original = state_bytes(&root);
    let value: serde_json::Value = serde_json::from_slice(&original).expect("actual JSON");
    drop(owner);
    for schema in [1, 2, 3, 6] {
        let mut invalid = value.clone();
        invalid["schema"] = serde_json::json!(schema);
        let bytes = serde_json::to_vec(&invalid).expect("explicit corrupted fixture");
        std::fs::write(root.join(STATE_FILE), &bytes).expect("fixture");
        assert!(matches!(
            AgentdPromptRuntimeOwner::open_state_dir(&root),
            Err(AgentdPromptRuntimeError::CorruptState)
        ));
        assert_eq!(state_bytes(&root), bytes);
    }
    for field in [
        "response_id_digest",
        "response_items_digest",
        "token_usage_digest",
    ] {
        let mut invalid = value.clone();
        invalid["terminals"][0]["completed_output"][field] =
            serde_json::to_value([0_u8; 32]).expect("zero digest fixture");
        let bytes = serde_json::to_vec(&invalid).expect("invalid exact field");
        std::fs::write(root.join(STATE_FILE), &bytes).expect("fixture");
        assert!(matches!(
            AgentdPromptRuntimeOwner::open_state_dir(&root),
            Err(AgentdPromptRuntimeError::CorruptState)
        ));
        assert_eq!(state_bytes(&root), bytes);
    }
    let mut extra = value;
    extra["terminals"][0]["completed_output"]["unrecognized"] = serde_json::json!(true);
    let bytes = serde_json::to_vec(&extra).expect("unknown field");
    std::fs::write(root.join(STATE_FILE), &bytes).expect("fixture");
    assert!(matches!(
        AgentdPromptRuntimeOwner::open_state_dir(&root),
        Err(AgentdPromptRuntimeError::CorruptState)
    ));
    assert_eq!(state_bytes(&root), bytes);
    std::fs::write(root.join(STATE_FILE), &original).expect("restore exact fixture bytes");
    let reopened =
        AgentdPromptRuntimeOwner::open_state_dir(&root).expect("exact original recovery");
    assert_eq!(
        reopened
            .terminal_record("attempt:output")
            .expect("original output"),
        Some(record)
    );
}
